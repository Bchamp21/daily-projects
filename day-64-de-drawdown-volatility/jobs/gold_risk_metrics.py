"""Databricks PySpark job: market.silver.prices -> market.gold.risk_metrics."""

from pyspark.sql import SparkSession, Window
from pyspark.sql import functions as F

VOL_WINDOW = 20
DD_ALERT = -0.15
VOL_ALERT = 0.40


def build_risk_gold(
    spark: SparkSession,
    source_table: str = "market.silver.prices",
    target_table: str = "market.gold.risk_metrics",
    vol_window: int = VOL_WINDOW,
    dd_alert: float = DD_ALERT,
    vol_alert: float = VOL_ALERT,
) -> None:
    raw = spark.table(source_table).filter(F.col("close") > 0)

    # 1. Deterministic dedupe on (ticker, trade_date)
    w_dedupe = Window.partitionBy("ticker", "trade_date").orderBy(F.col("ingested_at").desc())
    prices = (
        raw.withColumn("_rn", F.row_number().over(w_dedupe))
        .filter(F.col("_rn") == 1)
        .drop("_rn")
    )

    # 2. Daily returns & running peak per ticker
    w_order = Window.partitionBy("ticker").orderBy("trade_date")
    w_cum = w_order.rowsBetween(Window.unboundedPreceding, Window.currentRow)
    w_vol = w_order.rowsBetween(-(vol_window - 1), Window.currentRow)

    with_ret = (
        prices.withColumn("prev_close", F.lag("close").over(w_order))
        .withColumn(
            "daily_return",
            F.when(F.col("prev_close").isNotNull(), (F.col("close") - F.col("prev_close")) / F.col("prev_close")),
        )
        .withColumn("running_peak", F.max("close").over(w_cum))
        .withColumn("drawdown", (F.col("close") - F.col("running_peak")) / F.col("running_peak"))
        .withColumn("max_drawdown", F.min("drawdown").over(w_cum))
    )

    # 3. Days underwater: reset counter at every new peak
    with_peaks = with_ret.withColumn(
        "_is_peak", F.when(F.col("close") >= F.col("running_peak"), F.lit(1)).otherwise(F.lit(0))
    ).withColumn("_peak_grp", F.sum("_is_peak").over(w_cum))

    w_peak_grp = Window.partitionBy("ticker", "_peak_grp").orderBy("trade_date")

    gold = (
        with_peaks.withColumn("days_underwater", F.row_number().over(w_peak_grp) - F.lit(1))
        .withColumn("_ret_cnt", F.count("daily_return").over(w_vol))
        .withColumn(
            "rolling_vol_ann",
            F.when(
                F.col("_ret_cnt") == F.lit(vol_window),
                F.stddev_samp("daily_return").over(w_vol) * F.sqrt(F.lit(252.0)),
            ),
        )
        .withColumn(
            "risk_flag",
            F.when(
                (F.col("drawdown") <= F.lit(dd_alert))
                | (F.col("rolling_vol_ann") >= F.lit(vol_alert)),
                F.lit("ALERT"),
            ).otherwise(F.lit("OK")),
        )
        .select(
            "ticker",
            "trade_date",
            "close",
            "daily_return",
            "running_peak",
            "drawdown",
            "max_drawdown",
            "days_underwater",
            "rolling_vol_ann",
            "risk_flag",
        )
    )

    gold.write.format("delta").mode("overwrite").option("overwriteSchema", "true").saveAsTable(target_table)


if __name__ == "__main__":
    spark = SparkSession.builder.appName("gold_risk_metrics").getOrCreate()
    build_risk_gold(spark)
