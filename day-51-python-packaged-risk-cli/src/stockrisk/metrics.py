"""Risk metrics on a daily close-price series. Pure stdlib."""
from __future__ import annotations

import csv
import math
import statistics
from dataclasses import dataclass
from datetime import date
from typing import Iterable

TRADING_DAYS = 252


class PriceError(ValueError):
    """Bad input data (all problems reported at once)."""


@dataclass(frozen=True)
class Drawdown:
    depth: float              # e.g. -0.25 = 25% below peak
    peak: date | None
    trough: date | None
    recovered: date | None    # first date back at/above the peak, or None


def load_prices(path: str, date_col: str = "date", close_col: str = "close"):
    """Read CSV -> sorted list of (date, close). Collects every error first."""
    rows, errors, seen = [], [], set()
    with open(path, newline="") as f:
        for i, r in enumerate(csv.DictReader(f), start=2):  # line 1 = header
            try:
                d = date.fromisoformat(r[date_col].strip())
                c = float(r[close_col])
            except (KeyError, ValueError, AttributeError):
                errors.append(f"line {i}: unparseable row {dict(r)}")
                continue
            if not math.isfinite(c) or c <= 0:
                errors.append(f"line {i}: close must be > 0, got {c}")
            elif d in seen:
                errors.append(f"line {i}: duplicate date {d}")
            else:
                seen.add(d)
                rows.append((d, c))
    if len(rows) < 3 and not errors:
        errors.append("need at least 3 prices")
    if errors:
        raise PriceError("; ".join(errors))
    return sorted(rows)


def daily_returns(closes: Iterable[float], log: bool = False) -> list[float]:
    c = list(closes)
    if log:
        return [math.log(b / a) for a, b in zip(c, c[1:])]
    return [b / a - 1 for a, b in zip(c, c[1:])]


def annualized_vol(returns: list[float]) -> float:
    """Sample stdev of daily returns scaled by sqrt(252)."""
    return statistics.stdev(returns) * math.sqrt(TRADING_DAYS)


def sharpe(returns: list[float], rf_annual: float = 0.0) -> float:
    """Annualized Sharpe: mean daily excess return / stdev * sqrt(252)."""
    sd = statistics.stdev(returns)
    if sd == 0:
        return 0.0
    excess = statistics.mean(returns) - rf_annual / TRADING_DAYS
    return excess / sd * math.sqrt(TRADING_DAYS)


def max_drawdown(prices: list[tuple[date, float]]) -> Drawdown:
    """One pass: track running peak; worst (price/peak - 1) wins."""
    peak_d, peak_p = prices[0]
    worst = Drawdown(0.0, None, None, None)
    for d, p in prices:
        if p >= peak_p:
            peak_d, peak_p = d, p
            continue
        depth = p / peak_p - 1
        if depth < worst.depth:
            worst = Drawdown(depth, peak_d, d, None)
    if worst.peak is not None:
        peak_level = dict(prices)[worst.peak]
        for d, p in prices:
            if d > worst.trough and p >= peak_level:
                worst = Drawdown(worst.depth, worst.peak, worst.trough, d)
                break
    return worst


def summarize(prices: list[tuple[date, float]], rf_annual: float = 0.0) -> dict:
    closes = [p for _, p in prices]
    r = daily_returns(closes)
    dd = max_drawdown(prices)
    return {
        "start": prices[0][0].isoformat(),
        "end": prices[-1][0].isoformat(),
        "days": len(prices),
        "total_return": round(closes[-1] / closes[0] - 1, 4),
        "ann_vol": round(annualized_vol(r), 4),
        "sharpe": round(sharpe(r, rf_annual), 2),
        "max_drawdown": round(dd.depth, 4),
        "dd_peak": dd.peak.isoformat() if dd.peak else None,
        "dd_trough": dd.trough.isoformat() if dd.trough else None,
        "dd_recovered": dd.recovered.isoformat() if dd.recovered else None,
    }
