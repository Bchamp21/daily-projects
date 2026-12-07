"""Databricks: point-in-time join of Silver prices to fundamentals -> Gold feature table.
Run as a job task after Silver. Tables: market.silver.prices, market.silver.fundamentals."""
from pyspark.sql import SparkSession, functions as F, Window

spark = SparkSession.builder.getOrCreate()
MAX_AGE = 120

prices = spark.table("market.silver.prices").select("ticker", "trade_date", "close")
facts = (spark.table("market.silver.fundamentals")
         # keep the latest version per (ticker, available_at): restatements win
         .withColumn("rn", F.row_number().over(
             Window.partitionBy("ticker", "available_at").orderBy(F.desc("version"))))
         .filter("rn = 1").drop("rn"))

# join every fact published on/before the trade date, then keep the newest one
cand = prices.join(facts, (prices.ticker == facts.ticker) & (facts.available_at <= prices.trade_date), "left") \
             .drop(facts.ticker)
w = Window.partitionBy("ticker", "trade_date").orderBy(F.desc_nulls_last("available_at"))
gold = (cand.withColumn("rn", F.row_number().over(w)).filter("rn = 1").drop("rn")
        .withColumn("age_days", F.datediff("trade_date", "available_at"))
        .withColumn("status", F.when(F.col("eps").isNull(), "MISSING")
                    .when(F.col("age_days") > MAX_AGE, "STALE").otherwise("OK")))

gold.write.mode("overwrite").option("overwriteSchema", "true").saveAsTable("market.gold.price_features_pit")
