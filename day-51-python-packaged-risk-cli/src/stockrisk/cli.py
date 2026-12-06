"""stockrisk CLI. Exit 0 ok, 1 bad data, 2 drawdown limit breached."""
from __future__ import annotations

import argparse
import json
import sys

from .metrics import PriceError, load_prices, summarize


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog="stockrisk", description=__doc__)
    ap.add_argument("csv", help="CSV with date,close columns")
    ap.add_argument("--rf", type=float, default=0.0, help="annual risk-free rate, e.g. 0.04")
    ap.add_argument("--max-dd", type=float, default=None,
                    help="fail (exit 2) if drawdown is worse than this, e.g. 0.20")
    ap.add_argument("--json", action="store_true", help="print JSON")
    a = ap.parse_args(argv)

    try:
        s = summarize(load_prices(a.csv), a.rf)
    except (PriceError, OSError) as e:
        print(f"ERROR: {e}", file=sys.stderr)
        return 1

    if a.json:
        print(json.dumps(s, indent=2))
    else:
        for k, v in s.items():
            print(f"{k:>13}: {v}")

    if a.max_dd is not None and s["max_drawdown"] < -abs(a.max_dd):
        print(f"BREACH: drawdown {s['max_drawdown']:.1%} worse than -{abs(a.max_dd):.0%}",
              file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
