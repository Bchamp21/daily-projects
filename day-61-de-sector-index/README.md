# Day 61 · Data Engineering · Cap-weighted sector index (Gold)

Silver prices + a sector list → one **index level per sector per day** (like a mini S&P sector index).

```mermaid
flowchart LR
  P[(silver.prices)] --> J[join constituents<br/>ticker, sector, shares]
  R[(ref.sector_constituents)] --> J
  J --> M{price today?}
  M -->|yes| CAP[cap = close x shares]
  M -->|"no (≤2 days)"| ST[carry last close<br/>stale += 1]
  M -->|"no (>2 days)"| DROP[drop member]
  ST --> CAP
  CAP --> CS["common set:<br/>tickers on both days"]
  CS --> RET["return = Σcap today / Σcap yesterday − 1"]
  RET --> L["level = level × (1 + return)<br/>start = 100"]
  L --> G[(gold.sector_index)]
```

## Key rules
- **Base 100**: every sector starts at 100 on its first date.
- **Common set**: return uses only tickers priced on both days, so **a new member joining (NVDA) does not jump the index**.
- **Same as weighted returns**: Σcap_t / Σcap_{t-1} − 1 = Σ (yesterday's weight × ticker return).
- **Stale carry**: missing price → reuse last close up to 2 days, then drop.
- **Concentration**: `top_weight` > 0.6 → `CONCENTRATED`, CLI exits 2.

## Run locally
```bash
pip install -r requirements.txt
pytest -q
python src/sector_index.py data/prices.csv data/constituents.csv      # exit 2 (ENERGY = 1 stock)
python src/sector_index.py data/prices.csv data/constituents.csv 1.0  # exit 0
```

## Run on Databricks
1. Make sure `market.silver.prices` exists (Day 7).
2. Run `sql/setup_constituents.sql` in the SQL editor → `market.ref.sector_constituents` (swap in real tickers/shares).
3. Import `jobs/gold_sector_index.py` as a notebook, run it → `market.gold.sector_index`.
4. Run `sql/checks.sql` (checks 2 and 4 should return 0 rows).
5. Optional: add it as a task after Silver in your Workflow / Asset Bundle (Day 40), and ask Genie (Day 16) "which sector is up most this week?".
