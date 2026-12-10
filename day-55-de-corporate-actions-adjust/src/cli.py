"""python3 -m src.cli data/prices.csv data/actions.csv  -> adjusted CSV on stdout + checks on stderr.
Exit: 0 OK, 1 suspect unrecorded split, 2 bad actions file."""
import csv, sys
from datetime import date
from .adjust import Action, adjust, suspect_jumps, validate_actions


def load_prices(path):
    with open(path) as f:
        return [{"ticker": r["ticker"], "date": date.fromisoformat(r["date"]),
                 "close": float(r["close"]), "volume": int(r["volume"])} for r in csv.DictReader(f)]


def load_actions(path):
    with open(path) as f:
        return [Action(r["ticker"], date.fromisoformat(r["ex_date"]), r["kind"], float(r["value"]))
                for r in csv.DictReader(f)]


def main(argv=None, out=sys.stdout, err=sys.stderr):
    argv = sys.argv[1:] if argv is None else argv
    prices, actions = load_prices(argv[0]), load_actions(argv[1])
    errors = validate_actions(actions)
    if errors:
        for e in errors:
            print("ERROR", e, file=err)
        return 2
    rows = adjust(prices, actions)
    w = csv.writer(out)
    w.writerow(["ticker", "date", "close", "adj_close", "volume", "adj_volume", "factor"])
    for r in rows:
        w.writerow([r["ticker"], r["date"], r["close"], r["adj_close"], r["volume"], r["adj_volume"], r["factor"]])
    flags = suspect_jumps(prices, actions)
    for f in flags:
        print(f"SUSPECT_SPLIT {f['ticker']} {f['date']} implied ratio {f['implied_ratio']} - no split on file", file=err)
    return 1 if flags else 0


if __name__ == "__main__":
    sys.exit(main())
