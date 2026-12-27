# Day 70 · DE · Find and fill missing days

When a price row never arrives, a portfolio total drops for no real reason. This SQL finds the missing days and fills them with the last known price.

```mermaid
flowchart LR
    S[(Silver prices)] --> C[Keep newest copy<br/>per ticker + date]
    C --> G[Grid: every ticker<br/>x every day]
    G --> J[LEFT JOIN prices<br/>missing day = NULL]
    C --> J
    J --> N[COUNT real prices<br/>= fill_group]
    N --> F[Share the group's<br/>one real price]
    F --> T[(Gold prices_filled)]
    T --> K{3 checks<br/>bad_rows = 0}
```

## The trick
| day | real price | COUNT so far = group | filled price |
|---|---|---|---|
| 1 | 300 | 1 | 300 |
| 2 | 302 | **2** | 302 |
| 3 | NULL | **2** | **302** |
| 4 | NULL | **2** | **302** |
| 5 | 306 | 3 | 306 |

`COUNT(price)` skips NULLs, so missing days stay in the same group as the last real price.

## Run it locally
No database needed: SQLite comes with Python.
```bash
cd day-70-de-fill-missing-days
pip install -r requirements.txt
python run_local.py     # filled rows, totals before/after, checks
python -m pytest -q
```

## Run it in Databricks
Uses the Day 7 table `main.market_silver.prices`. The local tests use SQLite, so this part is yours to run.
1. SQL Editor: `CREATE SCHEMA IF NOT EXISTS main.market_gold;`
2. Run `sql/gold_prices_filled.sql`.
3. Run `sql/checks.sql`. Every `bad_rows` should be 0.

No Silver table yet? Upload `data/prices.csv` as a table, then change the table name in both SQL files.

## Good to know
- Filled rows are marked: `is_filled = 1`, and `days_old` says how old the price is.
- Nothing is filled before a ticker's first day.
- A day that is missing for **every** ticker is not found. A trading calendar table would fix that.
- A ticker that stopped trading keeps getting filled. Watch `days_old`.

## Try this
A price that is too old is risky. In the last `SELECT` of `gold_prices_filled.sql`, make `close` NULL when `days_old` is more than 1.
Run `python run_local.py` again: `no_empty_close` should now show 1 (MSFT on Dec 17).
