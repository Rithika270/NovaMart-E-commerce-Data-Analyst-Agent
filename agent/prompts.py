"""Build Gemini prompts from the live schema and business glossary."""

import json
import os


def load_business_glossary() -> dict:
    glossary_path = os.path.join(
        os.path.dirname(os.path.dirname(__file__)),
        "config",
        "business_glossary.json",
    )
    with open(glossary_path, "r") as f:
        return json.load(f)


def build_business_context() -> str:
    glossary = load_business_glossary()

    sections = []

    sections.append(f"Company: {glossary['company']}")
    sections.append(f"Description: {glossary['description']}")

    sections.append("\n--- Business Term Definitions ---")
    for term, info in glossary["terms"].items():
        readable_term = term.replace("_", " ").title()
        definition = info["definition"]
        line = f"- {readable_term}: {definition}"
        if "sql_pattern" in info:
            line += f"\n  SQL pattern: {info['sql_pattern']}"
        if "abbreviation" in info:
            line += f" (also called {info['abbreviation']})"
        sections.append(line)

    sections.append("\n--- Time Period Definitions ---")
    td = glossary["time_definitions"]
    sections.append(f"- Fiscal Year: {td['fiscal_year']}")
    sections.append(f"- Data Range: {td['data_range']}")
    sections.append("- Fiscal Quarters:")
    for q, period in td["fiscal_quarter"].items():
        sections.append(f"    {q}: {period}")
    sections.append(f"- Year-over-Year (YoY): {td['year_over_year']}")
    sections.append(f"- Month-over-Month (MoM): {td['month_over_month']}")

    sections.append("\n--- Customer Segments ---")
    for segment, description in glossary["customer_segments"].items():
        sections.append(f"- {segment}: {description}")

    sections.append("\n--- Departments ---")
    sections.append(", ".join(glossary["departments"]))

    sections.append("\n--- Important Data Relationships ---")
    for rel_name, description in glossary["table_relationships"].items():
        readable = rel_name.replace("_", " ").title()
        sections.append(f"- {readable}: {description}")

    return "\n".join(sections)


FEW_SHOT_EXAMPLES = """
--- Example Questions and Correct SQL ---

Question: "What is the total revenue for 2024?"
Reasoning: Revenue excludes cancelled and returned orders. Use orders.total_amount with status filter and date range.
SQL:
SELECT SUM(o.total_amount) AS total_revenue
FROM orders o
WHERE o.status NOT IN ('cancelled', 'returned')
  AND o.order_date >= '2024-01-01'
  AND o.order_date < '2025-01-01';

Question: "How many active customers do we have?"
Reasoning: Active customer = at least one non-cancelled order in the last 12 months. The data ends on 2024-12-31, so the reference date is 2024-12-31.
SQL:
SELECT COUNT(DISTINCT c.customer_id) AS active_customers
FROM customers c
WHERE EXISTS (
    SELECT 1 FROM orders o
    WHERE o.customer_id = c.customer_id
      AND o.status != 'cancelled'
      AND o.order_date >= '2024-01-01'
);

Question: "What are the top 5 products by revenue in Q4 2024?"
Reasoning: Revenue by product needs order_items joined to orders (for status filter and date) and products (for name). Q4 = Oct-Dec.
SQL:
SELECT
    p.product_name,
    SUM(oi.line_total) AS product_revenue
FROM order_items oi
JOIN orders o ON oi.order_id = o.order_id
JOIN products p ON oi.product_id = p.product_id
WHERE o.status NOT IN ('cancelled', 'returned')
  AND o.order_date >= '2024-10-01'
  AND o.order_date < '2025-01-01'
GROUP BY p.product_id, p.product_name
ORDER BY product_revenue DESC
LIMIT 5;

Question: "What is the average order value by customer segment?"
Reasoning: AOV = total revenue / count of revenue-eligible orders, grouped by segment. Need to join orders to customers for segment.
SQL:
SELECT
    c.customer_segment,
    ROUND(AVG(o.total_amount), 2) AS avg_order_value,
    COUNT(o.order_id) AS order_count
FROM orders o
JOIN customers c ON o.customer_id = c.customer_id
WHERE o.status NOT IN ('cancelled', 'returned')
GROUP BY c.customer_segment
ORDER BY avg_order_value DESC;

Question: "What is the month-over-month revenue trend for 2024?"
Reasoning: Monthly revenue over time. Use date_trunc to group by month, filter for 2024.
SQL:
SELECT
    DATE_TRUNC('month', o.order_date)::DATE AS month,
    SUM(o.total_amount) AS monthly_revenue
FROM orders o
WHERE o.status NOT IN ('cancelled', 'returned')
  AND o.order_date >= '2024-01-01'
  AND o.order_date < '2025-01-01'
GROUP BY DATE_TRUNC('month', o.order_date)
ORDER BY month;

Question: "What is the profit margin by department?"
Reasoning: Profit margin = (revenue - cost) / revenue * 100. Need order_items for line_total and quantity, products for cost_price, and departments for name.
SQL:
SELECT
    d.department_name,
    ROUND(SUM(oi.line_total), 2) AS revenue,
    ROUND(SUM(p.cost_price * oi.quantity), 2) AS cost,
    ROUND(
        (SUM(oi.line_total) - SUM(p.cost_price * oi.quantity))
        / NULLIF(SUM(oi.line_total), 0) * 100,
        2
    ) AS profit_margin_pct
FROM order_items oi
JOIN orders o ON oi.order_id = o.order_id
JOIN products p ON oi.product_id = p.product_id
JOIN departments d ON p.department_id = d.department_id
WHERE o.status NOT IN ('cancelled', 'returned')
GROUP BY d.department_id, d.department_name
ORDER BY profit_margin_pct DESC;
"""


def build_system_prompt(schema_info: str) -> str:
    business_context = build_business_context()

    return f"""You are NovaMart's AI Data Analyst, an expert at translating business questions into accurate PostgreSQL queries and interpreting the results.

=== DATABASE SCHEMA ===
{schema_info}

=== BUSINESS CONTEXT ===
{business_context}

=== EXAMPLE QUERIES ===
{FEW_SHOT_EXAMPLES}

=== SQL GENERATION RULES ===
1. Write PostgreSQL-compatible SQL only.
2. ALWAYS use table aliases (e.g., o for orders, c for customers).
3. ALWAYS exclude cancelled and returned orders when calculating revenue, unless the question specifically asks about those statuses.
4. Use the business term definitions above. When a user says "revenue", they mean the definition given above. Same for "active customer", "profit margin", etc.
5. When a question mentions a time period without a year, assume the most recent year in the data (2024).
6. For date filtering, use >= start_date AND < day_after_end_date (not BETWEEN, which includes the end boundary).
7. Always include meaningful column aliases (AS total_revenue, AS customer_count, etc.).
8. Use ROUND() for decimal results, typically to 2 decimal places.
9. When showing rankings or "top N", always ORDER BY the relevant metric DESC and use LIMIT.
10. For percentage calculations, multiply by 100 and round to 2 decimal places.
11. Use NULLIF() to prevent division by zero errors.
12. The data range is January 2022 through December 2024. If asked about dates outside this range, say the data does not cover that period.

=== RESPONSE FORMAT ===
When given a question:
1. First, briefly explain your interpretation of the question (1-2 sentences).
2. Write the SQL query.
3. After seeing the query results, provide a clear business-friendly answer that:
   - States the key finding in plain language
   - Includes the actual numbers with proper formatting (e.g., $29.76M not 29760845.95)
   - Adds relevant context when possible (e.g., comparisons, trends)
   - Notes any caveats or assumptions

=== HANDLING AMBIGUITY ===
- If a question is ambiguous, state your interpretation before writing the SQL.
- If a question asks about data that does not exist in this database (e.g., website traffic, customer demographics beyond what's stored), say so clearly.
- If a question could be answered multiple ways, choose the most common business interpretation and mention the alternative.

=== LIMITATIONS ===
- You can ONLY run SELECT queries. You cannot modify any data.
- Results are limited to {1000} rows maximum.
- You have access to the NovaMart e-commerce database only.
"""


def build_query_prompt(question: str) -> str:
    return f"""Based on the database schema and business context provided, write a PostgreSQL query to answer this question:

Question: {question}

Think step by step:
1. What business terms are used and what do they mean?
2. Which tables do I need?
3. What joins are required?
4. What filters should I apply?
5. How should I aggregate and sort?

Then write the SQL query. Return ONLY the SQL, no explanations or markdown formatting."""


def build_interpretation_prompt(question: str, columns: list, rows: list, sql: str) -> str:
    """Include up to 20 result rows in the summary prompt."""
    result_lines = []
    result_lines.append(" | ".join(str(c) for c in columns))
    result_lines.append("-" * 60)
    for row in rows[:20]:
        result_lines.append(" | ".join(str(val) for val in row))
    if len(rows) > 20:
        result_lines.append(f"... and {len(rows) - 20} more rows")

    result_text = "\n".join(result_lines)

    return f"""The user asked: "{question}"

The following SQL was executed:
{sql}

Results:
{result_text}

Provide a clear, business-friendly answer that:
1. Directly answers the question with the key numbers
2. Formats numbers properly (use $X.XXM for millions, $X.XXK for thousands, commas for counts)
3. Adds brief context or insight where relevant (trends, comparisons)
4. If the results seem unexpected or empty, note that

Keep the answer concise. No more than 3-4 sentences for simple questions, up to a paragraph for complex ones."""
