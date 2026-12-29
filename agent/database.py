"""PostgreSQL schema discovery and read-only query execution."""

import os
import psycopg2
from psycopg2 import sql as psycopg2_sql


MAX_ROWS = 1000


def get_connection():
    return psycopg2.connect(
        dbname=os.getenv("DB_NAME"),
        user=os.getenv("DB_USER"),
        password=os.getenv("DB_PASSWORD"),
        host=os.getenv("DB_HOST"),
        port=os.getenv("DB_PORT"),
    )


def get_schema_info():
    """Describe tables, allowed values and foreign keys for the SQL prompt."""
    conn = get_connection()
    try:
        cur = conn.cursor()

        cur.execute("""
            SELECT table_name
            FROM information_schema.tables
            WHERE table_schema = 'public'
            ORDER BY table_name;
        """)
        tables = [row[0] for row in cur.fetchall()]

        schema_parts = []

        for table in tables:
            cur.execute(
                """
                SELECT
                    c.column_name,
                    c.data_type,
                    c.is_nullable,
                    c.column_default,
                    c.character_maximum_length
                FROM information_schema.columns c
                WHERE c.table_schema = 'public'
                  AND c.table_name = %s
                ORDER BY c.ordinal_position;
            """,
                (table,),
            )
            columns = cur.fetchall()

            cur.execute(
                """
                SELECT
                    con.conname,
                    pg_get_constraintdef(con.oid)
                FROM pg_constraint con
                JOIN pg_class rel ON rel.oid = con.conrelid
                JOIN pg_namespace nsp ON nsp.oid = rel.relnamespace
                WHERE rel.relname = %s
                  AND nsp.nspname = 'public'
                  AND con.contype = 'c';
            """,
                (table,),
            )
            checks = cur.fetchall()

            lines = [f"\nTable: {table}"]
            lines.append("  Columns:")
            for col_name, data_type, nullable, default, max_len in columns:
                if col_name == "created_at":
                    continue
                type_str = data_type
                if max_len:
                    type_str = f"{data_type}({max_len})"
                nullable_str = "" if nullable == "YES" else " NOT NULL"
                lines.append(f"    - {col_name}: {type_str}{nullable_str}")

            relevant_checks = []
            for name, definition in checks:
                # Only include value-list constraints, not simple range checks
                if "IN" in definition.upper() or "ANY" in definition.upper():
                    relevant_checks.append(definition)
            if relevant_checks:
                lines.append("  Valid values:")
                for check in relevant_checks:
                    lines.append(f"    {check}")

            schema_parts.append("\n".join(lines))

        cur.execute("""
            SELECT
                tc.table_name AS from_table,
                kcu.column_name AS from_column,
                ccu.table_name AS to_table,
                ccu.column_name AS to_column
            FROM information_schema.table_constraints tc
            JOIN information_schema.key_column_usage kcu
                ON tc.constraint_name = kcu.constraint_name
            JOIN information_schema.constraint_column_usage ccu
                ON tc.constraint_name = ccu.constraint_name
            WHERE tc.constraint_type = 'FOREIGN KEY'
              AND tc.table_schema = 'public'
            ORDER BY tc.table_name;
        """)
        fks = cur.fetchall()

        if fks:
            fk_lines = ["\n\nRelationships (Foreign Keys):"]
            for from_table, from_col, to_table, to_col in fks:
                fk_lines.append(f"  {from_table}.{from_col} -> {to_table}.{to_col}")
            schema_parts.append("\n".join(fk_lines))

        return "\n".join(schema_parts)

    finally:
        conn.close()


def validate_query(query: str) -> tuple[bool, str]:
    """Check the query text before opening a read-only transaction."""
    normalized = query.strip().upper()

    lines = []
    for line in normalized.split("\n"):
        if "--" in line:
            line = line[: line.index("--")]
        lines.append(line)
    normalized = " ".join(lines).strip()

    if not normalized.startswith("SELECT") and not normalized.startswith("WITH"):
        return False, "Only SELECT queries are allowed. The agent cannot modify data."

    dangerous = [
        "INSERT",
        "UPDATE",
        "DELETE",
        "DROP",
        "ALTER",
        "CREATE",
        "TRUNCATE",
        "GRANT",
        "REVOKE",
        "EXECUTE",
        "EXEC",
        "INTO",
        "COPY",
    ]
    for keyword in dangerous:
        import re

        if re.search(rf"\b{keyword}\b", normalized):
            if keyword == "INTO":
                # PostgreSQL enforces read-only mode for this case.
                pass
            else:
                return (
                    False,
                    f"Query contains '{keyword}' which is not allowed. Only read operations are permitted.",
                )

    return True, ""


def execute_query(query: str) -> dict:
    """Return columns, rows and a truncation flag, or the query error."""
    is_valid, error_msg = validate_query(query)
    if not is_valid:
        return {"success": False, "error": error_msg}

    normalized = query.strip().upper()
    if "LIMIT" not in normalized:
        # Fetch one extra row to detect truncated results.
        query = query.rstrip().rstrip(";") + f"\nLIMIT {MAX_ROWS + 1}"

    conn = get_connection()
    try:
        cur = conn.cursor()

        cur.execute("SET TRANSACTION READ ONLY;")

        cur.execute(query)

        columns = [desc[0] for desc in cur.description]
        rows = cur.fetchall()

        truncated = len(rows) > MAX_ROWS
        if truncated:
            rows = rows[:MAX_ROWS]

        return {
            "success": True,
            "columns": columns,
            "rows": rows,
            "row_count": len(rows),
            "truncated": truncated,
        }

    except psycopg2.Error as e:
        return {"success": False, "error": str(e)}
    finally:
        conn.close()


def get_sample_data(table_name: str, limit: int = 3) -> str:
    conn = get_connection()
    try:
        cur = conn.cursor()

        cur.execute(
            """
            SELECT table_name FROM information_schema.tables
            WHERE table_schema = 'public' AND table_name = %s;
        """,
            (table_name,),
        )

        if not cur.fetchone():
            return f"Table '{table_name}' does not exist."

        query = psycopg2_sql.SQL("SELECT * FROM {} LIMIT %s").format(
            psycopg2_sql.Identifier(table_name)
        )
        cur.execute(query, (limit,))

        columns = [desc[0] for desc in cur.description]
        rows = cur.fetchall()

        lines = [f"Sample data from {table_name}:"]
        lines.append(" | ".join(columns))
        lines.append("-" * 60)
        for row in rows:
            lines.append(" | ".join(str(val) for val in row))

        return "\n".join(lines)

    finally:
        conn.close()
