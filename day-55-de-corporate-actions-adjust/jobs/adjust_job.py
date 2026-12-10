"""Databricks: rebuild market.gold.prices_adjusted from RAW Silver prices + corporate actions.
Tables: market.silver.prices (ticker, trade_date, close, volume),
        market.silver.corporate_actions (ticker, ex_date, kind, value)."""
from pyspark.sql import SparkSession, functions as F, Window

spark = SparkSession.builder.getOrCreate()
prices = spark.table("market.silver.prices").select("ticker", "trade_date", "close", "volume")
acts = spark.table("market.silver.corporate_actions")

# raw close on the trading day before each ex_date (for dividend factor)
w_prev = Window.partitionBy("ticker").orderBy("trade_date")
p_prev = prices.withColumn("next_date", F.lead("trade_date").over(w_prev))
acts_f = (acts.join(p_prev.select("ticker", F.col("next_date").alias("ex_date"), F.col("close").alias("prev_close")),
                    ["ticker", "ex_date"], "left")
          .withColumn("pf", F.when(F.col("kind") == "split", 1 / F.col("value"))
                             .otherwise(1 - F.col("value") / F.col("prev_close")))
          .withColumn("vf", F.when(F.col("kind") == "split", F.col("value")).otherwise(F.lit(1.0))))

# product of all factors with ex_date AFTER the row date: exp(sum(log(f)))
joined = prices.alias("p").join(acts_f.alias("a"),
                                (F.col("p.ticker") == F.col("a.ticker")) & (F.col("a.ex_date") > F.col("p.trade_date")), "left")
gold = (joined.groupBy("p.ticker", "p.trade_date", "p.close", "p.volume")
        .agg(F.coalesce(F.exp(F.sum(F.log("a.pf"))), F.lit(1.0)).alias("factor"),
             F.coalesce(F.exp(F.sum(F.log("a.vf"))), F.lit(1.0)).alias("vfactor"))
        .withColumn("adj_close", F.round(F.col("close") * F.col("factor"), 4))
        .withColumn("adj_volume", F.round(F.col("volume") * F.col("vfactor")).cast("long"))
        .drop("vfactor"))

# full rebuild from raw each run = idempotent; a new split rewrites history correctly
gold.write.mode("overwrite").option("overwriteSchema", "true").saveAsTable("market.gold.prices_adjusted")
