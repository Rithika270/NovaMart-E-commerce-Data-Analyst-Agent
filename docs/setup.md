# Run NovaMart locally

[Back to the project](../README.md)

The commands below use macOS or Linux, Python 3.12, and a running PostgreSQL server with `createdb` and `psql` available. Use a local PostgreSQL account that can create databases and roles. Run everything from the repository root.

## 1. Install the Python packages

```sh
python3.12 -m venv .venv
source .venv/bin/activate
python -m pip install streamlit==1.69.0 langgraph==1.3.6 langchain-core==1.9.6 google-genai==3.12.0 httpx==0.29.0 psycopg2-binary==2.9.13 python-dotenv==1.2.5 Faker==40.83.0
python -m unittest discover -s tests
```

These versions match the development environment. The tests simulate the model and database, so you can run them before setting up either service.

## 2. Generate and load the data

Use a fresh checkout. The generator writes eight CSVs under `data/` and replaces files of the same name.

**Use a new, disposable database.** [The schema script](../config/schema.sql) drops existing NovaMart tables. Keep the two database commands joined by `&&` so the import runs only if database creation succeeds. If the database already exists, stop and choose a new name throughout this guide.

```sh
python scripts/generate_data.py
createdb novamart_demo && psql -X -v ON_ERROR_STOP=1 -1 -d novamart_demo -f docs/import.sql
```

The [import](import.sql) loads parent tables first and advances the ID sequences. Check the result before starting the app.

```sh
psql -d novamart_demo -c "SELECT COUNT(*), MIN(order_date)::date, MAX(order_date)::date FROM orders"
```

Expect 116,086 orders from 2022-01-01 through 2024-12-31.

## 3. Give the app read access

Open `psql -d novamart_demo`. For a new local role, enter these commands at the psql prompt. Choose a password when prompted.

```sql
CREATE ROLE novamart_reader LOGIN;
\password novamart_reader
GRANT CONNECT ON DATABASE novamart_demo TO novamart_reader;
GRANT USAGE ON SCHEMA public TO novamart_reader;
GRANT SELECT ON ALL TABLES IN SCHEMA public TO novamart_reader;
\q
```

## 4. Configure and launch

Create a private `.env` file in the repository root. Replace the two empty values with your reader password and Gemini API key. The repository ignores this file.

```dotenv
DB_HOST=localhost
DB_PORT=5432
DB_NAME=novamart_demo
DB_USER=novamart_reader
DB_PASSWORD=
GEMINI_API_KEY=
```

```sh
python -m streamlit run app.py
```

Open [localhost:8501](http://localhost:8501). Check December’s revenue breakdown before trying a question. The dashboard reads PostgreSQL directly. Custom questions use your Gemini quota and can send schema details, generated SQL, errors and sample results to Gemini. Use synthetic data and check the [configured models](../agent/graph.py) against the models available to your account.

For the same agent in a terminal, run `python scripts/run_agent.py`. The separate `scripts/test_gemini.py` script sends live requests and bypasses the agent’s SQL checks. It is unnecessary for setup.
