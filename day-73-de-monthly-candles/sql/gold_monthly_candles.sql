-- Day 73 Gold: monthly candles from daily Silver prices
-- Runs in Databricks SQL. run_local.py runs the same SELECT on SQLite.
CREATE OR REPLACE TABLE main.market_gold.monthly_candles AS
WITH newest AS (            -- 1. keep the newest copy of each ticker + day
  SELECT *, ROW_NUMBER() OVER (
           PARTITION BY ticker, trade_date ORDER BY ingested_at DESC) AS copy_rank
  FROM main.market_silver.prices
),
daily AS (                  -- 2. tag each day with its month and its place in the month
  SELECT ticker, trade_date, open, high, low, close, volume,
         substr(trade_date, 1, 7) AS month,
         ROW_NUMBER() OVER (PARTITION BY ticker, substr(trade_date, 1, 7)
                            ORDER BY trade_date ASC)  AS day_from_start,
         ROW_NUMBER() OVER (PARTITION BY ticker, substr(trade_date, 1, 7)
                            ORDER BY trade_date DESC) AS day_from_end
  FROM newest
  WHERE copy_rank = 1
),
monthly AS (                -- 3. one candle per ticker + month
  SELECT ticker, month,
         MAX(CASE WHEN day_from_start = 1 THEN open END)  AS open,   -- first day's open
         MAX(high)                                         AS high,
         MIN(low)                                          AS low,
         MAX(CASE WHEN day_from_end = 1 THEN close END)   AS close,  -- last day's close
         SUM(volume)                                       AS volume,
         COUNT(*)                                          AS trading_days,
         MAX(trade_date)                                   AS last_day
  FROM daily
  GROUP BY ticker, month
)
SELECT m.*,
       ROUND(100.0 * (close - LAG(close) OVER (PARTITION BY ticker ORDER BY month))
             / LAG(close) OVER (PARTITION BY ticker ORDER BY month), 2) AS return_pct,
       CASE WHEN month = (SELECT MAX(month) FROM monthly) THEN 1 ELSE 0 END AS is_partial
FROM monthly m
ORDER BY ticker, month;
