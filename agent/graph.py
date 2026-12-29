"""LangGraph workflow for translating a question into SQL and explaining the result."""

import os
import re
import time
import logging
from typing import TypedDict, Annotated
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
    "gemini-3.8-flash",
    "gemini-3.5-flash-lite",
    "gemini-3.1-flash-lite",
]

MAX_RETRIES = 2

RETRIES_PER_MODEL = 2


def call_gemini(contents: list, label: str = "API call") -> str:
    """Retry temporary overloads and switch models on a rate limit."""
    last_error = None

    for model_name in MODELS:
        for attempt in range(1, RETRIES_PER_MODEL + 1):
            try:
                response = client.models.generate_content(
                    model=model_name,
                    contents=contents,
                )
                if model_name != MODELS[0]:
                    logger.info(f"{label}: succeeded with fallback model {model_name}")
                return response.text.strip()

            except Exception as e:
                last_error = e
                error_str = str(e).lower()

                is_capacity = (
                    "503" in error_str or "unavailable" in error_str or "high demand" in error_str
                )
                is_quota = (
                    "429" in error_str
                    or "quota" in error_str
                    or "resource_exhausted" in error_str
                    or "rate limit" in error_str
                )

                if is_capacity:
                    wait_time = 2**attempt
                    logger.warning(
                        f"{label}: {model_name} returned 503 "
                        f"(attempt {attempt}/{RETRIES_PER_MODEL}). "
                        f"Waiting {wait_time}s..."
                    )
                    time.sleep(wait_time)
                elif is_quota:
                    logger.warning(
                        f"{label}: {model_name} hit quota limit. Skipping to next model..."
                    )
                    break
                else:
                    raise

        logger.warning(f"{label}: {model_name} unavailable, trying next model...")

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

    schema_info = get_schema_info()
    system_prompt = build_system_prompt(schema_info)

    return {
        "schema_info": schema_info,
        "system_prompt": system_prompt,
        "retry_count": 0,
        "error_history": [],
    }


def generate_sql(state: AgentState) -> dict:
    """Include the previous query and its error on a retry."""
    question = state["question"]
    retry_count = state.get("retry_count", 0)
    error_history = state.get("error_history", [])

    query_prompt = build_query_prompt(question)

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
    if not is_valid:
        logger.warning(f"SQL validation failed: {error_msg}")
        return {
            "query_result": {"success": False, "error": error_msg},
            "validation_error": error_msg,
        }

    logger.info("Executing query...")
    result = execute_query(sql)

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


def interpret_results(state: AgentState) -> dict:
    question = state["question"]
    result = state["query_result"]
    sql = state["generated_sql"]

    prompt = build_interpretation_prompt(
        question=question,
        columns=result["columns"],
        rows=result["rows"],
        sql=sql,
    )

    logger.info("Interpreting results...")

    answer = call_gemini(
        contents=[
            {"role": "user", "parts": [{"text": state["system_prompt"]}]},
            {"role": "user", "parts": [{"text": prompt}]},
        ],
        label="interpret_results",
    )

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
            message = (
                "All available models have hit their daily request limit "
                "on the free tier. The quota resets at midnight Pacific Time. "
                "Try again in a few hours."
            )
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
