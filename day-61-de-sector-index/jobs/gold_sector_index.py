# Databricks job: Silver prices + constituents -> Gold cap-weighted sector index (PySpark)
# Same idea as src/sector_index.py: return on the "common set" (tickers with a previous close).
# Note: lag() uses each ticker's previous available close; stale carry/drop lives in the local version.
from pyspark.sql import SparkSession, functions as F, Window

spark = SparkSession.builder.getOrCreate()

prices = (spark.table("market.silver.prices")
          .select("ticker", "trade_date", "close")
          .dropDuplicates(["ticker", "trade_date"]))
cons = spark.table("market.ref.sector_constituents")  # ticker, sector, shares

w = Window.partitionBy("ticker").orderBy("trade_date")
x = (prices.join(cons, "ticker")
     .withColumn("prev_close", F.lag("close").over(w))
     .withColumn("cap", F.col("close") * F.col("shares"))
     .withColumn("prev_cap", F.col("prev_close") * F.col("shares")))

daily = (x.groupBy("sector", "trade_date").agg(
            F.sum(F.when(F.col("prev_cap").isNotNull(), F.col("cap"))).alias("cap_common"),
            F.sum("prev_cap").alias("prev_cap_common"),
            F.count("*").alias("members"),
            (F.max("cap") / F.sum("cap")).alias("top_weight"))
         .withColumn("daily_return", F.col("cap_common") / F.col("prev_cap_common") - 1))

ws = Window.partitionBy("sector").orderBy("trade_date").rowsBetween(Window.unboundedPreceding, 0)
gold = daily.withColumn(
    "level", F.lit(100.0) * F.exp(F.sum(F.log1p(F.coalesce("daily_return", F.lit(0.0)))).over(ws)))

gold.write.mode("overwrite").saveAsTable("market.gold.sector_index")
