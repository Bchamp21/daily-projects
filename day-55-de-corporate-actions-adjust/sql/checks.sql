-- 1) Newest row per ticker must have factor = 1 (adjusted == raw today)
SELECT ticker, max_by(factor, trade_date) AS latest_factor
FROM market.gold.prices_adjusted GROUP BY ticker HAVING latest_factor <> 1;

-- 2) Unrecorded split suspects: raw move ~2x/3x/4x/5x/10x with no split on file
WITH m AS (
  SELECT ticker, trade_date,
         lag(close) OVER (PARTITION BY ticker ORDER BY trade_date) / close AS implied_ratio
  FROM market.silver.prices)
SELECT m.* FROM m
LEFT JOIN market.silver.corporate_actions a
  ON a.ticker = m.ticker AND a.ex_date = m.trade_date AND a.kind = 'split'
WHERE a.ticker IS NULL
  AND exists(array(2,3,4,5,10,20,0.5,0.2,0.1), r -> abs(m.implied_ratio / r - 1) <= 0.06);

-- 3) Raw vs adjusted daily return on a split day (raw ~ -90%, adjusted ~ normal)
SELECT ticker, trade_date, close, adj_close FROM market.gold.prices_adjusted
WHERE ticker = 'NVDA' AND trade_date BETWEEN '2024-06-05' AND '2024-06-11' ORDER BY trade_date;
