"""Point-in-time (as-of) join: attach the latest fact that was KNOWN on each date.

Right-side rows have two times:
  period_end   - the period the fact describes (e.g. quarter end)
  available_at - when the market could actually see it (filing / publish date)
A naive join on period_end leaks future data. We join on available_at <= as_of.
"""
from __future__ import annotations
from bisect import bisect_right
from dataclasses import dataclass
from datetime import date
from collections import defaultdict


@dataclass(frozen=True)
class Fact:
    ticker: str
    period_end: date
    available_at: date
    value: float
    version: int = 1  # restatements bump the version


def latest_known(facts: list[Fact]) -> dict[str, list[tuple[date, Fact]]]:
    """Per ticker, sorted (available_at, fact). Same available_at -> highest version wins."""
    best: dict[tuple[str, date], Fact] = {}
    for f in facts:
        if f.available_at < f.period_end:
            raise ValueError(f"{f.ticker}: available_at {f.available_at} before period_end {f.period_end}")
        k = (f.ticker, f.available_at)
        if k not in best or f.version > best[k].version:
            best[k] = f
    idx: dict[str, list[tuple[date, Fact]]] = defaultdict(list)
    for (t, d), f in best.items():
        idx[t].append((d, f))
    for t in idx:
        idx[t].sort(key=lambda x: x[0])
    return idx


def as_of_join(prices: list[dict], facts: list[Fact], max_age_days: int = 120) -> list[dict]:
    """For each price row {ticker, date, close} attach the newest fact with available_at <= date.

    status: OK | STALE (older than max_age_days) | MISSING (nothing known yet)
    """
    idx = latest_known(facts)
    out = []
    for p in prices:
        series = idx.get(p["ticker"], [])
        keys = [d for d, _ in series]
        i = bisect_right(keys, p["date"]) - 1  # last available_at <= date
        row = dict(p, fact_value=None, fact_period=None, age_days=None, status="MISSING")
        if i >= 0:
            d, f = series[i]
            age = (p["date"] - d).days
            row.update(fact_value=f.value, fact_period=f.period_end, age_days=age,
                       status="STALE" if age > max_age_days else "OK")
        out.append(row)
    return out


def naive_join(prices: list[dict], facts: list[Fact]) -> list[dict]:
    """The WRONG way: newest period_end <= date, ignoring when it was published."""
    by_t: dict[str, list[Fact]] = defaultdict(list)
    for f in facts:
        by_t[f.ticker].append(f)
    out = []
    for p in prices:
        cands = [f for f in by_t[p["ticker"]] if f.period_end <= p["date"]]
        f = max(cands, key=lambda f: (f.period_end, f.version), default=None)
        out.append(dict(p, fact_value=f.value if f else None))
    return out


def leakage_report(prices: list[dict], facts: list[Fact]) -> list[dict]:
    """Rows where the naive join used a value the market could not yet know."""
    good = as_of_join(prices, facts, max_age_days=10**6)
    bad = naive_join(prices, facts)
    return [
        {"ticker": g["ticker"], "date": g["date"], "naive": b["fact_value"], "pit": g["fact_value"]}
        for g, b in zip(good, bad) if g["fact_value"] != b["fact_value"]
    ]
