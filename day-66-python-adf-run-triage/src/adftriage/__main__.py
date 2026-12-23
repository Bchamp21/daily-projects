import argparse
import json
import sys

from .core import load_runs, triage


def main(argv=None):
    parser = argparse.ArgumentParser(description="Find the first real failure in an ADF run")
    parser.add_argument("file", help="activity runs saved as JSON")
    args = parser.parse_args(argv)
    try:
        with open(args.file, encoding="utf-8-sig") as handle:
            result = triage(load_runs(json.load(handle)))
    except (OSError, ValueError) as exc:  # BadInput and bad JSON are ValueErrors
        print(f"BAD INPUT: {exc}", file=sys.stderr)
        return 2

    print(f"Status:       {result.status}")
    if result.status == "FAILED":
        print(f"Start here:   {result.root}")
        print(f"Category:     {result.category}")
        print(f"Error:        {result.message or '(none given)'}")
        print(f"Check first:  {result.next_step}")
    for label, names in (
        ("Also failed", result.echoes),
        ("Skipped", result.skipped),
        ("Retry fixed", result.recovered),
    ):
        if names:
            print(f"{label + ':':<14}{', '.join(names)}")
    return 1 if result.status == "FAILED" else 0


if __name__ == "__main__":
    sys.exit(main())
