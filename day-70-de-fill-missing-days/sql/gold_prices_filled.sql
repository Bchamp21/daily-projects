CREATE OR REPLACE TABLE main.market_gold.prices_filled AS
WITH ranked AS (            -- 1. number the copies of each ticker + date, newest first
  SELECT ticker, trade_date, close,
         ROW_NUMBER() OVER (PARTITION BY ticker, trade_date
                            ORDER BY _ingested_at DESC) AS copy_no
  FROM main.market_silver.prices
  WHERE close IS NOT NULL   -- an empty price counts as missing
),
clean AS (
  SELECT ticker, trade_date, close FROM ranked WHERE copy_no = 1
),
all_days AS (               -- 2. every day that at least one ticker traded
  SELECT DISTINCT trade_date FROM clean
),
tickers AS (                -- 3. each ticker starts on its own first day
  SELECT ticker, MIN(trade_date) AS first_date FROM clean GROUP BY ticker
),
grid AS (                   -- 4. one row for every ticker + day we expect
  SELECT t.ticker, d.trade_date
  FROM tickers t
  JOIN all_days d ON d.trade_date >= t.first_date
),
joined AS (                 -- 5. LEFT JOIN: a missing day stays, with a NULL price
  SELECT g.ticker, g.trade_date, c.close AS real_close
  FROM grid g
  LEFT JOIN clean c ON c.ticker = g.ticker AND c.trade_date = g.trade_date
),
grouped AS (                -- 6. the trick: COUNT skips NULLs, so it only moves on real prices
  SELECT ticker, trade_date, real_close,
         COUNT(real_close) OVER (PARTITION BY ticker ORDER BY trade_date) AS fill_group
  FROM joined
),
filled AS (                 -- 7. each group has one real price: share it with the whole group
  SELECT ticker, trade_date,
         MAX(real_close) OVER (PARTITION BY ticker, fill_group) AS close,
         ROW_NUMBER() OVER (PARTITION BY ticker, fill_group ORDER BY trade_date) - 1 AS days_old
  FROM grouped
)
SELECT ticker, trade_date, close, days_old,
       CASE WHEN days_old > 0 THEN 1 ELSE 0 END AS is_filled
FROM filled
