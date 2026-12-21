-- Pure Databricks SQL version: market.silver.prices -> market.gold.risk_metrics
CREATE OR REPLACE TABLE market.gold.risk_metrics AS
WITH deduped AS (
  SELECT
    ticker,
    trade_date,
    close
  FROM (
    SELECT
      ticker,
      trade_date,
      close,
      ROW_NUMBER() OVER (PARTITION BY ticker, trade_date ORDER BY ingested_at DESC) AS rn
    FROM market.silver.prices
    WHERE close > 0
  )
  WHERE rn = 1
),
base AS (
  SELECT
    ticker,
    trade_date,
    close,
    (close - LAG(close) OVER (PARTITION BY ticker ORDER BY trade_date))
      / LAG(close) OVER (PARTITION BY ticker ORDER BY trade_date) AS daily_return,
    MAX(close) OVER (
      PARTITION BY ticker ORDER BY trade_date
      ROWS BETWEEN UNBOUNDED PRECEDING AND CURRENT ROW
    ) AS running_peak
  FROM deduped
),
dd AS (
  SELECT
    *,
    (close - running_peak) / running_peak AS drawdown,
    SUM(CASE WHEN close >= running_peak THEN 1 ELSE 0 END) OVER (
      PARTITION BY ticker ORDER BY trade_date
      ROWS BETWEEN UNBOUNDED PRECEDING AND CURRENT ROW
    ) AS peak_grp
  FROM base
),
metrics AS (
  SELECT
    ticker,
    trade_date,
    close,
    daily_return,
    running_peak,
    drawdown,
    MIN(drawdown) OVER (
      PARTITION BY ticker ORDER BY trade_date
      ROWS BETWEEN UNBOUNDED PRECEDING AND CURRENT ROW
    ) AS max_drawdown,
    ROW_NUMBER() OVER (PARTITION BY ticker, peak_grp ORDER BY trade_date) - 1 AS days_underwater,
    CASE
      WHEN COUNT(daily_return) OVER (
        PARTITION BY ticker ORDER BY trade_date
        ROWS BETWEEN 19 PRECEDING AND CURRENT ROW
      ) = 20
      THEN STDDEV_SAMP(daily_return) OVER (
        PARTITION BY ticker ORDER BY trade_date
        ROWS BETWEEN 19 PRECEDING AND CURRENT ROW
      ) * SQRT(252.0)
      ELSE NULL
    END AS rolling_vol_ann
  FROM dd
)
SELECT
  *,
  CASE
    WHEN drawdown <= -0.15 OR rolling_vol_ann >= 0.40 THEN 'ALERT'
    ELSE 'OK'
  END AS risk_flag
FROM metrics;
