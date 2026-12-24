# Day 67 · DE · Price streaks (gaps and islands)

How many days in a row has each stock gone up or down? One SQL file builds the Gold table.

```mermaid
flowchart LR
    S[(Silver prices)] --> D[Keep newest copy<br/>per ticker + date]
    D --> L[LAG: compare with<br/>previous close]
    L --> T[Label day<br/>UP / DOWN / FLAT]
    T --> I[Two row numbers<br/>subtract = streak_id]
    I --> G[(Gold price_streaks<br/>one row per streak)]
    G --> C{3 checks<br/>bad_rows = 0}
```

## The trick
| day | direction | row # (all) | row # (same direction) | difference |
|---|---|---|---|---|
| 1 | UP | 1 | 1 | **0** |
| 2 | UP | 2 | 2 | **0** |
| 3 | DOWN | 3 | 1 | **2** |
| 4 | UP | 4 | 3 | **1** |

The two UP streaks get different numbers (0 and 1), so `GROUP BY` keeps them apart.

## Run it locally
No database needed: SQLite comes with Python.
```bash
cd day-67-de-price-streaks
pip install -r requirements.txt
python run_local.py     # prints streaks + checks
python -m pytest -q
```

## Run it in Databricks
Uses the Day 7 table `main.market_silver.prices`. The local tests use SQLite, so this part is yours to run.
1. SQL Editor: `CREATE SCHEMA IF NOT EXISTS main.market_gold;`
2. Run `sql/gold_price_streaks.sql`.
3. Run `sql/checks.sql`. Every `bad_rows` should be 0.

No Silver table yet? Upload `data/prices.csv` as a table, then change the table name in both SQL files.

## Good to know
- A FLAT day ends a streak.
- A ticker's first day has no previous close, so it has no direction.
- "In a row" means rows we have. A missing trading day is not detected here.

## Try this
In `run_local.py`, make `get_streaks` return only streaks of 3 or more days. Sample data should give 2 rows.
