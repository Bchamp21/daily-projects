-- Databricks SQL checks for market.gold.price_indicators

-- 1) Latest signals
SELECT trade_date, ticker, signal, round(sma_s,2) sma20, round(sma_l,2) sma50, round(rsi_14,1) rsi
FROM market.gold.price_indicators
WHERE signal IS NOT NULL
ORDER BY trade_date DESC LIMIT 20;

-- 2) Warm-up rule: no SMA50 before 50 rows per ticker (expect 0)
SELECT count(*) AS bad_warmup FROM (
  SELECT sma_l, row_number() OVER (PARTITION BY ticker ORDER BY trade_date) rn
  FROM market.gold.price_indicators) WHERE rn < 50 AND sma_l IS NOT NULL;

-- 3) RSI must be 0..100 (expect 0)
SELECT count(*) AS bad_rsi FROM market.gold.price_indicators
WHERE rsi_14 < 0 OR rsi_14 > 100;

-- 4) Overbought / oversold today
SELECT ticker, rsi_14,
       CASE WHEN rsi_14 >= 70 THEN 'OVERBOUGHT' WHEN rsi_14 <= 30 THEN 'OVERSOLD' END AS zone
FROM market.gold.price_indicators
WHERE trade_date = (SELECT max(trade_date) FROM market.gold.price_indicators)
  AND (rsi_14 >= 70 OR rsi_14 <= 30);
