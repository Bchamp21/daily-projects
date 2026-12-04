"""Databricks job: collect freshness + volume stats from Delta, run the SLA monitor, fail the task on breach.

Run as a task in the Day 40 bundle (after the Gold task) or on a 30-min schedule.
Not needed for local tests.
"""
import sys
from datetime import datetime, timezone

from pyspark.sql import SparkSession

from src.monitor import TableSLA, TableStats, evaluate, exit_code, format_report

SLAS = {
    "market.bronze.ticks": TableSLA("market.bronze.ticks", 30, min_rows=1000),
    "market.silver.ticks": TableSLA("market.silver.ticks", 60, min_rows=1000, depends_on=["market.bronze.ticks"]),
    "market.gold.daily_bars": TableSLA("market.gold.daily_bars", 120, min_rows=5, depends_on=["market.silver.ticks"]),
}
DATE_COL = {"market.bronze.ticks": "to_date(ts)", "market.silver.ticks": "to_date(ts)", "market.gold.daily_bars": "trade_date"}

spark = SparkSession.builder.getOrCreate()


def collect(table: str) -> TableStats:
    # Freshness = last Delta commit that actually wrote data
    hist = spark.sql(f"DESCRIBE HISTORY {table} LIMIT 50").where(
        "operation IN ('WRITE','MERGE','STREAMING UPDATE','CREATE TABLE AS SELECT','REPLACE TABLE AS SELECT')")
    last = hist.agg({"timestamp": "max"}).first()[0]
    # Volume = rows per day, last 15 days
    rows = spark.sql(f"""
        SELECT {DATE_COL[table]} AS d, COUNT(*) AS n FROM {table}
        WHERE {DATE_COL[table]} >= date_sub(current_date(), 15)
        GROUP BY 1 ORDER BY 1""").collect()
    today = datetime.now(timezone.utc).date()
    counts = {r.d: r.n for r in rows}
    history = [n for d, n in counts.items() if d != today]
    return TableStats(last.replace(tzinfo=None) if last else None, counts.get(today, 0), history)


now = datetime.now(timezone.utc).replace(tzinfo=None)  # DESCRIBE HISTORY timestamps are UTC
results = evaluate(SLAS, {t: collect(t) for t in SLAS}, now)
report = format_report(results)
print(report)

spark.createDataFrame(
    [(now, r.table, r.status, "; ".join(r.reasons), r.lag_minutes, r.robust_z) for r in results],
    "checked_at timestamp, table_name string, status string, detail string, lag_minutes double, robust_z double",
).write.mode("append").saveAsTable("market.ops.sla_checks")

if exit_code(results) == 2:
    sys.exit("SLA breach: see market.ops.sla_checks")  # fails the task -> bundle email alert fires
