-- Every check must return bad_rows = 0.
-- Check 1: no ticker + day appears twice
SELECT 'no_duplicates' AS check_name, COUNT(*) AS bad_rows
FROM (
  SELECT ticker, trade_date FROM main.market_gold.prices_filled
  GROUP BY ticker, trade_date HAVING COUNT(*) > 1
) d
UNION ALL
-- Check 2: every row has a price
SELECT 'no_empty_close', COUNT(*)
FROM main.market_gold.prices_filled
WHERE close IS NULL
UNION ALL
-- Check 3: every real Silver day is in Gold and is marked as real
SELECT 'real_days_kept', COUNT(*)
FROM (
  SELECT DISTINCT ticker, trade_date FROM main.market_silver.prices
  WHERE close IS NOT NULL
) s
LEFT JOIN main.market_gold.prices_filled g
  ON g.ticker = s.ticker AND g.trade_date = s.trade_date AND g.is_filled = 0
WHERE g.ticker IS NULL
