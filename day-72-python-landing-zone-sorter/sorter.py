"""Day 72 - Landing-zone file sorter.

Files arrive in inbox/. Each run sorts them:
  good name + new content -> accepted/<date>/
  same content seen before -> duplicate/
  bad name or bad header   -> rejected/
A manifest (JSON lines) remembers every file's SHA-256, so reruns are safe.
Exit codes: 0 = all accepted, 1 = something rejected, 2 = bad setup.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import re
import shutil
import sys
from datetime import datetime
from pathlib import Path

NAME_RE = re.compile(r"^prices_([A-Z]{1,5})_(\d{8})\.csv$")
EXPECTED_HEADER = "ticker,trade_date,open,high,low,close,volume"


def sha256(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(65536), b""):  # read in chunks: big files stay cheap
            h.update(chunk)
    return h.hexdigest()


def check_name(name: str) -> tuple[str, str] | str:
    """Return (ticker, YYYY-MM-DD) or an error string."""
    m = NAME_RE.match(name)
    if not m:
        return "bad name (want prices_TICKER_YYYYMMDD.csv)"
    try:
        day = datetime.strptime(m.group(2), "%Y%m%d").date()
    except ValueError:
        return "bad date in name"
    return m.group(1), day.isoformat()


def check_header(path: Path) -> str | None:
    with path.open(encoding="utf-8", errors="replace") as f:
        first = f.readline().strip().lower()
    if first != EXPECTED_HEADER:
        return f"bad header: {first[:60]!r}"
    return None


def load_seen(manifest: Path) -> set[str]:
    if not manifest.exists():
        return set()
    seen = set()
    for line in manifest.read_text(encoding="utf-8").splitlines():
        if line.strip():
            rec = json.loads(line)
            if rec["status"] == "accepted":
                seen.add(rec["sha256"])
    return seen


def safe_move(src: Path, dest_dir: Path) -> Path:
    """Move without overwriting: add a number if the name is taken."""
    dest_dir.mkdir(parents=True, exist_ok=True)
    dest = dest_dir / src.name
    n = 1
    while dest.exists():
        dest = dest_dir / f"{src.stem}.{n}{src.suffix}"
        n += 1
    shutil.move(str(src), str(dest))
    return dest


def sort_inbox(root: Path) -> list[dict]:
    inbox, manifest = root / "inbox", root / "manifest.jsonl"
    if not inbox.is_dir():
        raise FileNotFoundError(f"missing folder: {inbox}")
    seen = load_seen(manifest)
    results = []
    for path in sorted(p for p in inbox.iterdir() if p.is_file()):
        digest = sha256(path)
        parsed = check_name(path.name)
        if isinstance(parsed, str):
            status, reason, dest_dir = "rejected", parsed, root / "rejected"
        elif (err := check_header(path)):
            status, reason, dest_dir = "rejected", err, root / "rejected"
        elif digest in seen:
            status, reason, dest_dir = "duplicate", "same content already accepted", root / "duplicate"
        else:
            status, reason, dest_dir = "accepted", "", root / "accepted" / parsed[1]
            seen.add(digest)  # a 2nd copy in the SAME run is a duplicate too
        dest = safe_move(path, dest_dir)
        rec = {"file": path.name, "sha256": digest, "status": status,
               "reason": reason, "moved_to": str(dest.relative_to(root))}
        with manifest.open("a", encoding="utf-8") as f:  # write after each move: crash-safe
            f.write(json.dumps(rec) + "\n")
        results.append(rec)
    return results


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="Sort landing-zone files")
    ap.add_argument("root", type=Path, help="folder that holds inbox/")
    args = ap.parse_args(argv)
    try:
        results = sort_inbox(args.root)
    except FileNotFoundError as e:
        print(f"ERROR: {e}", file=sys.stderr)
        return 2
    for r in results:
        print(f"{r['status']:<9} {r['file']:<28} {r['reason']}")
    counts = {s: sum(r["status"] == s for r in results) for s in ("accepted", "duplicate", "rejected")}
    print("summary:", counts)
    return 1 if counts["rejected"] else 0


if __name__ == "__main__":
    sys.exit(main())
