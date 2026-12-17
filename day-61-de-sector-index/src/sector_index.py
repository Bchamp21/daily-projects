"""Day 61: cap-weighted sector index (Gold) from Silver prices + a constituents list.

Rules
- Level starts at 100 on each sector's first date.
- Daily return = sum(cap today) / sum(cap yesterday) - 1, using ONLY tickers present on
  both days (the "common set"). A new member joining never makes the index jump.
- Missing price: carry the last close (counted as stale) for up to max_stale_days, then drop.
- top_weight = biggest member's share of sector cap (concentration check).
"""
from __future__ import annotations

import csv
import sys
from collections import defaultdict
from dataclasses import dataclass

BASE = 100.0


@dataclass(frozen=True)
class Point:
    sector: str
    trade_date: str
    level: float
    daily_return: float | None
    members: int
    stale: int
    top_weight: float


def load_prices(path):
    out = {}
    with open(path, newline="") as f:
        for r in csv.DictReader(f):
            out[(r["ticker"], r["trade_date"])] = float(r["close"])  # last row wins = dedupe
    return out


def load_constituents(path):
    with open(path, newline="") as f:
        return {r["ticker"]: (r["sector"], float(r["shares"])) for r in csv.DictReader(f)}


def build(prices, constituents, max_stale_days=2):
    dates = sorted({d for (_, d) in prices})
    by_sector = defaultdict(list)
    for t, (sector, shares) in constituents.items():
        by_sector[sector].append((t, shares))

    points = []
    for sector in sorted(by_sector):
        last = {}  # ticker -> (close, days_since_real_price)
        level, prev_caps = None, {}
        for d in dates:
            caps, stale = {}, 0
            for t, shares in sorted(by_sector[sector]):
                if (t, d) in prices:
                    last[t] = (prices[(t, d)], 0)
                elif t in last:
                    last[t] = (last[t][0], last[t][1] + 1)
                else:
                    continue  # not listed yet
                close, age = last[t]
                if age > max_stale_days:
                    continue  # too stale -> dropped
                stale += age > 0
                caps[t] = close * shares
            if not caps:
                continue
            if level is None:
                level, ret = BASE, None
            else:
                common = [t for t in caps if t in prev_caps]
                ret = (sum(caps[t] for t in common) / sum(prev_caps[t] for t in common) - 1) if common else 0.0
                level *= 1 + ret
            total = sum(caps.values())
            points.append(Point(sector, d, round(level, 4), None if ret is None else round(ret, 6),
                                len(caps), stale, round(max(caps.values()) / total, 4)))
            prev_caps = caps
    return points


def main(argv=None):
    argv = sys.argv[1:] if argv is None else argv
    if len(argv) < 2:
        print("usage: sector_index.py prices.csv constituents.csv [max_weight=0.6]")
        return 1
    max_w = float(argv[2]) if len(argv) > 2 else 0.6
    pts = build(load_prices(argv[0]), load_constituents(argv[1]))
    latest = {}
    for p in pts:
        latest[p.sector] = p
    code = 0
    for s, p in latest.items():
        flag = "CONCENTRATED" if p.top_weight > max_w else "OK"
        code = 2 if flag != "OK" else code
        print(f"{s:<7} {p.trade_date} level={p.level:>8.2f} members={p.members} stale={p.stale} "
              f"top_weight={p.top_weight:.2f} {flag}")
    return code


if __name__ == "__main__":
    sys.exit(main())
