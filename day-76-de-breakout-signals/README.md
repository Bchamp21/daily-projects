# Day 76 · DE · 20-day breakout signals (Gold)

Traders watch for a stock closing **above its highest price of the last 20 days** (a breakout) or **below its lowest** (a breakdown). This Gold table flags both, one row per ticker per day.

```mermaid
flowchart LR
    S[(Silver prices)] --> N[Keep newest copy<br/>per ticker + day]
    N --> W[Window: 20 days BEFORE today<br/>MAX high, MIN low, AVG volume]
    W --> C{close vs window}
    C -->|above high| B[BREAKOUT]
    C -->|below low| D[BREAKDOWN]
    C -->|inside| X[NONE]
    C -->|under 20 days of history| U[NULL warm-up]
    B & D & X & U --> V[volume >= 1.5x avg?<br/>volume_confirmed]
    V --> T[(Gold breakout_signals)]
    T --> K{3 checks<br/>bad_rows = 0}
```

## The trick
`ROWS BETWEEN 20 PRECEDING AND 1 PRECEDING` = the 20 rows **before** today.

| frame | includes today? | can close beat it? |
|---|---|---|
| `20 PRECEDING AND CURRENT ROW` | yes | almost never (today's high >= today's close) |
| `20 PRECEDING AND 1 PRECEDING` | **no** | yes ✅ |

`COUNT(*)` over the same window tells you when there are fewer than 20 days, so those rows get `NULL` instead of a fake signal.

## Run it locally
No database needed: SQLite comes with Python.
```bash
cd day-76-de-breakout-signals
pip install -r requirements.txt
python run_local.py     # breakout / breakdown days + checks
python -m pytest -q
```

## Run it in Databricks
Uses the Day 7 table `main.market_silver.prices`. The local tests use SQLite, so this part is yours to run.
1. SQL Editor: `CREATE SCHEMA IF NOT EXISTS main.market_gold;`
2. Run `sql/gold_breakout_signals.sql`.
3. Run `sql/checks.sql`. Every `bad_rows` should be 0.

No Silver table yet? Upload `data/prices.csv` as a table, then change the table name in both SQL files.

## Good to know
- Rows are counted, not calendar days: 20 rows = about 4 trading weeks. Missing days (see Day 70) shrink the real time span.
- The bad AAPL copy on Oct 30 (close 999) is dropped by the newest-copy step, so it doesn't fake a breakout.
- In the sample data no signal has big volume, so `volume_confirmed` is 0 everywhere. The tests prove it works on a tiny made-up file.

## Try this
Add a 55-day version (the classic "Turtle" rule) next to the 20-day one. Hint: add a second named window with `55 PRECEDING AND 1 PRECEDING`, and check which tickers have enough history.
