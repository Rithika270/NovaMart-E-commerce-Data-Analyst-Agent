"""Live Gemini smoke test. Use a read-only database role because this bypasses agent validation."""

import os
from dotenv import load_dotenv
from google import genai
import psycopg2

load_dotenv()

client = genai.Client(api_key=os.getenv("GEMINI_API_KEY"))

MODEL = "gemini-3.6-flash"

SCHEMA = """
Tables in the 'novamart' PostgreSQL database:

regions: region_id, region_name, country
departments: department_id, department_name, budget
product_categories: category_id, category_name, parent_category_id
products: product_id, product_name, category_id, department_id, unit_price, cost_price, is_active
customers: customer_id, first_name, last_name, email, phone, city, state, country, region_id, registration_date, customer_segment, is_active
orders: order_id, customer_id, order_date, status, total_amount, region_id
  - status values: 'pending', 'processing', 'shipped', 'delivered', 'returned', 'cancelled'
order_items: order_item_id, order_id, product_id, quantity, unit_price, discount_percent, line_total
payments: payment_id, order_id, payment_date, payment_method, amount, status
  - payment_method values: 'credit_card', 'debit_card', 'bank_transfer', 'digital_wallet', 'buy_now_pay_later'

Key relationships:
- customers.region_id -> regions.region_id
- products.category_id -> product_categories.category_id
- products.department_id -> departments.department_id
- orders.customer_id -> customers.customer_id
- orders.region_id -> regions.region_id
- order_items.order_id -> orders.order_id
- order_items.product_id -> products.product_id
- payments.order_id -> orders.order_id

Business rules:
- Revenue = total_amount from orders WHERE status NOT IN ('cancelled', 'returned')
- Active customer = has at least one order in the last 12 months
"""


def ask_question(question):

    prompt = f"""You are a SQL expert. Given the following database schema, write a PostgreSQL query to answer the user's question.

{SCHEMA}

Rules:
- Return ONLY the SQL query, no explanations
- Use PostgreSQL syntax
- Always use table aliases for clarity
- Limit results to 50 rows unless the question asks for a specific count

Question: {question}

SQL:"""

    response = client.models.generate_content(model=MODEL, contents=prompt)

    sql = response.text.strip()
    if sql.startswith("```sql"):
        sql = sql[6:]
    if sql.startswith("```"):
        sql = sql[3:]
    if sql.endswith("```"):
        sql = sql[:-3]
    sql = sql.strip()

    return sql


def run_query(sql):
    conn = psycopg2.connect(
        dbname=os.getenv("DB_NAME"),
        user=os.getenv("DB_USER"),
        password=os.getenv("DB_PASSWORD"),
        host=os.getenv("DB_HOST"),
        port=os.getenv("DB_PORT"),
    )
    try:
        cur = conn.cursor()
        cur.execute(sql)
        columns = [desc[0] for desc in cur.description]
        rows = cur.fetchall()
        return columns, rows
    finally:
        conn.close()


if __name__ == "__main__":
    question = "What is the total revenue for 2024?"

    print(f"\nQuestion: {question}")
    print("-" * 50)

    sql = ask_question(question)
    print(f"\nGenerated SQL:\n{sql}")
    print("-" * 50)

    try:
        columns, rows = run_query(sql)
        print(f"\nResult:")
        print(f"Columns: {columns}")
        for row in rows:
            print(row)
    except Exception as e:
        print(f"\nError running query: {e}")
