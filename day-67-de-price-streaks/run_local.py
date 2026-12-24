"""Run the same Databricks SQL locally on SQLite (built into Python)."""

import csv
import sqlite3
import sys
from pathlib import Path

HERE = Path(__file__).parent


def local_sql(name: str) -> str:
    """Read a SQL file and swap the 3-part Databricks names for local ones."""
    sql = (HERE / "sql" / name).read_text()
    return (
        sql.replace("CREATE OR REPLACE TABLE", "CREATE TABLE")
        .replace("main.market_silver.prices", "silver_prices")
        .replace("main.market_gold.price_streaks", "gold_price_streaks")
    )


def build(rows) -> sqlite3.Connection:
    """rows: (ticker, trade_date, close, ingested_at) tuples."""
    db = sqlite3.connect(":memory:")
    db.row_factory = sqlite3.Row
    db.execute("CREATE TABLE silver_prices (ticker TEXT, trade_date TEXT, close REAL, _ingested_at TEXT)")
    db.executemany("INSERT INTO silver_prices VALUES (?, ?, ?, ?)", rows)
    db.execute(local_sql("gold_price_streaks.sql"))
    return db


def get_streaks(db):
    return [dict(r) for r in db.execute("SELECT * FROM gold_price_streaks ORDER BY ticker, start_date")]


def run_checks(db):
    return {r["check_name"]: r["bad_rows"] for r in db.execute(local_sql("checks.sql"))}


def load_csv(path):
    with open(path, newline="") as f:
        return [(r["ticker"], r["trade_date"], float(r["close"]), r["_ingested_at"]) for r in csv.DictReader(f)]


def main() -> int:
    db = build(load_csv(HERE / "data" / "prices.csv"))
    print(f"{'ticker':<7}{'dir':<6}{'start':<12}{'end':<12}{'days':>4}{'pct':>8}  current")
    for s in get_streaks(db):
        print(f"{s['ticker']:<7}{s['direction']:<6}{s['start_date']:<12}{s['end_date']:<12}"
              f"{s['days']:>4}{s['pct_change']:>8.2f}  {'yes' if s['is_current'] else ''}")
    checks = run_checks(db)
    print("checks:", checks)
    return 1 if any(checks.values()) else 0


if __name__ == "__main__":
    sys.exit(main())
