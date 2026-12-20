from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from .core import InputValidationError, diff_csv, format_report


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="python -m csvdiff",
        description="Compare two CSV snapshots by primary key (exit 0=same, 1=diff, 2=invalid).",
    )
    parser.add_argument("old_csv", type=Path, help="Path to baseline CSV snapshot")
    parser.add_argument("new_csv", type=Path, help="Path to new CSV snapshot")
    parser.add_argument(
        "--key",
        required=True,
        help="Comma-separated primary key column(s), e.g. ticker,trade_date",
    )
    parser.add_argument(
        "--ignore",
        default="",
        help="Comma-separated column(s) to ignore, e.g. updated_at",
    )
    parser.add_argument(
        "--tol",
        type=float,
        default=None,
        help="Numeric tolerance for float comparisons, e.g. 0.01",
    )
    parser.add_argument(
        "--json",
        action="store_true",
        dest="as_json",
        help="Print structured JSON instead of plain text",
    )
    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    key_cols = [c.strip() for c in args.key.split(",") if c.strip()]
    ignore_cols = [c.strip() for c in args.ignore.split(",") if c.strip()]

    try:
        report = diff_csv(
            args.old_csv,
            args.new_csv,
            key_cols=key_cols,
            ignore_cols=ignore_cols,
            tol=args.tol,
        )
    except InputValidationError as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 2

    if args.as_json:
        print(json.dumps(report.to_dict(), indent=2))
    else:
        print(format_report(report))

    return 1 if report.has_changes else 0


if __name__ == "__main__":
    raise SystemExit(main())
