"""python3 -m src.cli data/prices.csv data/fundamentals.csv [--max-age 120]
Exit 0 OK, 1 any STALE/MISSING, 2 naive join would leak (shows how many rows)."""
from __future__ import annotations
import argparse, csv, sys
from datetime import date
from .pit import Fact, as_of_join, leakage_report


def load(prices_path: str, facts_path: str):
    with open(prices_path) as fh:
        prices = [{"ticker": r["ticker"], "date": date.fromisoformat(r["date"]), "close": float(r["close"])}
                  for r in csv.DictReader(fh)]
    with open(facts_path) as fh:
        facts = [Fact(r["ticker"], date.fromisoformat(r["period_end"]), date.fromisoformat(r["available_at"]),
                      float(r["eps"]), int(r.get("version") or 1)) for r in csv.DictReader(fh)]
    return prices, facts


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("prices"); ap.add_argument("facts")
    ap.add_argument("--max-age", type=int, default=120)
    ap.add_argument("--fail-on-leak", action="store_true")
    a = ap.parse_args(argv)
    prices, facts = load(a.prices, a.facts)
    rows = as_of_join(prices, facts, a.max_age)
    print(f"{'ticker':6} {'date':10} {'close':>8} {'eps':>6} {'age':>4} status")
    for r in rows:
        eps = "" if r["fact_value"] is None else f"{r['fact_value']:.2f}"
        age = "" if r["age_days"] is None else r["age_days"]
        print(f"{r['ticker']:6} {r['date']} {r['close']:8.2f} {eps:>6} {age!s:>4} {r['status']}")
    leaks = leakage_report(prices, facts)
    print(f"\nnaive join would leak future data on {len(leaks)} of {len(rows)} rows")
    for l in leaks[:5]:
        print(f"  {l['ticker']} {l['date']}: naive eps={l['naive']} vs point-in-time eps={l['pit']}")
    if a.fail_on_leak and leaks:
        return 2
    return 1 if any(r["status"] != "OK" for r in rows) else 0


if __name__ == "__main__":
    sys.exit(main())
