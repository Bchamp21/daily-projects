# Day 45 (Python): Structured JSON logging + log report

Plain `print` logs are hard to search. Here every log line is one JSON object with a **run_id**, the **step**, **duration_ms** and **status**, and secrets are masked. A small CLI then reads the log and shows errors and p50/p95 time per step. Standard library only.

```mermaid
flowchart LR
  P[pipeline code] --> R[run_context: run_id + job fields]
  R --> S[step: start, end, duration_ms, ok/error]
  S --> F[JsonFormatter]
  F --> X[redact password / token / api_key]
  X --> L[(app.log: 1 JSON per line)]
  L --> Q[log_report.py]
  Q --> T[table: runs, errors, p50, p95 per step]
  Q --> E{any errors?}
  E -- yes --> E1[exit 1]
  E -- no --> E0[exit 0]
```

## Run
```bash
cd day-45-python-structured-logging
pip install -r requirements.txt
python3 demo.py           # 3 runs -> demo.log -> report, exit 0
FAIL=1 python3 demo.py    # 3rd run fails in transform -> exit 1
python3 src/log_report.py demo.log --run <run_id>
pytest -q
```

## Key ideas
- **contextvars** hold the run_id, so every line inside `with run_context():` gets it, even across asyncio tasks, without passing it around.
- **step()** logs start/end with `duration_ms` and `status`; on error it logs the stack and re-raises.
- **extra={...}** fields become JSON keys (`rows`, `ticker`...).
- **Redaction**: keys like `password`, `api_key`, `Authorization` inline `password=...` text and `user:pass@` in URLs become `****`.
- **Report**: nearest-rank p50/p95, skips bad lines, exit 1 if any step failed (good for CI or alerts).
- Same idea in Databricks: JSON logs -> Delta table -> query by run_id.
