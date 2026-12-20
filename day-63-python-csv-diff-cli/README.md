# Day 63 - Python: CSV snapshot diff CLI

Compare two CSV snapshots (like yesterday's table vs today's sync) by **primary key** in O(n) time, catching added, removed, and changed rows plus schema drift.

```mermaid
flowchart LR
  O[old.csv] --> I1[Index by key<br/>dict O(n) + dedupe check]
  N[new.csv] --> I2[Index by key<br/>dict O(n) + dedupe check]
  I1 --> D[Compare keys & cols<br/>--ignore / --tol]
  I2 --> D
  D --> R[DiffReport<br/>+added -removed ~changed]
  R --> E[Exit code<br/>0 same · 1 diff · 2 invalid]
```

## How it works
1. `load_indexed` reads each CSV into a `dict` keyed by your primary key (e.g. `ticker,trade_date`) so lookups are O(1) instead of nested loops.
2. Validation runs upfront: missing key columns, blank keys, or duplicate keys fail fast with exit code `2`.
3. `--ignore` skips noisy columns like `updated_at` so sync timestamps don't cause false alarms.
4. `--tol` compares numbers within a tolerance (e.g. `0.01`) so `185.20` vs `185.204` counts as unchanged.
5. Exit codes follow Unix `diff`: `0` = identical, `1` = differences found, `2` = bad input (great for CI or pipeline checks).

## Run
```bash
pip install -r requirements.txt
PYTHONPATH=src python -m csvdiff data/old_prices.csv data/new_prices.csv --key ticker,trade_date --ignore updated_at --tol 0.01
PYTHONPATH=src python -m csvdiff data/old_prices.csv data/new_prices.csv --key ticker,trade_date --ignore updated_at --tol 0.01 --json
python -m pytest -q
```

## Try this
Add a `--only-cols` flag (opposite of `--ignore`) so you can compare just `close` and `volume`, then add a pytest case proving other changed columns are skipped.
