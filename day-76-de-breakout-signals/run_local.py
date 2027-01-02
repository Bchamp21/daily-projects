"""Run the Day 76 Gold SQL on SQLite (no Databricks needed)."""
import csv
import sqlite3
from pathlib import Path

HERE = Path(__file__).parent
GOLD = "main.market_gold.breakout_signals"
SILVER = "main.market_silver.prices"


def local(sql: str) -> str:
    """Point the Databricks table names at local SQLite tables."""
    return sql.replace(GOLD, "breakout_signals").replace(SILVER, "prices")


def build(csv_path: Path = HERE / "data" / "prices.csv") -> sqlite3.Connection:
    con = sqlite3.connect(":memory:")
    con.execute("CREATE TABLE prices (ticker TEXT, trade_date TEXT, open REAL, high REAL,"
                " low REAL, close REAL, volume INTEGER, ingested_at TEXT)")
    with open(csv_path, newline="") as f:
        rows = [(r["ticker"], r["trade_date"], float(r["open"]), float(r["high"]),
                 float(r["low"]), float(r["close"]), int(r["volume"]), r["ingested_at"])
                for r in csv.DictReader(f)]
    con.executemany("INSERT INTO prices VALUES (?,?,?,?,?,?,?,?)", rows)
    sql = local((HERE / "sql" / "gold_breakout_signals.sql").read_text())
    sql = sql.replace("CREATE OR REPLACE TABLE breakout_signals AS",
                      "DROP TABLE IF EXISTS breakout_signals;\nCREATE TABLE breakout_signals AS")
    con.executescript(sql)
    return con


def run_checks(con: sqlite3.Connection) -> dict:
    text = local((HERE / "sql" / "checks.sql").read_text())
    results, name = {}, None
    for block in text.split(";"):
        for line in block.splitlines():
            if line.startswith("-- check:"):
                name = line.split(":", 1)[1].strip()
        body = "\n".join(l for l in block.splitlines() if not l.startswith("--")).strip()
        if body and name:
            results[name] = con.execute(body).fetchone()[0]
    return results


def main() -> int:
    con = build()
    print("ticker | trade_date | close | prior_20d_high | prior_20d_low | signal | volume_confirmed")
    for row in con.execute("SELECT ticker, trade_date, close, prior_20d_high, prior_20d_low, signal,"
                           " volume_confirmed FROM breakout_signals"
                           " WHERE signal IN ('BREAKOUT', 'BREAKDOWN') ORDER BY ticker, trade_date"):
        print(" | ".join(str(v) for v in row))
    checks = run_checks(con)
    print("\nchecks:", checks)
    return 0 if all(v == 0 for v in checks.values()) else 1


if __name__ == "__main__":
    raise SystemExit(main())
