# Day 55 (DE): Split + dividend adjusted prices

NVDA did a 10-for-1 split on 2024-06-10. Raw close went 1208 → 121. Without adjustment, every chart, return and ML feature sees a **fake -90% crash**.

```mermaid
flowchart LR
  P[(silver.prices<br/>RAW)] --> J{actions with<br/>ex_date > row date}
  A[(silver.corporate_actions<br/>split / dividend)] --> F[factor per action<br/>split 1/r · div 1-D/prev close]
  F --> J
  J --> M[multiply factors<br/>exp sum log]
  M --> G[(gold.prices_adjusted<br/>adj_close, adj_volume)]
  P --> S{raw move ≈ 2x,3x,10x<br/>and no split on file?}
  S -- yes --> X[SUSPECT_SPLIT<br/>exit 1]
```

- **Backward adjustment**: an action changes every row *before* its ex-date. The newest row keeps factor 1.0.
- **Split r**: price ÷ r, volume × r. **Dividend D**: price × (1 − D / close the day before ex-date).
- Factors **multiply** (in Spark: `exp(sum(log(f)))`).
- **Always rebuild from RAW** → idempotent; a new split correctly rewrites history.
- **Suspect check**: raw jump that looks like a split ratio but no split on file (ACME in the sample).
- Exit codes: 0 OK, 1 suspect split, 2 bad actions file.

## Run
```bash
pip install -r requirements.txt
python3 -m src.cli data/prices.csv data/actions.csv; echo "exit=$?"
python3 -m pytest -q
```

## Databricks (run yourself)
1. Create `market.silver.corporate_actions` (ticker, ex_date DATE, kind STRING, value DOUBLE) and upload `data/actions.csv` (Catalog → Add data).
2. Add `jobs/adjust_job.py` as a task after Silver in your Day 40 bundle (or run it in a notebook).
3. Run `sql/checks.sql`: query 1 should return 0 rows; query 2 lists unrecorded splits; query 3 shows raw vs adjusted on the NVDA split.
4. Point your dbt Gold returns model (Day 10) at `adj_close` instead of `close`.
