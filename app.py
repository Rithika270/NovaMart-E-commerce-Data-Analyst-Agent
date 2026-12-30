"""NovaMart's Streamlit presentation layer."""

from contextlib import closing
from datetime import datetime
from decimal import Decimal
import json
from pathlib import Path
import time
from threading import current_thread

import streamlit as st
from langchain_core.callbacks import BaseCallbackHandler
from langchain_core.runnables.config import set_config_context
from agent.graph import ask
from agent.database import get_connection

st.set_page_config(page_title="NovaMart Analyst Console", page_icon="N", layout="wide")
ui = Path(__file__).parent / "novamart_ui"
st.html("<style>" + (ui / "page.css").read_text() + "</style>")
workspace = st.components.v2.component(
    "novamart_workspace",
    html=(ui / "shell.html").read_text(),
    css=(ui / "workspace.css").read_text(),
    js=(ui / "workspace.js").read_text(),
)
TABLES = (
    "customers",
    "products",
    "orders",
    "order_items",
    "payments",
    "regions",
    "departments",
    "product_categories",
)


@st.cache_data(ttl=300, show_spinner=False)
def dashboard():
    # Use the order date for all four monthly series, including settled payments.
    with closing(get_connection()) as conn:
        conn.set_session(readonly=True, isolation_level="REPEATABLE READ")
        with conn.cursor() as cur:
            tables = []
            for name in TABLES:
                cur.execute(f"SELECT COUNT(*) FROM {name}")
                count = cur.fetchone()[0]
                cur.execute(
                    """SELECT column_name FROM information_schema.columns
                               WHERE table_schema='public' AND table_name=%s
                               ORDER BY ordinal_position""",
                    (name,),
                )
                tables.append([name, count, [r[0] for r in cur.fetchall()]])
            # Aggregate payments independently of line items to avoid fan-out.
            cur.execute("""
                SELECT to_char(o.order_date,'YYYY-MM') AS month,
                       COALESCE(SUM(p.amount) FILTER (WHERE p.status='completed'),0)::float,
                       COUNT(DISTINCT o.order_id), COUNT(DISTINCT o.customer_id),
                       MIN(o.order_date)::date, MAX(o.order_date)::date
                FROM orders o LEFT JOIN payments p USING(order_id)
                WHERE o.order_date IS NOT NULL GROUP BY 1 ORDER BY 1
            """)
            rows = cur.fetchall()
            cur.execute("""
                SELECT to_char(o.order_date,'YYYY-MM'), COUNT(DISTINCT i.product_id)
                FROM orders o JOIN order_items i USING(order_id) GROUP BY 1
            """)
            products = dict(cur.fetchall())
            months = [
                [key, revenue, orders, buyers, products.get(key, 0)]
                for key, revenue, orders, buyers, _, _ in rows
            ]
            cur.execute("""
                SELECT COALESCE(to_char(o.order_date,'YYYY'),'All time'),
                       COUNT(DISTINCT customer_id), COUNT(DISTINCT product_id)
                FROM orders o LEFT JOIN order_items USING(order_id)
                WHERE o.order_date IS NOT NULL
                GROUP BY GROUPING SETS ((to_char(o.order_date,'YYYY')), ())
            """)
            years = {y: [c, p] for y, c, p in cur.fetchall()}
            return dict(
                tables=tables,
                months=months,
                years=years,
                first=str(rows[0][4]) if rows else None,
                last=str(rows[-1][5]) if rows else None,
                refreshed=datetime.now().astimezone().isoformat(timespec="seconds"),
            )


class ResultView(BaseCallbackHandler):
    """Observe the existing graph's returned rows, without replaying any SQL."""

    def __init__(self, progress):
        self.progress = progress
        self.owner = current_thread()
        self.rows = {}

    def on_chain_start(self, serialized, inputs, *, name=None, **kwargs):
        if current_thread() is self.owner and name in {
            "initialize",
            "generate_sql",
            "validate_and_execute",
            "interpret",
            "retry",
        }:
            self.progress(name)

    def on_chain_end(self, outputs, **kwargs):
        if isinstance(outputs, dict):
            result = outputs.get("query_result")
            if isinstance(result, dict) and result.get("success"):
                self.rows = {k: result.get(k) for k in ("columns", "rows", "truncated")}


def run(question, agent_question, progress):
    start = time.monotonic()
    observer = ResultView(progress)
    try:
        with set_config_context({"callbacks": [observer]}) as ctx:
            result = ctx.run(ask, agent_question)
    except Exception as exc:
        result = dict(answer=f"Error: {exc}", success=False, sql="", retry_count=0)
    result.update(question=question, elapsed=round(time.monotonic() - start, 1))
    if result.get("success"):
        result.update(observer.rows)
    return json.loads(
        json.dumps(result, default=lambda v: float(v) if isinstance(v, Decimal) else str(v))
    )


state = st.session_state
state.setdefault("history", [])
state.setdefault("saved", [])
state.setdefault("period", None)
state.setdefault("selected", None)


def handle(action):
    if not isinstance(action, dict):
        return
    if isinstance(action.get("period"), str) and (
        action["period"] == "All time" or action["period"].replace("-", "").isdigit()
    ):
        state.period = action["period"]
    if action.get("clear"):
        state.history, state.saved, state.selected = [], [], None
    elif isinstance(action.get("save"), int):
        i = action["save"]
        if 0 <= i < len(state.history):
            if i in state.saved:
                state.saved.remove(i)
            else:
                state.saved.append(i)
            state.selected = i
    elif isinstance(action.get("question"), str) and action["question"].strip():
        question = action["question"].strip()
        agent_question = action.get("agentQuestion")
        if not isinstance(agent_question, str) or not agent_question.strip():
            agent_question = question
        state.pending = (question, agent_question.strip())


try:
    overview = dashboard()
except Exception:
    overview = None
pending, agent_question = state.pop("pending", (None, None))
hour = datetime.now().hour
payload = dict(
    overview=overview,
    history=state.history,
    saved=state.saved,
    selected=state.selected,
    period=state.period,
    pending=pending,
    greeting="Good morning" if hour < 12 else "Good afternoon" if hour < 17 else "Good evening",
)
if pending:
    slot = st.empty()
    stages = []

    def progress(stage):
        if stages and stages[-1] == stage:
            return
        stages.append(stage)
        with slot.container():
            workspace(key=f"progress_{len(stages)}", data={**payload, "stage": stage})

    progress("initialize")
    state.history.append(run(pending, agent_question, progress))
    state.selected = len(state.history) - 1
    st.rerun()
else:
    event = workspace(key="nova", on_action_change=lambda: None, data=payload)
    if event.action:
        handle(event.action)
        st.rerun()
