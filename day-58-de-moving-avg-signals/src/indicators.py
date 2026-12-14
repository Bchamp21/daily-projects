"""Gold technical indicators per ticker (pure Python reference of the PySpark job).

Per ticker, ordered by trade_date:
  ret_1d   = close / prev_close - 1
  sma_s    = mean of last S closes   (None until S rows = warm-up)
  sma_l    = mean of last L closes
  rsi_14   = Wilder RSI (None until 14 changes)
  signal   = GOLDEN_CROSS when sma_s crosses above sma_l, DEATH_CROSS when below, else None
"""
from __future__ import annotations
import csv
import sys
from collections import defaultdict, deque
from dataclasses import dataclass


@dataclass
class Row:
    ticker: str
    trade_date: str
    close: float
    ret_1d: float | None = None
    sma_s: float | None = None
    sma_l: float | None = None
    rsi_14: float | None = None
    signal: str | None = None


def _rsi(changes: list[float], period: int = 14) -> list[float | None]:
    """Wilder smoothing. Output aligned to changes; None during warm-up."""
    out: list[float | None] = [None] * len(changes)
    if len(changes) < period:
        return out
    gains = [max(c, 0.0) for c in changes]
    losses = [max(-c, 0.0) for c in changes]
    avg_g = sum(gains[:period]) / period
    avg_l = sum(losses[:period]) / period
    for i in range(period - 1, len(changes)):
        if i >= period:
            avg_g = (avg_g * (period - 1) + gains[i]) / period
            avg_l = (avg_l * (period - 1) + losses[i]) / period
        if avg_l == 0:
            out[i] = 100.0 if avg_g > 0 else 50.0
        else:
            rs = avg_g / avg_l
            out[i] = round(100 - 100 / (1 + rs), 4)
    return out


def compute(rows: list[Row], short: int = 20, long: int = 50) -> list[Row]:
    if short >= long:
        raise ValueError("short window must be < long window")
    by_ticker: dict[str, dict[str, Row]] = defaultdict(dict)
    for r in rows:
        by_ticker[r.ticker][r.trade_date] = r  # duplicate date -> last wins
    out: list[Row] = []
    for ticker in sorted(by_ticker):
        series = [by_ticker[ticker][d] for d in sorted(by_ticker[ticker])]
        win_s: deque[float] = deque(maxlen=short)
        win_l: deque[float] = deque(maxlen=long)
        changes: list[float] = []
        prev: Row | None = None
        for r in series:
            win_s.append(r.close)
            win_l.append(r.close)
            if len(win_s) == short:
                r.sma_s = round(sum(win_s) / short, 4)
            if len(win_l) == long:
                r.sma_l = round(sum(win_l) / long, 4)
            if prev is not None:
                r.ret_1d = round(r.close / prev.close - 1, 6) if prev.close else None
                changes.append(r.close - prev.close)
                # signal only when both today and yesterday have full windows
                if None not in (r.sma_s, r.sma_l, prev.sma_s, prev.sma_l):
                    was = prev.sma_s - prev.sma_l
                    now = r.sma_s - r.sma_l
                    if was <= 0 < now:
                        r.signal = "GOLDEN_CROSS"
                    elif was >= 0 > now:
                        r.signal = "DEATH_CROSS"
            prev = r
        for r, v in zip(series[1:], _rsi(changes)):
            r.rsi_14 = v
        out.extend(series)
    return out


def read_csv(path: str) -> list[Row]:
    with open(path, newline="") as f:
        return [Row(r["ticker"], r["trade_date"], float(r["close"])) for r in csv.DictReader(f)]


def main(argv: list[str] | None = None) -> int:
    argv = argv if argv is not None else sys.argv[1:]
    if not argv:
        print("usage: python src/indicators.py prices.csv [short] [long]")
        return 2
    short = int(argv[1]) if len(argv) > 1 else 20
    long = int(argv[2]) if len(argv) > 2 else 50
    rows = compute(read_csv(argv[0]), short, long)
    for r in rows:
        if r.signal:
            print(f"{r.trade_date} {r.ticker:<5} {r.signal}  sma{short}={r.sma_s} sma{long}={r.sma_l} rsi={r.rsi_14}")
    print(f"rows={len(rows)} signals={sum(1 for r in rows if r.signal)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
