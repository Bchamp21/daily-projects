# Day 46 (DE): Idempotent, resumable backfill

Rebuild Gold daily OHLCV bars for any date window, safely re-runnable.

```mermaid
flowchart LR
  A[start..end dates] --> P{plan: skip days<br/>already done}
  P --> R[read ticks for day]
  R --> G[aggregate OHLCV per ticker]
  G --> W[overwrite ONLY that day<br/>delete+insert in 1 txn<br/>= Delta replaceWhere]
  W --> L[(backfill_log: done/failed)]
  R -- error --> L
  L --> P
```

- **Idempotent**: re-running a day replaces it, never duplicates.
- **Resumable**: a crash on day 3 → next run skips days 1–2.
- **Atomic**: a failed write rolls back; old data stays.
- `force=True` rebuilds everything; `stop_on_error=False` keeps going.

## Run
```bash
pip install -r requirements.txt
python3 demo.py
python3 -m pytest -q
```

## Databricks
1. Upload `jobs/backfill_job.py` to your workspace (or add it as a task in the Day 40 bundle).
2. Make sure `market.silver.ticks` (ticker, ts, price, qty) exists.
3. Run it with parameters: `--start 2026-11-01 --end 2026-11-30`.
4. Run it again and check `SELECT trade_date, COUNT(*) FROM market.gold.daily_bars GROUP BY 1`: the counts stay the same.
5. `DESCRIBE HISTORY market.gold.daily_bars`: each run shows one WRITE with a replaceWhere predicate.
