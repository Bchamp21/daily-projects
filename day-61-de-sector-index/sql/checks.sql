-- 1. Latest level per sector
SELECT sector, trade_date, ROUND(level, 2) AS level, members, ROUND(top_weight, 2) AS top_weight
FROM market.gold.sector_index
QUALIFY ROW_NUMBER() OVER (PARTITION BY sector ORDER BY trade_date DESC) = 1;

-- 2. First day of each sector must be exactly 100 (expect 0 rows)
SELECT sector, level FROM market.gold.sector_index
QUALIFY ROW_NUMBER() OVER (PARTITION BY sector ORDER BY trade_date) = 1 AND ABS(level - 100) > 1e-9;

-- 3. Concentration: one ticker > 60% of a sector (review these)
SELECT sector, trade_date, top_weight FROM market.gold.sector_index WHERE top_weight > 0.6;

-- 4. Constituents with no prices at all (expect 0 rows)
SELECT c.ticker FROM market.ref.sector_constituents c
LEFT ANTI JOIN market.silver.prices p ON c.ticker = p.ticker;
