# Day 73 · DE · Monthly candles (Gold)

Daily prices are too many rows for a monthly report. This Gold table rolls each ticker's days into **one candle per month**: open, high, low, close, volume, and % return vs last month.

```mermaid
flowchart LR
    S[(Silver prices)] --> N[Keep newest copy<br/>per ticker + day]
    N --> R[Number days in month<br/>from start + from end]
    R --> G[GROUP BY ticker, month]
    G --> O[open = day 1 open<br/>close = last day close<br/>high = MAX, low = MIN]
    O --> L[LAG close<br/>= return_pct]
    L --> T[(Gold monthly_candles)]
    T --> K{3 checks<br/>bad_rows = 0}
```

## The trick
MAX and MIN work in a GROUP BY. "First" and "last" don't. So number each day twice:

| day | day_from_start | day_from_end | used for |
|---|---|---|---|
| Nov 2 | **1** | 21 | open |
| Nov 3 | 2 | 20 | |
| ... | | | |
| Nov 30 | 21 | **1** | close |

Then `MAX(CASE WHEN day_from_start = 1 THEN open END)` picks the one open you want.

## Run it locally
No database needed: SQLite comes with Python.
```bash
cd day-73-de-monthly-candles
pip install -r requirements.txt
python run_local.py     # 9 candles + checks
python -m pytest -q
```

## Run it in Databricks
Uses the Day 7 table `main.market_silver.prices`. The local tests use SQLite, so this part is yours to run.
1. SQL Editor: `CREATE SCHEMA IF NOT EXISTS main.market_gold;`
2. Run `sql/gold_monthly_candles.sql`.
3. Run `sql/checks.sql`. Every `bad_rows` should be 0.

No Silver table yet? Upload `data/prices.csv` as a table, then change the table name in both SQL files.

## Good to know
- The sample data has a bad AAPL copy on Oct 30 (close 999). The newer copy wins, so the candle is right.
- `is_partial = 1` marks the newest month. It isn't finished, so don't compare its return to full months.
- The first month of each ticker has `return_pct` = NULL (no month before it).
- In Databricks you could also use `min_by(open, trade_date)` / `max_by(close, trade_date)`. SQLite doesn't have them, so this file uses ROW_NUMBER.

## Try this
Add a weekly version. Copy the SQL and change the month key to the week's Monday.
Hint: in SQLite use `date(trade_date, 'weekday 0', '-6 days')`; in Databricks use `date_trunc('WEEK', trade_date)`.
