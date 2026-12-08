"""Read-only SQLite execution with a strict table/function allowlist."""
import re
import sqlite3
from pathlib import Path

ALLOWED_TABLES = {"investment_summary"}
ALLOWED_FUNCTIONS = {
    "count", "avg", "sum", "min", "max", "round", "abs", "nullif",
    "coalesce", "lower", "upper", "length", "total", "ifnull"
}

class UnsafeQuery(ValueError):
    pass

def normalize_sql(sql):
    sql = sql.strip()
    sql = re.sub(r"^```(?:sql)?\s*", "", sql, flags=re.I)
    sql = re.sub(r"\s*```$", "", sql)
    if not re.match(r"^(select|with)\b", sql, flags=re.I):
        raise UnsafeQuery("Only SELECT queries and SELECT-based CTEs are allowed.")
    sql = sql.rstrip().rstrip(";").rstrip()
    if ";" in sql:
        raise UnsafeQuery("Multiple SQL statements are blocked.")
    if len(sql) > 6500:
        raise UnsafeQuery("SQL is too long.")
    return sql

def execute_query(database, sql, max_rows=100):
    sql = normalize_sql(sql)
    db_path = Path(database).resolve()
    if not db_path.exists():
        raise FileNotFoundError(f"Demo database not found: {db_path.name}")
    con = sqlite3.connect(db_path.as_uri() + "?mode=ro&immutable=1", uri=True)
    con.execute("PRAGMA query_only = ON")
    con.execute("PRAGMA trusted_schema = OFF")
    con.execute("PRAGMA busy_timeout = 1000")
    ticks = [0]
    def progress():
        ticks[0] += 1
        return int(ticks[0] > 250)
    con.set_progress_handler(progress, 1000)
    def authorize(op, arg1, arg2, db, trigger):
        if op == sqlite3.SQLITE_SELECT:
            return sqlite3.SQLITE_OK
        if op == sqlite3.SQLITE_READ:
            return sqlite3.SQLITE_OK if (arg1 or "").lower() in ALLOWED_TABLES else sqlite3.SQLITE_DENY
        if op == sqlite3.SQLITE_FUNCTION:
            return sqlite3.SQLITE_OK if (arg2 or "").lower() in ALLOWED_FUNCTIONS else sqlite3.SQLITE_DENY
        return sqlite3.SQLITE_DENY
    con.set_authorizer(authorize)
    try:
        cur = con.execute(sql)
        if cur.description is None:
            raise UnsafeQuery("Only queries returning data are allowed.")
        cols = [c[0] for c in cur.description]
        rows = cur.fetchmany(max_rows + 1)
        if len(rows) > max_rows:
            raise UnsafeQuery("The result is too large. Ask a more focused question.")
        return cols, rows
    except sqlite3.DatabaseError as exc:
        raise UnsafeQuery("The SQL was blocked or invalid for this dataset.") from exc
    finally:
        con.close()
