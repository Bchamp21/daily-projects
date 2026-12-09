"""Verify an export folder against its manifest."""
import csv
import io
import json
from pathlib import Path

from .export import MANIFEST, SUCCESS, sha256_of

OK, INCOMPLETE, CORRUPT = "OK", "INCOMPLETE", "CORRUPT"


def verify(out_dir):
    out = Path(out_dir)
    problems = []
    if not (out / SUCCESS).exists():
        return {"status": INCOMPLETE, "problems": ["no _SUCCESS marker (export not finished)"]}
    try:
        manifest = json.loads((out / MANIFEST).read_text())
    except (FileNotFoundError, json.JSONDecodeError) as e:
        return {"status": INCOMPLETE, "problems": [f"manifest unreadable: {type(e).__name__}"]}

    expected = manifest["files"]
    for rel, meta in sorted(expected.items()):
        p = out / rel
        if not p.exists():
            problems.append(f"MISSING {rel}")
            continue
        data = p.read_bytes()
        if sha256_of(data) != meta["sha256"]:
            problems.append(f"CHECKSUM {rel}")
            continue
        rows = len(list(csv.DictReader(io.StringIO(data.decode()))))
        if rows != meta["rows"]:
            problems.append(f"ROWCOUNT {rel}: {rows} != {meta['rows']}")

    actual = {p.relative_to(out).as_posix() for p in out.rglob("*")
              if p.is_file() and p.name not in (MANIFEST, SUCCESS)}
    for rel in sorted(actual - set(expected)):
        problems.append(f"EXTRA {rel}")
    if sum(m["rows"] for m in expected.values()) != manifest["total_rows"]:
        problems.append("TOTAL rows in manifest do not add up")

    return {"status": CORRUPT if problems else OK, "problems": problems,
            "files": len(expected), "rows": manifest["total_rows"]}
