"""tradecal CLI: is-open, holidays, add, gaps (exit 1 when gaps found)."""
from __future__ import annotations

import argparse
import sys
from datetime import date

from .calendar import add_trading_days, holiday_name, holidays, is_trading_day
from .gaps import check, load_rows, runs


def _d(s: str) -> date:
    return date.fromisoformat(s)


def _fmt(r: tuple[date, date]) -> str:
    return str(r[0]) if r[0] == r[1] else f"{r[0]}..{r[1]}"


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(prog="tradecal")
    sub = p.add_subparsers(dest="cmd", required=True)
    o = sub.add_parser("is-open"); o.add_argument("day", type=_d)
    h = sub.add_parser("holidays"); h.add_argument("year", type=int)
    a = sub.add_parser("add"); a.add_argument("day", type=_d); a.add_argument("n", type=int)
    g = sub.add_parser("gaps"); g.add_argument("csv")
    g.add_argument("--start", type=_d); g.add_argument("--end", type=_d)
    args = p.parse_args(argv)

    if args.cmd == "is-open":
        why = holiday_name(args.day) or ("weekend" if args.day.weekday() >= 5 else "")
        print(f"{args.day}: {'OPEN' if is_trading_day(args.day) else 'CLOSED (' + why + ')'}")
        return 0
    if args.cmd == "holidays":
        for d, name in holidays(args.year).items():
            print(f"{d} {d:%a}  {name}")
        return 0
    if args.cmd == "add":
        print(add_trading_days(args.day, args.n))
        return 0

    try:
        reports = check(load_rows(args.csv), args.start, args.end)
    except (OSError, ValueError) as e:
        print(f"error: {e}", file=sys.stderr)
        return 2
    bad = 0
    for r in reports:
        status = "OK" if r.ok else "ISSUES"
        print(f"{r.ticker}: {r.rows} rows {r.first}..{r.last} -> {status}")
        if r.missing:
            print("  missing:   " + ", ".join(_fmt(x) for x in runs(r.missing)))
        for d, why in r.closed_day_rows:
            print(f"  closed-day row: {d} ({why})")
        if r.duplicates:
            print("  duplicates: " + ", ".join(map(str, r.duplicates)))
        bad += not r.ok
    return 1 if bad else 0


if __name__ == "__main__":
    raise SystemExit(main())
