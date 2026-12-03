"""Find missing trading days, rows on closed days, and duplicates in a price file."""
from __future__ import annotations

import csv
from collections import Counter
from dataclasses import dataclass, field
from datetime import date
from pathlib import Path

from .calendar import holiday_name, is_trading_day, next_trading_day, trading_days


@dataclass
class TickerReport:
    ticker: str
    rows: int
    first: date
    last: date
    missing: list[date] = field(default_factory=list)
    closed_day_rows: list[tuple[date, str]] = field(default_factory=list)
    duplicates: list[date] = field(default_factory=list)

    @property
    def ok(self) -> bool:
        return not (self.missing or self.closed_day_rows or self.duplicates)


def load_rows(path: str | Path) -> dict[str, list[date]]:
    """Read a CSV with 'ticker' and 'date' (YYYY-MM-DD) columns."""
    out: dict[str, list[date]] = {}
    with open(path, newline="") as f:
        reader = csv.DictReader(f)
        if not reader.fieldnames or not {"ticker", "date"} <= set(reader.fieldnames):
            raise ValueError("CSV needs 'ticker' and 'date' columns")
        for line, row in enumerate(reader, start=2):
            try:
                d = date.fromisoformat(row["date"].strip())
            except ValueError:
                raise ValueError(f"line {line}: bad date {row['date']!r}") from None
            out.setdefault(row["ticker"].strip().upper(), []).append(d)
    return out


def runs(days: list[date]) -> list[tuple[date, date]]:
    """Collapse sorted trading days into (start, end) runs of back-to-back trading days."""
    out: list[tuple[date, date]] = []
    for d in days:
        if out and next_trading_day(out[-1][1]) == d:
            out[-1] = (out[-1][0], d)
        else:
            out.append((d, d))
    return out


def check(rows: dict[str, list[date]], start: date | None = None,
          end: date | None = None) -> list[TickerReport]:
    reports = []
    for ticker in sorted(rows):
        dates = rows[ticker]
        counts = Counter(dates)
        s, e = start or min(dates), end or max(dates)
        expected = set(trading_days(s, e))
        reports.append(TickerReport(
            ticker=ticker, rows=len(dates), first=min(dates), last=max(dates),
            missing=sorted(expected - counts.keys()),
            closed_day_rows=[(d, holiday_name(d) or "weekend")
                             for d in sorted(counts) if not is_trading_day(d)],
            duplicates=sorted(d for d, c in counts.items() if c > 1),
        ))
    return reports
