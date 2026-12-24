-- Every check must return bad_rows = 0.
-- Check 1: every labeled day lands in exactly one streak
SELECT 'days_add_up' AS check_name, COUNT(*) AS bad_rows
FROM (
  SELECT ticker, COUNT(DISTINCT trade_date) - 1 AS expected_days
  FROM main.market_silver.prices GROUP BY ticker
) s
LEFT JOIN (
  SELECT ticker, SUM(days) AS actual_days
  FROM main.market_gold.price_streaks GROUP BY ticker
) g ON s.ticker = g.ticker
WHERE COALESCE(g.actual_days, 0) <> s.expected_days
UNION ALL
-- Check 2: two streaks in a row can never have the same direction
SELECT 'neighbors_differ', COUNT(*)
FROM (
  SELECT direction,
         LAG(direction) OVER (PARTITION BY ticker ORDER BY start_date) AS prev_direction
  FROM main.market_gold.price_streaks
) n
WHERE direction = prev_direction
UNION ALL
-- Check 3: each ticker has exactly one current streak
SELECT 'one_current', COUNT(*)
FROM (
  SELECT ticker FROM main.market_gold.price_streaks
  GROUP BY ticker HAVING SUM(is_current) <> 1
) c
