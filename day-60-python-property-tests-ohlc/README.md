# Day 60 - Python: property-based tests for an OHLC resampler

Roll daily stock bars up to **weekly** bars, then let **Hypothesis** generate hundreds of
random inputs to prove rules that must always hold.

```mermaid
flowchart LR
  C[daily.csv] --> P[parse_rows<br/>bad rows collected]
  P --> D[dedupe ticker+day<br/>last row wins]
  D --> G[group by ticker +<br/>ISO week]
  G --> W[weekly bar<br/>open=first, close=last<br/>high=max, low=min, vol=sum]
  H[Hypothesis<br/>random bars] -. checks rules .-> W
```

## How it works
1. `Bar` refuses impossible bars (`low <= open/close <= high`, volume >= 0).
2. Duplicates for the same ticker + day: the later row wins (a correction).
3. Group by ISO week, so Dec 31 and Jan 1 stay in the same week.
4. Sort each week **by date** before picking open/close, so file order doesn't matter.
5. Property tests check: every bar is valid, volume is conserved, one bar per ticker-week,
   and shuffled input gives the same output.
6. `to_weekly_naive` (trusts file order) passes the example tests, but Hypothesis catches it.

## Run
```bash
pip install -r requirements.txt
PYTHONPATH=src python -m ohlc data/daily.csv          # exit 1: one bad row
PYTHONPATH=src python -m ohlc data/daily.csv --max-bad 1
python -m pytest -q
```

## Try this
Add a property: weekly `high` equals the max daily `high` for that ticker-week.
Then add `to_monthly` and reuse the same property tests with a different key function.
