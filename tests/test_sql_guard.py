from pathlib import Path
import sys
import pytest
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from build_db import build_database
from sql_guard import execute_query, UnsafeQuery

@pytest.fixture
def db(tmp_path):
    path = tmp_path / "demo.db"
    build_database(path)
    return path

def test_top_yield(db):
    _, rows = execute_query(db, "SELECT locality, area_adjusted_yield_pct FROM investment_summary ORDER BY area_adjusted_yield_pct DESC LIMIT 1")
    assert rows == [("Chandapura", 4.15)]

def test_count(db):
    _, rows = execute_query(db, "SELECT COUNT(*) FROM investment_summary")
    assert rows[0][0] == 8

@pytest.mark.parametrize("sql", [
    "DELETE FROM investment_summary",
    "SELECT * FROM sqlite_master",
    "SELECT * FROM investment_summary; DROP TABLE investment_summary",
    "WITH d AS (DELETE FROM investment_summary) SELECT * FROM d",
    "PRAGMA table_info(investment_summary)",
    "SELECT sqlite_version() FROM investment_summary",
    "WITH RECURSIVE x(n) AS (SELECT 1 UNION ALL SELECT n+1 FROM x) SELECT * FROM x",
])
def test_blocked(db, sql):
    with pytest.raises(UnsafeQuery):
        execute_query(db, sql)
