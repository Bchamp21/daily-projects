# Day 58 · Data Engineering · Moving averages + signals (Gold)

Silver prices → Gold **technical indicators** per ticker with window functions:
daily return, SMA20 / SMA50, RSI-14, and **golden / death cross** signals.

```mermaid
flowchart LR
  S[(silver.prices)] --> D[dedupe ticker+date]
  D --> W["Window<br/>PARTITION BY ticker<br/>ORDER BY trade_date"]
  W --> SMA["SMA20 / SMA50<br/>NULL until full window"]
  W --> RSI[RSI-14]
  SMA --> X{"SMA20 - SMA50<br/>changes sign?"}
  X -->|"- to +"| G[GOLDEN_CROSS]
  X -->|"+ to -"| K[DEATH_CROSS]
  G & K & RSI --> T[(gold.price_indicators)]
```

## Key rules
- **Warm-up = NULL**: SMA50 on day 3 would be a fake average of 3 rows. Not computed until 50 rows exist.
- **Per ticker**: `PARTITION BY ticker` so AAPL never mixes into MSFT.
- **Cross = sign change** of (SMA20 − SMA50) between yesterday and today, only when both days have full windows.
- RSI: Wilder smoothing locally; the Spark job uses a simple 14-row average (common, easier in SQL windows). Same 0–100 range.

## Run locally
```bash
pip install -r requirements.txt
pytest -q
python src/indicators.py data/prices.csv 5 20
```

## Run on Databricks
1. Make sure `market.silver.prices` exists (Day 7).
2. Import `jobs/gold_indicators.py` as a notebook, run it → `market.gold.price_indicators`.
3. Run `sql/checks.sql` in the SQL editor (checks 2 and 3 should return 0).
4. Optional: add it as a task after Silver in your Workflow / Asset Bundle (Day 40).
