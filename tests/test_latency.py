import os
import unittest
from types import SimpleNamespace
from unittest.mock import patch

with patch.dict(os.environ, GEMINI_API_KEY="offline-test"):
    from agent import graph


class LatencyTests(unittest.TestCase):
    def test_count_needs_one_call(self):
        sql = "SELECT COUNT(*) AS orders FROM orders"
        result = dict(success=True, row_count=1, rows=[(1234,)], columns=["orders"], truncated=False)
        with (
            patch.object(graph, "get_schema_info", return_value="orders"),
            patch.object(graph, "call_gemini", return_value=sql) as model,
            patch.object(graph, "execute_query", return_value=result) as query,
        ):
            answer = graph.ask("How many orders do we have?")
        self.assertTrue(answer["success"])
        self.assertIn("1,234 orders", answer["answer"])
        model.assert_called_once()
        query.assert_called_once_with(sql)

    def test_active_customer_filters_and_model_order(self):
        question = "How many active customers do we have?"
        bad = """SELECT COUNT(DISTINCT o.customer_id) FROM orders o
            WHERE o.status IN ('delivered', 'shipped', 'processing')
            AND o.order_date >= (SELECT MAX(order_date)::date FROM orders) - INTERVAL '12 months'
            AND o.order_date < (SELECT MAX(order_date)::date FROM orders) + INTERVAL '1 day'"""
        wrong_start = bad.replace("IN ('delivered', 'shipped', 'processing')", "!= 'cancelled'")
        self.assertTrue(graph.activity_filter_error(question, wrong_start))
        corrected = wrong_start.replace("FROM orders) -", "FROM orders) + 1 -")
        result = dict(success=True, row_count=1, rows=[(123,)], columns=["customers"], truncated=False)
        with (
            patch.object(graph, "get_schema_info", return_value="orders"),
            patch.object(graph, "client") as client,
            patch.object(graph, "execute_query", return_value=result) as query,
        ):
            model = client.models.generate_content
            model.side_effect = [SimpleNamespace(text=bad), SimpleNamespace(text=corrected)]
            answer = graph.ask(question)
        self.assertTrue(answer["success"])
        self.assertEqual(answer["retry_count"], 1)
        query.assert_called_once_with(corrected)
        self.assertEqual([c.kwargs["model"] for c in model.call_args_list],
                         [graph.FAST_MODEL, graph.MODELS[0]])

    def test_one_day_adjustment_on_either_side_of_year(self):
        question = "How many active customers do we have?"
        for adjustment in (
            "- INTERVAL '1 year' + INTERVAL '1 day'",
            "+ INTERVAL '1 day' - INTERVAL '1 year'",
            "- INTERVAL '12 months' + INTERVAL '1 day'",
        ):
            with self.subTest(adjustment=adjustment):
                sql = f"""SELECT COUNT(DISTINCT o.customer_id) FROM orders o
                    WHERE o.status != 'cancelled'
                    AND o.order_date >= (SELECT MAX(order_date)::date {adjustment} FROM orders)
                    AND o.order_date < (SELECT MAX(order_date)::date + INTERVAL '1 day' FROM orders)"""
                self.assertEqual(graph.activity_filter_error(question, sql), "")

    def test_ambiguous_results_still_need_interpretation(self):
        for question, values in [
            ("How many orders?", [0]),
            ("How many orders?", [3, 4]),
            ("How many orders and why?", [4]),
            ("How many orders?", [None]),
        ]:
            result = dict(rows=[(v,) for v in values], columns=["orders"], truncated=False)
            self.assertIsNone(graph.format_count(question, "SELECT COUNT(*) FROM orders", result))

    def test_fallback_on_transient_failure(self):
        for error in (TimeoutError(), RuntimeError("503 unavailable"), RuntimeError("429")):
            with patch.object(
                graph.client.models.__class__, "generate_content",
                side_effect=[error, SimpleNamespace(text="ok")],
            ) as request:
                self.assertEqual(graph.call_gemini([]), "ok")
                self.assertEqual([c.kwargs["model"] for c in request.call_args_list], graph.MODELS[:2])

    def test_shared_timeout(self):
        with (
            patch.object(graph, "time") as clock,
            patch.object(graph.client.models.__class__, "generate_content", side_effect=TimeoutError()) as request,
        ):
            clock.monotonic.side_effect = [0, 0, 20, 20, 36, 36]
            with self.assertRaises(TimeoutError):
                graph.call_gemini([])
        limits = [c.kwargs["config"]["http_options"]["timeout"] for c in request.call_args_list]
        self.assertEqual(limits, [20000, 20000])

    def test_invalid_credentials_do_not_retry(self):
        with patch.object(graph.client.models.__class__, "generate_content", side_effect=ValueError("invalid key")) as request:
            with self.assertRaises(ValueError):
                graph.call_gemini([])
            request.assert_called_once()
