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
        .replace("main.market_gold.prices_filled", "gold_prices_filled")
    )


def build(rows) -> sqlite3.Connection:
    """rows: (ticker, trade_date, close, ingested_at) tuples."""
    db = sqlite3.connect(":memory:")
    db.row_factory = sqlite3.Row
    db.execute("CREATE TABLE silver_prices (ticker TEXT, trade_date TEXT, close REAL, _ingested_at TEXT)")
    db.executemany("INSERT INTO silver_prices VALUES (?, ?, ?, ?)", rows)
    db.execute(local_sql("gold_prices_filled.sql"))
    return db


def get_filled(db):
    return [dict(r) for r in db.execute("SELECT * FROM gold_prices_filled ORDER BY ticker, trade_date")]


def daily_totals(db, table):
    """Value of a portfolio holding 1 share of each ticker."""
    return dict(db.execute(f"SELECT trade_date, SUM(close) FROM {table} GROUP BY trade_date").fetchall())


def run_checks(db):
    return {r["check_name"]: r["bad_rows"] for r in db.execute(local_sql("checks.sql"))}


def load_csv(path):
    with open(path, newline="") as f:
        return [(r["ticker"], r["trade_date"], float(r["close"]), r["_ingested_at"]) for r in csv.DictReader(f)]


def main() -> int:
    db = build(load_csv(HERE / "data" / "prices.csv"))
    print("Rows we filled in:")
    for r in get_filled(db):
        if r["is_filled"]:
            print(f"  {r['ticker']:<6}{r['trade_date']}  close={r['close']}  days_old={r['days_old']}")

    before = daily_totals(db, "silver_prices")
    after = daily_totals(db, "gold_prices_filled")
    print("\nPortfolio total (1 share of each):")
    print(f"  {'date':<12}{'before':>8}{'after':>8}")
    for day in sorted(after):
        print(f"  {day:<12}{before[day]:>8.0f}{after[day]:>8.0f}{'  <- false drop' if before[day] < after[day] else ''}")

    checks = run_checks(db)
    print("\nchecks:", checks)
    return 1 if any(checks.values()) else 0


if __name__ == "__main__":
    sys.exit(main())
