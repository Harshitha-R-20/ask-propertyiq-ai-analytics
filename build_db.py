"""Build a demo SQLite database from the public aggregate summary."""
import csv
import sqlite3
from pathlib import Path

ROOT = Path(__file__).resolve().parent
CSV = ROOT / "data" / "aggregate_investment_summary.csv"
DB = ROOT / "propertyiq_demo.db"

def build_database(db_path=DB):
    db_path = Path(db_path)
    if db_path.exists():
        db_path.unlink()
    with sqlite3.connect(db_path) as con:
        con.execute("""CREATE TABLE investment_summary (
            locality TEXT PRIMARY KEY,
            property_count_rental INTEGER,
            property_count_sale INTEGER,
            median_rent REAL,
            median_rent_per_sqft REAL,
            median_price_lakh REAL,
            median_price_per_sqft REAL,
            gross_rental_yield_pct REAL,
            area_adjusted_yield_pct REAL,
            sample_quality TEXT
        )""")
        with CSV.open(encoding="utf-8", newline="") as fh:
            rows = list(csv.DictReader(fh))
        fields = list(rows[0])
        con.executemany(
            f"INSERT INTO investment_summary ({','.join(fields)}) VALUES ({','.join('?' for _ in fields)})",
            [[row[c] for c in fields] for row in rows],
        )
    return len(rows)

if __name__ == "__main__":
    print(f"Created {DB.name} with {build_database()} aggregate locality records")
