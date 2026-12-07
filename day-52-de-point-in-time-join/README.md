# Day 52 (DE): Point-in-time (as-of) join — no future leakage

Attach each stock's **EPS that was actually known on that trade date** to the price row.
Quarter ends Dec 27, but earnings publish Jan 29. A naive join on period_end uses Jan 29 news on Jan 2 = **leakage**.

```mermaid
flowchart LR
  P[(silver.prices<br/>ticker, trade_date)] --> J{join on<br/>available_at ≤ trade_date}
  F[(silver.fundamentals<br/>period_end, available_at, version)] --> V[latest version<br/>per publish date]
  V --> J
  J --> N[keep newest<br/>available_at]
  N --> S{age ≤ 120d?}
  S -- yes --> OK[OK]
  S -- no --> ST[STALE]
  N -- none --> M[MISSING]
  OK --> G[(gold.price_features_pit)]
  ST --> G
  M --> G
  P -.naive period_end join.-> L[leakage report]
```

- **Two times per fact**: `period_end` (what it describes) and `available_at` (when it was public). Join on `available_at`.
- **Restatements**: same publish date, higher `version` wins.
- **As-of lookup**: per ticker, sorted publish dates + binary search (`bisect_right`). In Spark: range join + `row_number()`.
- **Status**: OK / STALE (older than `--max-age`) / MISSING.
- **Leakage report**: compares to the naive join and counts rows that used the future.
- Exit codes: 0 OK, 1 STALE/MISSING, 2 leak found (with `--fail-on-leak`).

## Run
```bash
pip install -r requirements.txt
python3 -m src.cli data/prices.csv data/fundamentals.csv --fail-on-leak; echo "exit=$?"
python3 -m pytest -q
```

## Databricks (run yourself)
1. Create `market.silver.fundamentals` (ticker, period_end, available_at, eps, version) and load `data/fundamentals.csv` (Catalog → Add data → upload).
2. Run `sql/pit_join.sql` in a SQL warehouse, or add `jobs/pit_join_job.py` as a task after Silver in your Day 40 bundle.
3. Check: `SELECT status, count(*) FROM market.gold.price_features_pit GROUP BY 1;`
4. Run the leakage query at the bottom of the SQL file. Expect > 0: that is how many rows a naive join would have poisoned.
5. Bonus: add `price_features_pit` to your Day 16 Genie space and ask "P/E ratio for AAPL on Jan 2".
