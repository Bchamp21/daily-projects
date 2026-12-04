"""CLI: python3 -m src.cli sample_snapshot.json  -> prints report, exit 0 ok / 1 warn / 2 breach."""
import sys

from src.monitor import evaluate, exit_code, format_report, load_snapshot


def main(argv: list[str] | None = None) -> int:
    argv = sys.argv[1:] if argv is None else argv
    if len(argv) != 1:
        print("usage: python3 -m src.cli <snapshot.json>", file=sys.stderr)
        return 64
    slas, stats, now = load_snapshot(argv[0])
    results = evaluate(slas, stats, now)
    print(format_report(results))
    return exit_code(results)


if __name__ == "__main__":
    sys.exit(main())
