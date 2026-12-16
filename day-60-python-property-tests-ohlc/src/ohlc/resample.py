"""Daily -> weekly OHLC resampler, built to be checked with property-based tests."""
from __future__ import annotations

from dataclasses import dataclass
from datetime import date
from typing import Iterable


class BadBar(ValueError):
    pass


@dataclass(frozen=True)
class Bar:
    ticker: str
    day: date
    open: float
    high: float
    low: float
    close: float
    volume: int

    def __post_init__(self) -> None:
        if self.volume < 0:
            raise BadBar(f"{self.ticker} {self.day}: negative volume")
        if not (self.low <= min(self.open, self.close) and max(self.open, self.close) <= self.high):
            raise BadBar(f"{self.ticker} {self.day}: need low <= open/close <= high")


def parse_rows(rows: Iterable[dict]) -> tuple[list[Bar], list[str]]:
    """Turn CSV dict rows into Bars. Bad rows are collected, not fatal."""
    bars, errors = [], []
    for n, r in enumerate(rows, start=2):  # line 1 is the header
        try:
            bars.append(Bar(r["ticker"].strip().upper(), date.fromisoformat(r["date"]),
                            float(r["open"]), float(r["high"]), float(r["low"]),
                            float(r["close"]), int(r["volume"])))
        except (BadBar, KeyError, ValueError) as e:
            errors.append(f"line {n}: {e}")
    return bars, errors


def week_key(d: date) -> tuple[int, int]:
    iso = d.isocalendar()
    return iso[0], iso[1]  # ISO year + week (Mon-Sun), safe across New Year


def to_weekly(bars: Iterable[Bar]) -> list[Bar]:
    """One bar per (ticker, ISO week).

    open = first day's open, close = last day's close (by DATE, not file order),
    high = max, low = min, volume = sum. Duplicate (ticker, day): last row wins.
    Output is sorted, so the same input in any order gives the same output.
    """
    latest: dict[tuple[str, date], Bar] = {}
    for b in bars:
        latest[(b.ticker, b.day)] = b  # dedupe: a later correction replaces the earlier row

    groups: dict[tuple[str, tuple[int, int]], list[Bar]] = {}
    for b in latest.values():
        groups.setdefault((b.ticker, week_key(b.day)), []).append(b)

    out = []
    for (ticker, _), days in groups.items():
        days.sort(key=lambda b: b.day)
        out.append(Bar(ticker, days[0].day,  # label = first trading day in the week
                       days[0].open, max(b.high for b in days), min(b.low for b in days),
                       days[-1].close, sum(b.volume for b in days)))
    return sorted(out, key=lambda b: (b.ticker, b.day))


def to_weekly_naive(bars: Iterable[Bar]) -> list[Bar]:
    """The buggy first draft: trusts file order. Kept so a test can show Hypothesis catching it."""
    groups: dict[tuple[str, tuple[int, int]], list[Bar]] = {}
    for b in bars:
        groups.setdefault((b.ticker, week_key(b.day)), []).append(b)
    return sorted((Bar(t, d[0].day, d[0].open, max(b.high for b in d), min(b.low for b in d),
                       d[-1].close, sum(b.volume for b in d)) for (t, _), d in groups.items()),
                  key=lambda b: (b.ticker, b.day))
