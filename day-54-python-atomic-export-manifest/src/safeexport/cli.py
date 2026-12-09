"""safeexport CLI.  exit 0 = OK, 1 = CORRUPT, 2 = INCOMPLETE."""
import argparse
import sys

from .export import export_partitions, load_rows
from .verify import CORRUPT, INCOMPLETE, verify

EXIT = {"OK": 0, CORRUPT: 1, INCOMPLETE: 2}


def main(argv=None):
    ap = argparse.ArgumentParser(prog="safeexport")
    sub = ap.add_subparsers(dest="cmd", required=True)
    e = sub.add_parser("export", help="CSV -> partitions + manifest + _SUCCESS")
    e.add_argument("csv")
    e.add_argument("out")
    v = sub.add_parser("verify", help="check an export folder")
    v.add_argument("out")
    a = ap.parse_args(argv)

    if a.cmd == "export":
        m = export_partitions(load_rows(a.csv), a.out)
        print(f"exported {m['total_rows']} rows into {len(m['files'])} files -> {a.out}")
        return 0
    r = verify(a.out)
    print(r["status"])
    for p in r["problems"]:
        print("  -", p)
    return EXIT[r["status"]]


if __name__ == "__main__":
    sys.exit(main())
