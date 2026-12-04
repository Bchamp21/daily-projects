# Day 49 (DE): Freshness + volume SLA monitor

Is my Bronze → Silver → Gold data **on time** and **the right size**? One alert for the root cause, not three.

```mermaid
flowchart LR
  H[DESCRIBE HISTORY<br/>last commit] --> F{fresh?<br/>lag ≤ SLA}
  C[rows per day<br/>last 15 days] --> V{volume normal?<br/>median/MAD z}
  F --> S[status per table]
  V --> S
  S --> U{upstream<br/>breached?}
  U -- yes --> B[BLOCKED_UPSTREAM<br/>no extra page]
  U -- no --> R[OK / WARN / BREACH]
  B --> O[(market.ops.sla_checks)]
  R --> O
  O --> X[exit 2 on breach<br/>→ job alert]
```

- **Freshness**: minutes since the last Delta write vs each table's SLA.
- **Volume**: robust z-score (median + MAD) of today's rows vs history. One weird past day can't hide a new drop.
- **Floors**: under `min_rows` = BREACH; under 5 days of history = WARN, check skipped.
- **Root cause only**: tables are checked upstream-first. If Bronze is late, Silver/Gold show `BLOCKED_UPSTREAM`.
- Exit code: 0 OK, 1 WARN, 2 BREACH.

## Run
```bash
pip install -r requirements.txt
python3 -m src.cli sample_snapshot.json; echo "exit=$?"
python3 -m pytest -q
```

## Databricks
1. Upload this folder to your workspace (Repos/Git folder works).
2. `CREATE SCHEMA IF NOT EXISTS market.ops;`
3. Add `jobs/monitor_job.py` as a task after the Gold task in your Day 40 bundle, or schedule it every 30 min.
4. Run it. Then: `SELECT * FROM market.ops.sla_checks ORDER BY checked_at DESC;`
5. Test it: pause the Bronze ingest for 40 min and run again. You should see Bronze BREACH and Silver/Gold BLOCKED_UPSTREAM.
6. Bonus: build a Genie/AI-BI tile on `sla_checks` (status by table over time).
