"""LangGraph workflow for translating a question into SQL and explaining the result."""

import os
import re
import time
import logging
from typing import TypedDict

from httpx import TimeoutException
from dotenv import load_dotenv
from google import genai

from langgraph.graph import StateGraph, END

from agent.database import get_schema_info, execute_query, validate_query
from agent.prompts import (
    build_system_prompt,
    build_query_prompt,
    build_interpretation_prompt,
)

load_dotenv()

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(message)s",
)
logger = logging.getLogger("novamart_agent")

client = genai.Client(api_key=os.getenv("GEMINI_API_KEY"))

MODELS = [
    "gemini-3.6-flash",
    "gemini-3.5-flash-lite",
    "gemini-3.8-flash",
    "gemini-3.1-flash-lite",
]

MAX_RETRIES = 2

REQUEST_TIMEOUT_MS = 20_000
MIN_REQUEST_MS = 10_000
MODEL_STEP_SECONDS = 40


FAST_MODEL = "gemini-3.5-flash-lite"


def call_gemini(contents: list, label: str = "API call", *, prefer_lite: bool = False) -> str:
    """Try each model once within a shared time budget for this step."""
    deadline = time.monotonic() + MODEL_STEP_SECONDS
    last_error = None
    models = sorted(MODELS, key=lambda model: model != FAST_MODEL) if prefer_lite else MODELS
    for model_name in models:
        start = time.monotonic()
        remaining_ms = int((deadline - start) * 1000)
        if remaining_ms < MIN_REQUEST_MS:
            raise TimeoutError("Too little time for another Gemini request") from last_error

        try:
            response = client.models.generate_content(
                model=model_name,
                contents=contents,
                config={"http_options": {"timeout": min(remaining_ms, REQUEST_TIMEOUT_MS)}},
            )
            text = response.text
            if not text or not text.strip():
                raise ValueError("Gemini returned no text.")
            return text.strip()
        except Exception as exc:
            message = str(exc).lower()
            code = getattr(exc, "code", None)
            transient = isinstance(exc, (TimeoutException, TimeoutError)) or code in (
                408, 429, 500, 502, 503, 504
            ) or any(word in message for word in (
                "503", "429", "unavailable", "high demand", "quota", "rate limit",
                "resource_exhausted", "timed out", "deadline_exceeded",
            ))
            if not transient:
                raise
            last_error = exc
            logger.warning("%s %s failed (%s)", label, model_name, code or type(exc).__name__)
        finally:
            logger.info("%s %s took %.2fs", label, model_name, time.monotonic() - start)

    if time.monotonic() >= deadline or last_error is None:
        raise TimeoutError("Gemini response time budget exhausted") from last_error
    raise last_error


class AgentState(TypedDict):
    """State shared by all steps for one question."""

    question: str

    schema_info: str
    system_prompt: str
    interpretation: str
    generated_sql: str
    validation_error: str
    query_result: dict
    retry_count: int
    error_history: list[str]

    answer: str
    success: bool


def initialize(state: AgentState) -> dict:
    logger.info(f"Question received: {state['question']}")

    started = time.monotonic()
    schema_info = get_schema_info()
    system_prompt = build_system_prompt(schema_info)
    logger.info("Schema and prompt took %.3fs", time.monotonic() - started)

    return {
        "schema_info": schema_info,
        "system_prompt": system_prompt,
        "retry_count": 0,
        "error_history": [],
    }


def count_request(question: str) -> re.Match | None:
    return re.fullmatch(
        r"how many (active customers|customers|orders|products|payments|returns)"
        r"(?: (?:do|did) we have)?(?: in (\d{4}))?\??",
        " ".join(question.lower().split()),
    )


ACTIVITY_RULE = (
    "Count distinct customer IDs from orders. Exclude only cancelled orders. "
    "Include pending and returned orders. Do not apply revenue filters. "
    "For the default period, define the exclusive end as midnight the day after "
    "the latest order date and subtract 12 months from that exclusive end for the start. "
    "Use the requested calendar year instead when one is specified."
)


def activity_filter_error(question: str, sql: str) -> str:
    """Catch known revenue-filter and off-by-one mistakes before execution."""
    match = count_request(question)
    if not match or match[1] != "active customers":
        return ""
    text = " ".join(sql.lower().replace('"', '').split())
    if not re.search(r"count\s*\(\s*distinct\s+(?:\w+\.)?customer_id\s*\)", text):
        return ACTIVITY_RULE
    if not re.search(r"\bstatus\s*(?:<>|!=|not\s+in\s*\()\s*'cancelled'", text):
        return ACTIVITY_RULE + " Use a single inequality on order status."
    if re.search(r"'(pending|returned|delivered|shipped|processing)'", text):
        return ACTIVITY_RULE
    if not match[2]:
        if not re.search(r"max\s*\(\s*(?:\w+\.)?order_date\s*\)", text):
            return ACTIVITY_RULE
        # Only flag a full year subtracted without the inclusive-day adjustment.
        year_back = re.search(
            r"max\s*\(\s*(?:\w+\.)?order_date\s*\)(?:\s*::date)?"
            r"(?:\s+from\s+orders(?:\s+\w+)?)?[\s)]*"
            r"-\s*interval\s*'(?:1 year|12 months)'",
            text,
        )
        if year_back and not re.match(
            r"[\s)]*\+\s*(?:interval\s*'1 day'|1\b)", text[year_back.end():]
        ):
            return ACTIVITY_RULE + " The lower bound includes one extra day."
    return ""


def generate_sql(state: AgentState) -> dict:
    """Include the previous query and its error on a retry."""
    question = state["question"]
    retry_count = state.get("retry_count", 0)
    error_history = state.get("error_history", [])

    query_prompt = build_query_prompt(question)
    count = count_request(question)
    if count and count[1] == "active customers":
        query_prompt += "\n" + ACTIVITY_RULE

    if error_history:
        error_context = "\n\nPrevious attempts that failed:\n"
        for i, err in enumerate(error_history, 1):
            error_context += f"\nAttempt {i}: {err}\n"
        error_context += "\nPlease write a corrected query that avoids these errors."
        query_prompt += error_context

    logger.info(f"Generating SQL (attempt {retry_count + 1})")

    sql = call_gemini(
        contents=[
            {"role": "user", "parts": [{"text": state["system_prompt"]}]},
            {"role": "user", "parts": [{"text": query_prompt}]},
        ],
        label="generate_sql",
        prefer_lite=bool(count) and not retry_count,
    )

    if sql.startswith("```sql"):
        sql = sql[6:]
    if sql.startswith("```"):
        sql = sql[3:]
    if sql.endswith("```"):
        sql = sql[:-3]
    sql = sql.strip()

    logger.info(f"Generated SQL:\n{sql}")

    return {"generated_sql": sql}


def validate_and_execute(state: AgentState) -> dict:
    sql = state["generated_sql"]

    is_valid, error_msg = validate_query(sql)
    if is_valid:
        error_msg = activity_filter_error(state["question"], sql)
    if not is_valid or error_msg:
        logger.warning(f"SQL validation failed: {error_msg}")
        return {
            "query_result": {"success": False, "error": error_msg},
            "validation_error": error_msg,
        }

    logger.info("Executing query...")
    started = time.monotonic()
    result = execute_query(sql)
    logger.info("Database query took %.3fs", time.monotonic() - started)

    if result["success"]:
        logger.info(f"Query returned {result['row_count']} rows")
        if result["truncated"]:
            logger.warning(f"Results truncated to {result['row_count']} rows")
    else:
        logger.warning(f"Query execution failed: {result['error']}")

    return {
        "query_result": result,
        "validation_error": "",
    }


def format_count(question: str, sql: str, result: dict) -> str | None:
    """Format a single count locally. Zero can mean missing historical coverage."""
    rows = result["rows"]
    if result["truncated"] or len(rows) != 1 or len(result["columns"]) != 1:
        return None
    value = rows[0][0]
    if type(value) is not int or value <= 0 or not re.search(r"\bcount\s*\(", sql, re.I):
        return None

    match = count_request(question)
    if not match:
        return None
    metric, year = match.groups()
    period = f" in {year}" if year else ""
    answer = f"NovaMart recorded **{value:,} {metric}**{period}."
    return answer


def answer_text(response: str) -> str:
    """Keep the executed query in its own tab even if the model echoes code."""
    text = re.sub(r"```.*?```", "", response, flags=re.S)
    text = re.sub(r"(?im)^\s*#{0,6}\s*\*{0,2}(?:interpretation|sql query|analysis & findings|findings)[:* ]*\s*$", "", text).strip()
    if not text or re.search(r"(?is)\bselect\s+(?:distinct\s+)?(?:[\w.*(),\s]+?\bfrom\b|\w+\s*\()|(?:^|\n)\s*select\b|\bwith\s+\w+\s+as\s*\(|```", text):
        return "The query ran successfully. See the table for the results and the SQL tab for the query."
    return re.sub(r"\n{3,}", "\n\n", text)


def interpret_results(state: AgentState) -> dict:
    question = state["question"]
    result = state["query_result"]
    sql = state["generated_sql"]

    local_answer = format_count(question, sql, result)
    if local_answer:
        logger.info("Formatted count locally")
        return {"answer": local_answer, "success": True}

    prompt = build_interpretation_prompt(
        question=question,
        columns=result["columns"],
        rows=result["rows"],
        sql=sql,
    )

    logger.info("Interpreting results...")

    response = call_gemini(
        contents=[{"role": "user", "parts": [{"text": prompt}]}],
        label="interpret_results",
    )
    answer = answer_text(response)

    if result.get("truncated"):
        answer += "\n\n(Note: Results were limited to the first 1,000 rows.)"

    logger.info("Answer generated successfully")

    return {
        "answer": answer,
        "success": True,
    }


def handle_error(state: AgentState) -> dict:
    result = state["query_result"]
    error_msg = result.get("error", "Unknown error")
    sql = state["generated_sql"]
    retry_count = state.get("retry_count", 0)
    error_history = state.get("error_history", [])

    logger.info(f"Handling error (retry {retry_count + 1}/{MAX_RETRIES})")

    error_history = error_history + [f"SQL: {sql}\nError: {error_msg}"]

    return {
        "retry_count": retry_count + 1,
        "error_history": error_history,
    }


def give_up(state: AgentState) -> dict:
    attempts = state["retry_count"] + 1
    error = state["query_result"].get("error") or "No error details were available."
    logger.warning("Query failed after %s attempts", attempts)

    answer = (
        f"I couldn't answer your question after {attempts} attempts.\n\n"
        f"Last error: {error}\n\n"
        "Try rephrasing your question or asking about one metric at a time."
    )

    return {
        "answer": answer,
        "success": False,
    }


def should_retry_or_interpret(state: AgentState) -> str:
    result = state["query_result"]

    if result["success"]:
        return "interpret"

    retry_count = state.get("retry_count", 0)
    if retry_count < MAX_RETRIES:
        return "retry"
    else:
        return "give_up"


def create_agent_graph():
    graph = StateGraph(AgentState)

    graph.add_node("initialize", initialize)
    graph.add_node("generate_sql", generate_sql)
    graph.add_node("validate_and_execute", validate_and_execute)
    graph.add_node("interpret", interpret_results)
    graph.add_node("retry", handle_error)
    graph.add_node("give_up", give_up)

    graph.set_entry_point("initialize")
    graph.add_edge("initialize", "generate_sql")
    graph.add_edge("generate_sql", "validate_and_execute")

    graph.add_conditional_edges(
        "validate_and_execute",
        should_retry_or_interpret,
        {
            "interpret": "interpret",
            "retry": "retry",
            "give_up": "give_up",
        },
    )

    graph.add_edge("retry", "generate_sql")

    graph.add_edge("interpret", END)
    graph.add_edge("give_up", END)

    return graph.compile()


def ask(question: str) -> dict:
    """Run one question and return the answer, SQL, success flag and retry count."""
    agent = create_agent_graph()

    try:
        result = agent.invoke(
            {
                "question": question,
            }
        )

        return {
            "question": question,
            "answer": result.get("answer", "No answer generated"),
            "sql": result.get("generated_sql", ""),
            "success": result.get("success", False),
            "retry_count": result.get("retry_count", 0),
        }

    except Exception as e:
        error_str = str(e).lower()

        if "429" in error_str or "quota" in error_str or "resource_exhausted" in error_str:
            message = "Gemini reached a rate limit. Please try again later."
        elif "503" in error_str or "unavailable" in error_str:
            message = (
                "All available models are currently overloaded. "
                "This usually clears up within a few minutes. "
                "Please try again shortly."
            )
        elif "api_key" in error_str or "invalid" in error_str:
            message = "There is a problem with the API key. Check your .env file."
        else:
            message = f"The agent encountered an error: {e}"

        logger.error(f"Agent failed: {e}")

        return {
            "question": question,
            "answer": message,
            "sql": "",
            "success": False,
            "retry_count": 0,
        }
