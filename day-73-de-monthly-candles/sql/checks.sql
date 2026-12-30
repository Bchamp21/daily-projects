-- Day 73 checks: every bad_rows should be 0
-- check: one_row_per_ticker_month
SELECT COUNT(*) AS bad_rows FROM (
  SELECT ticker, month FROM main.market_gold.monthly_candles
  GROUP BY ticker, month HAVING COUNT(*) > 1) x;
-- check: candle_shape_ok
SELECT COUNT(*) AS bad_rows FROM main.market_gold.monthly_candles
WHERE low > open OR low > close OR high < open OR high < close OR low > high;
-- check: no_missing_open_close
SELECT COUNT(*) AS bad_rows FROM main.market_gold.monthly_candles
WHERE open IS NULL OR close IS NULL OR trading_days = 0;
