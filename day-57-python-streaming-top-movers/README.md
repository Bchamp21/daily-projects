# Day 57 - Python: streaming top movers (generators + bounded heaps)

Find the biggest daily gainers and losers in a prices CSV of **any size** without
loading it into memory.

```mermaid
flowchart LR
  F[prices.csv<br/>read line by line] --> R[read_rows<br/>generator, skip bad rows]
  R --> D[daily_returns<br/>1 last close per ticker]
  D --> G[TopK gainers<br/>min-heap size k]
  D --> L[TopK losers<br/>heap of -return]
  G --> O[report + exit code]
  L --> O
```

## How it works
1. `read_rows` yields one valid row at a time; bad rows are counted, not fatal.
2. `daily_returns` remembers only the last close per ticker and drops duplicate/older rows.
3. `TopK` keeps the k best items in a min-heap: a new item gets in only if it beats the smallest.
4. Losers reuse the same heap by pushing `-return`.
5. Memory = O(tickers + k), time = O(n log k). Exit 1 if bad rows exceed `--max-bad-pct`.

## Run
```bash
pip install -r requirements.txt
PYTHONPATH=src python -m movers data/prices.csv --top 2
python -m pytest -q
```

## Try this
Add `--window 5`: keep a `collections.deque(maxlen=5)` per ticker and rank by 5-day return instead of 1-day.
