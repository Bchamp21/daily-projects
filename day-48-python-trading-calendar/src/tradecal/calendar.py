"""US stock-market (NYSE-style) trading calendar, pure stdlib.

Covers the 10 regular full-day holidays with weekend 'observed' rules.
Not covered: one-off closures (e.g. days of mourning) and early 1 PM closes.
"""
from __future__ import annotations

from datetime import date, timedelta
from functools import lru_cache

ONE = timedelta(days=1)


def easter(year: int) -> date:
    """Western Easter Sunday (anonymous Gregorian algorithm)."""
    a, b, c = year % 19, year // 100, year % 100
    d, e = b // 4, b % 4
    f = (b + 8) // 25
    g = (b - f + 1) // 3
    h = (19 * a + b - d - g + 15) % 30
    i, k = c // 4, c % 4
    l = (32 + 2 * e + 2 * i - h - k) % 7
    m = (a + 11 * h + 22 * l) // 451
    month = (h + l - 7 * m + 114) // 31
    day = (h + l - 7 * m + 114) % 31 + 1
    return date(year, month, day)


def nth_weekday(year: int, month: int, weekday: int, n: int) -> date:
    """n-th weekday of a month (weekday: Mon=0 .. Sun=6, n starts at 1)."""
    d = date(year, month, 1)
    d += timedelta(days=(weekday - d.weekday()) % 7)
    return d + timedelta(weeks=n - 1)


def last_weekday(year: int, month: int, weekday: int) -> date:
    first_next = date(year + (month == 12), month % 12 + 1, 1)
    d = first_next - ONE
    return d - timedelta(days=(d.weekday() - weekday) % 7)


def observed(d: date, saturday_to_friday: bool = True) -> date | None:
    """Sat holiday -> Fri, Sun holiday -> Mon. New Year's on Sat is NOT moved back."""
    if d.weekday() == 5:
        return d - ONE if saturday_to_friday else None
    if d.weekday() == 6:
        return d + ONE
    return d


@lru_cache(maxsize=None)
def holidays(year: int) -> dict[date, str]:
    h: dict[date, str] = {}

    def add(d: date | None, name: str) -> None:
        if d is not None:
            h[d] = name

    add(observed(date(year, 1, 1), saturday_to_friday=False), "New Year's Day")
    add(nth_weekday(year, 1, 0, 3), "MLK Day")
    add(nth_weekday(year, 2, 0, 3), "Presidents Day")
    add(easter(year) - 2 * ONE, "Good Friday")
    add(last_weekday(year, 5, 0), "Memorial Day")
    if year >= 2022:
        add(observed(date(year, 6, 19)), "Juneteenth")
    add(observed(date(year, 7, 4)), "Independence Day")
    add(nth_weekday(year, 9, 0, 1), "Labor Day")
    add(nth_weekday(year, 11, 3, 4), "Thanksgiving")
    add(observed(date(year, 12, 25)), "Christmas")
    return dict(sorted(h.items()))


def holiday_name(d: date) -> str | None:
    return holidays(d.year).get(d)


def is_trading_day(d: date) -> bool:
    return d.weekday() < 5 and d not in holidays(d.year)


def trading_days(start: date, end: date) -> list[date]:
    """All trading days from start to end, inclusive."""
    out, d = [], start
    while d <= end:
        if is_trading_day(d):
            out.append(d)
        d += ONE
    return out


def next_trading_day(d: date) -> date:
    d += ONE
    while not is_trading_day(d):
        d += ONE
    return d


def prev_trading_day(d: date) -> date:
    d -= ONE
    while not is_trading_day(d):
        d -= ONE
    return d


def add_trading_days(d: date, n: int) -> date:
    """Move n trading days forward (n<0 goes back). T+1 settlement = add_trading_days(trade, 1)."""
    step = next_trading_day if n >= 0 else prev_trading_day
    for _ in range(abs(n)):
        d = step(d)
    return d
