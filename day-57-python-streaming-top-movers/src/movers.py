"""Streaming top movers: find the biggest daily gainers/losers in a CSV of any size.

Memory stays small: rows are read lazily (generators), each ticker keeps only its
last close, and the top-k lists live in bounded heaps of size k.
"""
from __future__ import annotations

import argparse
import csv
import heapq
import sys
from dataclasses import dataclass, field
from typing import Iterable, Iterator


@dataclass(frozen=True)
class Row:
    ticker: str
    date: str  # ISO yyyy-mm-dd, so string order == date order
    close: float


@dataclass
class Stats:
    rows: int = 0
    bad: int = 0
    out_of_order: int = 0
    returns: int = 0
    errors: list[str] = field(default_factory=list)


def read_rows(lines: Iterable[str], stats: Stats) -> Iterator[Row]:
    """Yield valid rows one at a time; count and skip bad ones."""
    for n, rec in enumerate(csv.DictReader(lines), start=2):
        stats.rows += 1
        try:
            ticker = rec["ticker"].strip().upper()
            date = rec["date"].strip()
            close = float(rec["close"])
            if not ticker or len(date) != 10 or close <= 0:
                raise ValueError("empty ticker, bad date or close <= 0")
        except (KeyError, ValueError, TypeError, AttributeError) as e:
            stats.bad += 1
            if len(stats.errors) < 100:
                stats.errors.append(f"line {n}: {e}")
            continue
        yield Row(ticker, date, close)


def daily_returns(rows: Iterable[Row], stats: Stats) -> Iterator[tuple[float, str, str]]:
    """Yield (return, ticker, date). Keeps one last close per ticker - O(tickers) memory."""
    last: dict[str, Row] = {}
    for r in rows:
        prev = last.get(r.ticker)
        if prev is not None and r.date <= prev.date:
            stats.out_of_order += 1  # duplicate or older row: ignore it
            continue
        if prev is not None:
            stats.returns += 1
            yield (r.close / prev.close - 1.0, r.ticker, r.date)
        last[r.ticker] = r


class TopK:
    """Bounded min-heap: keeps the k largest items seen, O(log k) per push."""

    def __init__(self, k: int):
        if k < 1:
            raise ValueError("k must be >= 1")
        self.k = k
        self.heap: list[tuple] = []

    def push(self, item: tuple) -> None:
        if len(self.heap) < self.k:
            heapq.heappush(self.heap, item)
        elif item > self.heap[0]:          # beats the smallest of the top-k
            heapq.heapreplace(self.heap, item)

    def result(self) -> list[tuple]:
        return sorted(self.heap, reverse=True)


def top_movers(lines: Iterable[str], k: int = 3):
    stats = Stats()
    gainers, losers = TopK(k), TopK(k)
    for ret, ticker, date in daily_returns(read_rows(lines, stats), stats):
        gainers.push((ret, ticker, date))
        losers.push((-ret, ticker, date))   # negate -> biggest drop is "largest"
    lose = [(-r, t, d) for r, t, d in losers.result()]
    return gainers.result(), lose, stats


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(description="Top daily gainers/losers from a prices CSV")
    p.add_argument("csv")
    p.add_argument("--top", type=int, default=3)
    p.add_argument("--max-bad-pct", type=float, default=10.0,
                   help="exit 1 if more than this %% of rows are bad")
    a = p.parse_args(argv)
    with open(a.csv, newline="") as f:      # file object = lazy line iterator
        gain, lose, st = top_movers(f, a.top)
    for title, items in (("TOP GAINERS", gain), ("TOP LOSERS", lose)):
        print(title)
        for ret, t, d in items:
            print(f"  {t:<6} {d}  {ret:+.2%}")
    print(f"rows={st.rows} bad={st.bad} out_of_order={st.out_of_order} returns={st.returns}")
    for e in st.errors[:5]:
        print("  BAD", e)
    bad_pct = 100.0 * st.bad / st.rows if st.rows else 0.0
    if bad_pct > a.max_bad_pct:
        print(f"FAIL: {bad_pct:.1f}% bad rows > {a.max_bad_pct}%", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
