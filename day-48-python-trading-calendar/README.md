# Day 48 (Python): trading-calendar + price-gap checker

Is the market open today? Is my price table missing a day, or does it have a row on a holiday?
`tradecal` answers both with plain Python (no packages needed except pytest).

```mermaid
flowchart LR
  Y[Year] --> H[Holiday rules<br/>fixed dates + Nth Monday + Easter]
  H --> O[Observed shift<br/>Sat->Fri, Sun->Mon]
  O --> C{is_trading_day?}
  W[Weekend] --> C
  CSV[(prices.csv<br/>ticker,date)] --> G[Gap checker]
  C --> G
  G --> M[Missing days]
  G --> X[Rows on closed days]
  G --> D[Duplicates]
  M & X & D --> E{Any issue?}
  E -- yes --> F[exit 1: fail the pipeline]
  E -- no --> OK[exit 0]
```

## What it does
- Builds the 10 NYSE-style full-day holidays for any year (Good Friday comes from Easter math).
- Applies weekend "observed" rules (New Year's on Saturday is **not** moved back).
- `add_trading_days(d, n)`: T+1 settlement and "N trading days ago".
- `gaps`: per ticker, lists missing trading days (collapsed into ranges), rows on closed days, duplicates.
  Exit code 1 means issues, so it can gate a job (Airflow / Databricks Workflows).

Not covered: one-off closures (e.g. national days of mourning) and early 1 PM closes.

## Run
```bash
pip install -r requirements.txt
pytest -q
PYTHONPATH=src python -m tradecal.cli holidays 2026
PYTHONPATH=src python -m tradecal.cli is-open 2026-11-26
PYTHONPATH=src python -m tradecal.cli add 2026-11-25 1
PYTHONPATH=src python -m tradecal.cli gaps data/prices.csv   # exits 1: MSFT has issues
```

## Try this
Add `--fix-plan` to `gaps` that prints, for each missing range, the exact `--start/--end` you would pass to the Day 46 backfill job.
