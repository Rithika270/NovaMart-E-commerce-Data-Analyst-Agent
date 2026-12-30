import os
import unittest
from unittest.mock import patch

with patch.dict(os.environ, GEMINI_API_KEY="offline-test"):
    from agent import graph
    from agent.prompts import build_interpretation_prompt, comparison_context


class AnswerTests(unittest.TestCase):
    def test_sql_is_separate_from_summary(self):
        sql = "SELECT month, revenue FROM totals"
        summary = "Revenue rose by $20 in November."
        response = f"## SQL Query\n```sql\n{sql}\n```\n## Analysis & Findings\n{summary}"
        rows = dict(columns=["month", "revenue"], rows=[("Oct", 100), ("Nov", 120)],
                    success=True, row_count=2, truncated=False)
        with (
            patch.object(graph, "get_schema_info", return_value="mock_schema"),
            patch.object(graph, "call_gemini", side_effect=[sql, response]) as model,
            patch.object(graph, "execute_query", return_value=rows) as execute,
        ):
            result = graph.ask("What drove November’s revenue growth?")
        self.assertEqual(result["sql"], sql)
        self.assertEqual(result["answer"], summary)
        execute.assert_called_once_with(sql)
        self.assertEqual(model.call_count, 2)
        generation, explanation = [c.kwargs["contents"] for c in model.call_args_list]
        self.assertIn("mock_schema", str(generation))
        self.assertNotIn("mock_schema", str(explanation))
        self.assertIn("November against October", str(generation))
        self.assertIn("November against October", str(explanation))

    def test_product_summary_has_only_the_query_period(self):
        sql = (
            "SELECT product_id, SUM(line_total) FROM order_items JOIN orders USING (order_id) "
            "WHERE order_date >= '2024-01-01' AND order_date < '2025-01-01' GROUP BY product_id"
        )
        prompt = build_interpretation_prompt(
            "Top products in 2024", ["product_id", "revenue"], [(68, "5001549.03")], sql
        )
        self.assertIn(sql, prompt)
        self.assertIn("5001549.03", prompt)
        self.assertNotIn("2022", prompt)
        self.assertNotIn("Data coverage:", prompt)

    def test_raw_query_falls_back_to_table(self):
        for sql in ("SELECT * FROM orders", "WITH totals AS (SELECT 1) SELECT * FROM totals"):
            answer = graph.answer_text(sql)
            self.assertNotIn(sql, answer)
            self.assertIn("table", answer)

    def test_january_wraps_to_previous_year(self):
        self.assertIn("January 2024 against December 2023",
                      comparison_context("What drove January 2024 revenue growth?"))

    def test_explicit_comparisons_win(self):
        for question in ("What drove November revenue growth versus June?",
                         "What drove November revenue growth year over year?",
                         "How much revenue did we earn in November?"):
            self.assertEqual(comparison_context(question), "")
