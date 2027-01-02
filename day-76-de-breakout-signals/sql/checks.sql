-- Day 76 checks: every bad_rows should be 0
-- check: one_row_per_ticker_day
SELECT COUNT(*) AS bad_rows FROM (
  SELECT ticker, trade_date FROM main.market_gold.breakout_signals
  GROUP BY ticker, trade_date HAVING COUNT(*) > 1) x;
-- check: warmup_rows_have_no_signal
SELECT COUNT(*) AS bad_rows FROM main.market_gold.breakout_signals
WHERE prior_20d_high IS NULL AND signal IS NOT NULL;
-- check: signal_matches_prices
SELECT COUNT(*) AS bad_rows FROM main.market_gold.breakout_signals
WHERE (signal = 'BREAKOUT'  AND close <= prior_20d_high)
   OR (signal = 'BREAKDOWN' AND close >= prior_20d_low);
