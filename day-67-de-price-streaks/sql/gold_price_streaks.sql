CREATE OR REPLACE TABLE main.market_gold.price_streaks AS
WITH ranked AS (            -- 1. number the copies of each ticker + date, newest first
  SELECT ticker, trade_date, close,
         ROW_NUMBER() OVER (PARTITION BY ticker, trade_date
                            ORDER BY _ingested_at DESC) AS copy_no
  FROM main.market_silver.prices
),
with_prev AS (              -- 2. keep the newest copy, fetch yesterday's close
  SELECT ticker, trade_date, close,
         LAG(close) OVER (PARTITION BY ticker ORDER BY trade_date) AS prev_close
  FROM ranked
  WHERE copy_no = 1
),
labeled AS (                -- 3. label each day (a ticker's first day has no label)
  SELECT ticker, trade_date, close, prev_close,
         CASE WHEN close > prev_close THEN 'UP'
              WHEN close < prev_close THEN 'DOWN'
              ELSE 'FLAT' END AS direction
  FROM with_prev
  WHERE prev_close IS NOT NULL
),
islands AS (                -- 4. the trick: this difference is constant inside a streak
  SELECT ticker, trade_date, close, prev_close, direction,
         ROW_NUMBER() OVER (PARTITION BY ticker ORDER BY trade_date)
       - ROW_NUMBER() OVER (PARTITION BY ticker, direction ORDER BY trade_date) AS streak_id
  FROM labeled
),
streaks AS (                -- 5. one row per streak
  SELECT ticker, direction,
         MIN(trade_date) AS start_date,
         MAX(trade_date) AS end_date,
         COUNT(*)        AS days,
         -- prices only move one way inside a streak, so MIN/MAX give first/last
         CASE WHEN direction = 'DOWN' THEN MAX(prev_close) ELSE MIN(prev_close) END AS from_close,
         CASE WHEN direction = 'DOWN' THEN MIN(close)      ELSE MAX(close)      END AS to_close
  FROM islands
  GROUP BY ticker, direction, streak_id
)
SELECT ticker, direction, start_date, end_date, days, from_close, to_close,
       ROUND(100.0 * (to_close - from_close) / from_close, 2) AS pct_change,
       CASE WHEN end_date = MAX(end_date) OVER (PARTITION BY ticker)
            THEN 1 ELSE 0 END AS is_current
FROM streaks
