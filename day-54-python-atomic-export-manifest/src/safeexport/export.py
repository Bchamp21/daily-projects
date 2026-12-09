"""Export price rows as date partitions + a checksum manifest + a _SUCCESS marker."""
import csv
import hashlib
import io
import json
from collections import defaultdict
from pathlib import Path

from .atomic import atomic_write

MANIFEST = "_manifest.json"
SUCCESS = "_SUCCESS"


def sha256_of(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def load_rows(csv_path):
    with open(csv_path, newline="") as f:
        return list(csv.DictReader(f))


def _to_csv(rows, cols) -> bytes:
    buf = io.StringIO()
    w = csv.DictWriter(buf, fieldnames=cols, lineterminator="\n")
    w.writeheader()
    w.writerows(rows)
    return buf.getvalue().encode()


def export_partitions(rows, out_dir, partition_by="date"):
    """Write one CSV per partition, then the manifest, then _SUCCESS (always last)."""
    out = Path(out_dir)
    (out / SUCCESS).unlink(missing_ok=True)  # mark 'in progress' before touching data
    cols = [c for c in rows[0].keys() if c != partition_by] if rows else []
    groups = defaultdict(list)
    for r in rows:
        groups[r[partition_by]].append({c: r[c] for c in cols})

    entries = {}
    for key in sorted(groups):
        part = sorted(groups[key], key=lambda r: tuple(r.values()))  # deterministic bytes
        data = _to_csv(part, cols)
        rel = f"{partition_by}={key}/part-000.csv"
        atomic_write(out / rel, data)
        entries[rel] = {"sha256": sha256_of(data), "rows": len(part), "bytes": len(data)}

    manifest = {"partition_by": partition_by, "total_rows": len(rows), "files": entries}
    atomic_write(out / MANIFEST, json.dumps(manifest, indent=2, sort_keys=True).encode())
    atomic_write(out / SUCCESS, b"")
    return manifest
