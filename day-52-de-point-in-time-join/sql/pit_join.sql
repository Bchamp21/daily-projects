-- Databricks SQL version of the point-in-time join (same logic as jobs/pit_join_job.py)
CREATE OR REPLACE TABLE market.gold.price_features_pit AS
WITH f AS (
  SELECT * FROM market.silver.fundamentals
  QUALIFY row_number() OVER (PARTITION BY ticker, available_at ORDER BY version DESC) = 1
)
SELECT p.ticker, p.trade_date, p.close, f.eps, f.period_end, f.available_at,
       datediff(p.trade_date, f.available_at) AS age_days,
       CASE WHEN f.eps IS NULL THEN 'MISSING'
            WHEN datediff(p.trade_date, f.available_at) > 120 THEN 'STALE' ELSE 'OK' END AS status
FROM market.silver.prices p
LEFT JOIN f ON f.ticker = p.ticker AND f.available_at <= p.trade_date
QUALIFY row_number() OVER (PARTITION BY p.ticker, p.trade_date ORDER BY f.available_at DESC NULLS LAST) = 1;

-- Leakage check: rows where a naive period_end join would differ
SELECT count(*) AS leaked_rows FROM market.gold.price_features_pit g
JOIN market.silver.fundamentals f
  ON f.ticker = g.ticker AND f.period_end <= g.trade_date AND f.available_at > g.trade_date;
