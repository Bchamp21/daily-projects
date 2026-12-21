-- Data quality checks for market.gold.risk_metrics

-- 1. No duplicate (ticker, trade_date) rows (expect 0 rows)
SELECT ticker, trade_date, COUNT(*) AS cnt
FROM market.gold.risk_metrics
GROUP BY ticker, trade_date
HAVING COUNT(*) > 1;

-- 2. Drawdown bounds & monotonicity (expect 0 rows)
SELECT *
FROM market.gold.risk_metrics
WHERE drawdown > 0
   OR drawdown < -1
   OR max_drawdown > drawdown
   OR days_underwater < 0;

-- 3. Warm-up check: first 20 rows per ticker must have NULL rolling_vol_ann (expect 0 rows)
WITH ranked AS (
  SELECT
    ticker,
    trade_date,
    rolling_vol_ann,
    ROW_NUMBER() OVER (PARTITION BY ticker ORDER BY trade_date) AS rn
  FROM market.gold.risk_metrics
)
SELECT *
FROM ranked
WHERE rn <= 20 AND rolling_vol_ann IS NOT NULL;

-- 4. Latest risk alerts per ticker
WITH latest AS (
  SELECT *, ROW_NUMBER() OVER (PARTITION BY ticker ORDER BY trade_date DESC) AS rn
  FROM market.gold.risk_metrics
)
SELECT ticker, trade_date, close, drawdown, max_drawdown, days_underwater, rolling_vol_ann, risk_flag
FROM latest
WHERE rn = 1 AND risk_flag = 'ALERT';
