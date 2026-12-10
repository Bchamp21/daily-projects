"""Split + dividend adjusted prices (backward adjustment, CRSP/Yahoo style).

Rule: an action on ex_date changes every price BEFORE ex_date.
  split ratio r (4-for-1 -> r=4):    price /= r, volume *= r
  cash dividend D:                    price *= (1 - D / close_on_day_before_ex)
Factors multiply backward, so the newest row always has factor 1.0 and equals raw.
Adjusted is always rebuilt from RAW (never adjust an adjusted column twice).
"""
from dataclasses import dataclass
from datetime import date

COMMON_RATIOS = (2, 3, 4, 5, 10, 20, 1 / 2, 1 / 3, 1 / 5, 1 / 10)


@dataclass(frozen=True)
class Action:
    ticker: str
    ex_date: date
    kind: str      # "split" or "dividend"
    value: float   # split ratio or cash amount per share


def validate_actions(actions):
    errors = []
    seen = set()
    for a in actions:
        key = (a.ticker, a.ex_date, a.kind)
        if a.kind not in ("split", "dividend"):
            errors.append(f"{a.ticker} {a.ex_date}: unknown kind {a.kind!r}")
        elif a.value <= 0:
            errors.append(f"{a.ticker} {a.ex_date}: {a.kind} value must be > 0")
        if key in seen:
            errors.append(f"{a.ticker} {a.ex_date}: duplicate {a.kind}")
        seen.add(key)
    return errors


def adjust(prices, actions):
    """prices: list of dicts {ticker, date, close, volume}. Returns new rows with
    adj_close, adj_volume, factor (price factor). Raw columns are untouched."""
    out = []
    by_ticker = {}
    for p in prices:
        by_ticker.setdefault(p["ticker"], []).append(p)
    for t, rows in by_ticker.items():
        rows = sorted(rows, key=lambda r: r["date"])
        acts = sorted((a for a in actions if a.ticker == t), key=lambda a: a.ex_date)
        # per-action price factor, needs the raw close on the trading day before ex_date
        events = []  # (ex_date, price_factor, volume_factor)
        for a in acts:
            prev = [r for r in rows if r["date"] < a.ex_date]
            if a.kind == "split":
                events.append((a.ex_date, 1 / a.value, a.value))
            elif prev:
                pc = prev[-1]["close"]
                if a.value >= pc:
                    raise ValueError(f"{t} {a.ex_date}: dividend {a.value} >= prior close {pc}")
                events.append((a.ex_date, 1 - a.value / pc, 1.0))
        for r in rows:
            pf = vf = 1.0
            for ex, f, v in events:
                if r["date"] < ex:   # strictly before ex-date
                    pf *= f
                    vf *= v
            out.append({**r, "factor": round(pf, 10),
                        "adj_close": round(r["close"] * pf, 4),
                        "adj_volume": round(r["volume"] * vf)})
    return out


def suspect_jumps(prices, actions, tol=0.06):
    """Day-over-day raw moves that look like a split ratio but have no split on file."""
    known = {(a.ticker, a.ex_date) for a in actions if a.kind == "split"}
    flags = []
    by_ticker = {}
    for p in prices:
        by_ticker.setdefault(p["ticker"], []).append(p)
    for t, rows in by_ticker.items():
        rows = sorted(rows, key=lambda r: r["date"])
        for a, b in zip(rows, rows[1:]):
            move = a["close"] / b["close"]   # 4-for-1 split -> ~4.0
            for r in COMMON_RATIOS:
                if abs(move / r - 1) <= tol and (t, b["date"]) not in known:
                    flags.append({"ticker": t, "date": b["date"], "implied_ratio": round(move, 3)})
                    break
    return flags


def returns(rows, col):
    rows = sorted(rows, key=lambda r: r["date"])
    return [round(b[col] / a[col] - 1, 4) for a, b in zip(rows, rows[1:])]
