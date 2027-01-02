-- Day 76 Gold: 20-day breakout / breakdown signals from daily Silver prices
-- Runs in Databricks SQL. run_local.py runs the same SELECT on SQLite.
CREATE OR REPLACE TABLE main.market_gold.breakout_signals AS
WITH newest AS (            -- 1. keep the newest copy of each ticker + day
  SELECT *, ROW_NUMBER() OVER (
           PARTITION BY ticker, trade_date ORDER BY ingested_at DESC) AS copy_rank
  FROM main.market_silver.prices
),
windowed AS (               -- 2. look back at the 20 days BEFORE today (not today itself)
  SELECT ticker, trade_date, close, volume,
         MAX(high)   OVER w AS prior_20d_high,
         MIN(low)    OVER w AS prior_20d_low,
         AVG(volume) OVER w AS prior_20d_avg_volume,
         COUNT(*)    OVER w AS prior_days
  FROM newest
  WHERE copy_rank = 1
  WINDOW w AS (PARTITION BY ticker ORDER BY trade_date
               ROWS BETWEEN 20 PRECEDING AND 1 PRECEDING)
)
SELECT ticker, trade_date, close, volume,
       CASE WHEN prior_days = 20 THEN prior_20d_high END AS prior_20d_high,
       CASE WHEN prior_days = 20 THEN prior_20d_low  END AS prior_20d_low,
       CASE WHEN prior_days < 20 THEN NULL          -- 3. warm-up: not enough history yet
            WHEN close > prior_20d_high THEN 'BREAKOUT'
            WHEN close < prior_20d_low  THEN 'BREAKDOWN'
            ELSE 'NONE' END AS signal,
       CASE WHEN prior_days = 20 AND volume >= 1.5 * prior_20d_avg_volume
            THEN 1 ELSE 0 END AS volume_confirmed   -- 4. big volume = stronger signal
FROM windowed
ORDER BY ticker, trade_date;
