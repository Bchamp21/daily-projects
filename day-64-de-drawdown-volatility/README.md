# Day 64 · Data Engineering · Rolling volatility & max drawdown (Gold)

Silver prices → one **daily risk row per ticker** (drawdown, max drawdown, days underwater, annualized rolling volatility).

```mermaid
flowchart LR
  P[(silver.prices)] --> D[dedupe ticker + date<br/>latest ingested_at]
  D --> R[LAG close → daily_return]
  D --> PK[running MAX close → running_peak]
  PK --> DD["drawdown = (close − peak) / peak<br/>days_underwater resets at peak"]
  R --> VOL["rolling STDDEV_SAMP × √252<br/>NULL during warm-up"]
  DD --> F{drawdown ≤ −15%<br/>or vol ≥ 40%?}
  VOL --> F
  F -->|yes| A[flag = ALERT<br/>CLI exit 2]
  F -->|no| OK[flag = OK]
  A --> G[(gold.risk_metrics)]
  OK --> G
```

## Key rules
- **Deterministic dedupe**: duplicate `(ticker, trade_date)` keeps latest `ingested_at`; `close <= 0` is rejected.
- **Drawdown**: `(close - running_peak) / running_peak` is always `<= 0.0`, and `0.0` on a new high.
- **Days underwater**: counts trading days since the last peak and resets to `0` on recovery.
- **Warm-up NULL**: rolling volatility uses sample std dev (`ddof=1`) × `√252` and stays `NULL` until `W` full daily returns exist.
- **Alert exit code**: any ticker breaching `--dd-alert` or `--vol-alert` gets `ALERT` and exits `2` (so a Workflow/CI job can notify).

## Run locally
```bash
pip install -r requirements.txt
pytest -q
python src/risk_metrics.py data/prices.csv --window 5                     # exit 2 (NVDA -20% dd)
python src/risk_metrics.py data/prices.csv --window 5 --dd-alert -0.50 --vol-alert 2.0  # exit 0
```

## Run on Databricks
1. Make sure `market.silver.prices` exists (Day 7).
2. Run `sql/risk_metrics.sql` in the SQL Editor (or import `jobs/gold_risk_metrics.py` as a notebook) → `market.gold.risk_metrics`.
3. Run `sql/checks.sql` (checks 1–3 should return 0 rows; check 4 lists active risk alerts).
4. Optional: add it as a Gold task in your Workflow / Asset Bundle (Day 40) and ask Genie (Day 16) "which stock has the worst drawdown this month?".
