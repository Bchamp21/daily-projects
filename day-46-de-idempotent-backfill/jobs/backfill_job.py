"""Databricks version: rebuild Gold daily bars for a date window.

Run as a job task with parameters: --start 2026-11-01 --end 2026-11-30
Idempotent because replaceWhere overwrites ONLY the window's partitions.
"""
import argparse

from pyspark.sql import SparkSession, functions as F

p = argparse.ArgumentParser()
p.add_argument("--start", required=True)
p.add_argument("--end", required=True)          # inclusive
p.add_argument("--source", default="market.silver.ticks")
p.add_argument("--target", default="market.gold.daily_bars")
a = p.parse_args()

spark = SparkSession.builder.getOrCreate()
window = f"trade_date >= '{a.start}' AND trade_date <= '{a.end}'"

bars = (spark.table(a.source)
        .withColumn("trade_date", F.to_date("ts"))
        .where(window)
        .groupBy("ticker", "trade_date")
        .agg(F.min_by("price", "ts").alias("open"),
             F.max("price").alias("high"),
             F.min("price").alias("low"),
             F.max_by("price", "ts").alias("close"),
             F.sum("qty").alias("volume")))

(bars.write.format("delta")
     .mode("overwrite")
     .option("replaceWhere", window)   # only these days are replaced
     .saveAsTable(a.target))
print(f"rebuilt {a.target} for {window}: {bars.count()} rows")
