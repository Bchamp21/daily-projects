"""CLI: python -m ohlc data/daily.csv [--out weekly.csv] [--max-bad N]"""
from __future__ import annotations

import argparse
import csv
import sys

from .resample import parse_rows, to_weekly


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog="ohlc", description="Resample daily OHLC bars to weekly")
    ap.add_argument("csv")
    ap.add_argument("--out", help="write weekly CSV here (default: stdout)")
    ap.add_argument("--max-bad", type=int, default=0, help="allowed bad rows before exit 1")
    a = ap.parse_args(argv)

    with open(a.csv, newline="") as f:
        bars, errors = parse_rows(csv.DictReader(f))
    for e in errors:
        print(f"BAD {e}", file=sys.stderr)

    weekly = to_weekly(bars)
    out = open(a.out, "w", newline="") if a.out else sys.stdout
    w = csv.writer(out)
    w.writerow(["ticker", "week_start", "open", "high", "low", "close", "volume"])
    for b in weekly:
        w.writerow([b.ticker, b.day.isoformat(), b.open, b.high, b.low, b.close, b.volume])
    if a.out:
        out.close()
    print(f"{len(bars)} daily bars -> {len(weekly)} weekly bars, {len(errors)} bad rows", file=sys.stderr)
    return 1 if len(errors) > a.max_bad else 0


if __name__ == "__main__":
    raise SystemExit(main())
