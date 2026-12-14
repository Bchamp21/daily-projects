# Databricks job: Silver prices -> Gold technical indicators (PySpark, window functions)
# Run in a Databricks notebook / job. Same logic as src/indicators.py (RSI uses simple avg here; see README).
from pyspark.sql import SparkSession, functions as F, Window

spark = SparkSession.builder.getOrCreate()
SHORT, LONG = 20, 50

prices = (spark.table("market.silver.prices")
          .select("ticker", "trade_date", "close")
          .dropDuplicates(["ticker", "trade_date"]))

w = Window.partitionBy("ticker").orderBy("trade_date")
ws = w.rowsBetween(-(SHORT - 1), 0)
wl = w.rowsBetween(-(LONG - 1), 0)
w14 = w.rowsBetween(-13, 0)

df = (prices
      .withColumn("rn", F.row_number().over(w))
      .withColumn("prev_close", F.lag("close").over(w))
      .withColumn("ret_1d", F.col("close") / F.col("prev_close") - 1)
      .withColumn("sma_s", F.when(F.col("rn") >= SHORT, F.avg("close").over(ws)))
      .withColumn("sma_l", F.when(F.col("rn") >= LONG, F.avg("close").over(wl)))
      .withColumn("chg", F.col("close") - F.col("prev_close"))
      .withColumn("gain", F.avg(F.greatest(F.col("chg"), F.lit(0))).over(w14))
      .withColumn("loss", F.avg(F.greatest(-F.col("chg"), F.lit(0))).over(w14))
      .withColumn("rsi_14", F.when(F.col("rn") >= 15,
                  F.when(F.col("loss") == 0, F.lit(100.0))
                   .otherwise(100 - 100 / (1 + F.col("gain") / F.col("loss")))))
      .withColumn("diff", F.col("sma_s") - F.col("sma_l"))
      .withColumn("prev_diff", F.lag("diff").over(w))
      .withColumn("signal",
                  F.when((F.col("prev_diff") <= 0) & (F.col("diff") > 0), "GOLDEN_CROSS")
                   .when((F.col("prev_diff") >= 0) & (F.col("diff") < 0), "DEATH_CROSS"))
      .drop("rn", "prev_close", "chg", "gain", "loss", "diff", "prev_diff"))

(df.write.format("delta").mode("overwrite")
   .option("overwriteSchema", "true")
   .partitionBy("ticker")
   .saveAsTable("market.gold.price_indicators"))
