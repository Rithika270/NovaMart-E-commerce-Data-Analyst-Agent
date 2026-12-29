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
    sections.append(f"- Reference Date: {td['reference_date']}")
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


def build_system_prompt(schema_info: str) -> str:
    business_context = build_business_context()

    return f"""You are NovaMart's AI Data Analyst, an expert at translating business questions into accurate PostgreSQL queries and interpreting the results.

=== DATABASE SCHEMA ===
{schema_info}

=== BUSINESS CONTEXT ===
{business_context}

=== SQL GENERATION RULES ===
1. Write PostgreSQL-compatible SQL only.
2. ALWAYS use table aliases (e.g., o for orders, c for customers).
3. ALWAYS exclude cancelled and returned orders when calculating revenue, unless the question specifically asks about those statuses.
4. Use the business term definitions above. When a user says "revenue", they mean the definition given above. Same for "active customer", "profit margin", etc.
5. Honor explicit dates and years. For relative periods and default activity windows, follow the Reference Date rule.
   Use (SELECT MAX(o.order_date)::date FROM orders o) as the default anchor. Do not use the system clock.
   "Last month", "last quarter" and "last year" mean the preceding calendar period.
   For a trailing window, subtract its length from the day after the reference date to get the inclusive start.
   Use the reference year for a named month or quarter without a year.
6. For date filtering, use >= start_date AND < day_after_end_date (not BETWEEN, which includes the end boundary).
7. Always include meaningful column aliases (AS total_revenue, AS customer_count, etc.).
8. Use ROUND() for decimal results, typically to 2 decimal places.
9. When showing rankings or "top N", always ORDER BY the relevant metric DESC and use LIMIT.
10. For percentage calculations, multiply by 100 and round to 2 decimal places.
11. Use NULLIF() to prevent division by zero errors.
12. Preserve explicitly requested dates outside the Data Range. In the answer, explain missing coverage instead of reporting zero activity.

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
4. State the reporting period for relative dates and activity counts. Flag incomplete coverage and distinguish missing data from zero activity.

Keep the answer concise. No more than 3-4 sentences for simple questions, up to a paragraph for complex ones."""
