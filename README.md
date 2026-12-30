# NovaMart E-commerce Data Analyst Agent

A natural language SQL agent built with Google Gemini, LangGraph and PostgreSQL. NovaMart lets users ask questions about sales, customers and products, inspect the generated SQL and export the results through a Streamlit dashboard.

---

## Overview

A monthly sales report can tell you that revenue increased in December. To find out whether customers placed more orders or spent more per order, you need to compare both measures across months. To find out which products contributed to the increase, you need to go down to the individual order items.

NovaMart handles recurring comparisons on the dashboard and uses a SQL agent for questions that require a different breakdown. Both query the same PostgreSQL database, which contains 116,086 orders and 191,783 order items from January 2022 through December 2024. The data is synthetic and generated locally using a fixed seed.

---

## Features

- **Monthly sales dashboard** — Tracks revenue, order count, distinct buyers and distinct products ordered. The monthly comparison separates the effect of changes in order volume from changes in revenue per order.
- **Natural language queries** — Gemini generates PostgreSQL queries using the database schema and a business glossary that defines metrics such as revenue, profit margin and active customers.
- **SQL validation and correction** — Python checks generated queries before execution. If a check fails or PostgreSQL returns an error, the agent can revise the query up to twice.
- **Question library** — Includes common sales, customer and product questions. Monthly comparisons use the selected reporting period, including comparisons across calendar years.
- **Query inspection and export** — Each answer includes the generated SQL and a results table. Users can view charts for supported results and export up to 1,000 rows as a CSV.
- **History and saved results** — Users can reopen previous answers within the same Streamlit session without calling Gemini again.

---

## Architecture

**Ask Nova**

Each question starts a new LangGraph run in `agent/graph.py`. The nodes share an `AgentState` that carries the question, generated SQL, results and error history.

```text
User question (Streamlit or CLI)
    |
    v
initialize
    |-- Read the PostgreSQL schema
    |-- Load metric definitions and reporting rules
    |
    v
generate_sql (Gemini) <------------------------------+
    |                                                |
    v                                                |
validate_and_execute                                 |
    |-- Check the SQL and applicable business rules  |
    |-- Run the query in a read-only transaction     |
    |                                                |
    +-- Failed, corrections left --> retry ----------+
    |                                Save SQL and error
    |
    +-- Failed after two corrections --> give_up
    |                                    Return the latest error
    |
    v
Successful query
    |
    v
interpret
    |-- Simple positive count --> Format locally in Python
    |-- Other results ---------> Summarize up to 20 rows with Gemini
    |
    v
Answer + SQL + result rows
```

**Monthly dashboard**

The dashboard runs predefined SQL in `app.py`. It caches the monthly totals for five minutes, so changing the reporting period requires no Gemini calls.

```text
PostgreSQL
    |-- Orders + payments ------> Revenue, orders and distinct buyers
    |-- Orders + order items ---> Distinct products ordered
    |
    v
Monthly totals (Streamlit cache)
    |
    v
Period selection --> KPI cards, revenue trend and monthly comparison
```

---

## Tech Stack

| Component | Technology |
|-----------|------------|
| Application | Python 3.12 |
| SQL generation and interpretation | Google Gemini Flash and Flash Lite |
| Model client | Google Gen AI SDK |
| Workflow orchestration | LangGraph StateGraph |
| Execution callbacks | LangChain Core |
| Database | PostgreSQL |
| Database driver | psycopg2 |
| User interface | Streamlit, JavaScript, HTML and CSS |
| Data generation | Faker, Python random |
| Testing | unittest, unittest.mock |

---

## Project Structure

```text
NovaMart-E-commerce-Data-Analyst-Agent/
|
|-- app.py                         Streamlit entry point, dashboard queries and session state
|
|-- agent/
|   |-- graph.py                   LangGraph nodes, routing, retries and model fallback
|   |-- database.py                Schema discovery, validation and read-only execution
|   |-- prompts.py                 SQL generation and result interpretation prompts
|
|-- config/
|   |-- schema.sql                 Table definitions, constraints and indexes
|   |-- business_glossary.json     Metric definitions, order statuses and date rules
|
|-- novamart_ui/
|   |-- shell.html                 Streamlit component markup
|   |-- workspace.js               Dashboard, question library and query results
|   |-- workspace.css              Component styles
|   |-- page.css                   Streamlit page styles
|
|-- scripts/
|   |-- generate_data.py           Generates the eight source CSV files
|   |-- run_agent.py               Interactive and single-question command-line interface
|   |-- test_gemini.py             Standalone live API test
|
|-- data/                          Generated locally and excluded from Git
|-- benchmarks/
|   |-- ground_truth.json          45 questions with reference SQL
|
|-- tests/
|   |-- test_answers.py            Reporting periods and answer formatting
|   |-- test_latency.py            Model fallback, timeouts and count queries
|
|-- docs/
|   |-- import.sql                 PostgreSQL data import and sequence updates
|   |-- setup.md                   Local setup and database verification
|
|-- .streamlit/config.toml         Streamlit settings
|-- .gitignore
```

---

## Database Schema

The database contains eight tables. The distinction between orders, order items and payments determines which table to use for a calculation.

| Table | What one row represents |
|-------|-------------------------|
| `customers` | A customer account, including registration date, segment and region |
| `orders` | An order placed by a customer, with its date, status and total amount |
| `order_items` | A product on an order, with quantity, unit price, discount and line total |
| `payments` | A payment record with an amount, payment method, date and status |
| `products` | A product with its selling price, cost, category and department |
| `product_categories` | A product category and its parent category, where applicable |
| `departments` | A department and its budget |
| `regions` | A geographic region associated with customers and orders |

---

## Business Rules

**Dashboard revenue** — Sum completed payments and group them by the date the order was placed. The dashboard counts every distinct order when calculating revenue per order, including cancelled and unpaid orders.

**Product revenue** — Sum discounted line totals for orders marked delivered, shipped or processing. The glossary uses these same order statuses for average order value, so its denominator can differ from the dashboard’s order count.

**Active customers** — Count each customer who placed at least one non-cancelled order during the requested period. When the question omits a period, use the 12 months ending on the latest order date.

**Monthly comparisons** — Compare the requested month with the preceding month unless the question specifies another period. For example, January 2024 is compared with December 2023.

---

## Setup

### Prerequisites

- Python 3.12
- A running PostgreSQL server with `createdb` and `psql` available
- A PostgreSQL account with permission to create databases and roles
- A Gemini API key with access to the models configured in `agent/graph.py`

The commands below use macOS or Linux. Run them from the repository root after cloning.

### Installation

```bash
git clone https://github.com/Rithika270/NovaMart-E-commerce-Data-Analyst-Agent.git
cd NovaMart-E-commerce-Data-Analyst-Agent

python3.12 -m venv .venv
source .venv/bin/activate

python -m pip install streamlit==1.69.0 langgraph==1.3.6 langchain-core==1.9.6 \
  google-genai==3.12.0 httpx==0.29.0 psycopg2-binary==2.9.13 \
  python-dotenv==1.2.5 Faker==40.83.0
```

### Data Generation and Import

The generator writes eight CSV files to `data/` and replaces existing files with the same names.

**Use a fresh database.** The schema script drops existing NovaMart tables. The `&&` below prevents the import from running if database creation fails. If the name is already in use, choose a new name and use it throughout the setup.

```bash
python scripts/generate_data.py
createdb novamart_demo && psql -X -v ON_ERROR_STOP=1 -1 -d novamart_demo -f docs/import.sql
```

Verify the order count and date range.

```bash
psql -d novamart_demo -c "SELECT COUNT(*), MIN(order_date)::date, MAX(order_date)::date FROM orders"
```

The seeded dataset should contain 116,086 orders from 2022-01-01 through 2024-12-31.

### Database Access

Connect as the database owner using `psql -d novamart_demo`. Create a separate application role and enter a password when prompted.

```sql
CREATE ROLE novamart_reader LOGIN;
\password novamart_reader
GRANT CONNECT ON DATABASE novamart_demo TO novamart_reader;
GRANT USAGE ON SCHEMA public TO novamart_reader;
GRANT SELECT ON ALL TABLES IN SCHEMA public TO novamart_reader;
\q
```

### Environment Variables

Create a `.env` file in the repository root. Set the reader password and Gemini API key locally. The repository excludes this file from version control.

```dotenv
DB_HOST=localhost
DB_PORT=5432
DB_NAME=novamart_demo
DB_USER=novamart_reader
DB_PASSWORD=
GEMINI_API_KEY=
```

### Running the App

```bash
python -m streamlit run app.py
```

Open [localhost:8501](http://localhost:8501) in your browser.

---

## Usage

1. Select a year or month on the dashboard to review sales and customer activity.
2. Choose a question from the library or enter your own in Ask Nova.
3. Open the SQL tab to check the date range, joins and filters. Use the Table tab to inspect the underlying results.
4. Save the answer for the current session or download the results as a CSV.

The command-line interface runs the same workflow. Omit the question to start an interactive session.

```bash
python scripts/run_agent.py "How many active customers did we have in 2022?"
```

Both interfaces use Gemini quota when you submit a question. The model can receive the database schema, the question, generated SQL, query errors and sample result rows.

---

## Testing and Evaluation

Run the offline tests without a live database or Gemini connection.

```bash
python -m unittest discover -s tests
```

The tests simulate model and database responses. They cover model timeouts, fallback between models, date boundaries, active customer filters and answer formatting.

For a live check, the 2022 question above should return **2,232 active customers**. Inspect the SQL to confirm it counts distinct customers with at least one non-cancelled order during that year.

`benchmarks/ground_truth.json` contains 45 questions and reference queries for manual comparison. The agent does not load this file when generating SQL. Some reference queries use older definitions. For example, the active customer reference checks the account’s current status, which cannot establish whether a customer ordered in 2022.

---

## Key Design Decisions

**Aggregate payments separately from order items.** Order 126 has three items and one completed payment of $284.30. Joining the payment to each item and summing the payment amount would report $852.90. The dashboard calculates payment totals separately from product counts to avoid this duplication.

**Anchor relative dates to the data.** The last order in the dataset was placed in December 2024. Using the system clock for a question about the past 12 months can return zero active customers simply because the requested window falls outside the available records.

**Handle model failures and SQL errors separately.** A timeout can trigger a switch to another Gemini model within the same step. A rejected query needs a correction, so LangGraph sends the error back to the SQL generation node. The retry count displayed in the app tracks query corrections.

**Format simple counts locally.** For supported count questions, Nova tries Flash Lite first. If the result is a single positive integer, Python can format it directly and save a second model request. Zero counts still go through interpretation because they may indicate a gap in date coverage.
