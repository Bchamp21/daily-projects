# Day 54 (Python): atomic export + checksum manifest

Export price rows as date partitions **safely**:
- each file is written atomically (temp file → fsync → `os.replace`), so a crash never leaves half a file
- a `_manifest.json` records every file's SHA-256, row count and bytes
- `_SUCCESS` is written **last**, so readers only trust finished exports
- `verify` catches corrupt, missing, extra and unfinished outputs

```mermaid
flowchart LR
  A[prices.csv] --> B[group by date]
  B --> C[write part file<br/>tmp + fsync + os.replace]
  C --> D[_manifest.json<br/>sha256 + rows]
  D --> E[_SUCCESS last]
  E --> V{verify}
  V -->|all match| OK[OK exit 0]
  V -->|sha/rows/missing/extra| BAD[CORRUPT exit 1]
  V -->|no _SUCCESS / bad manifest| INC[INCOMPLETE exit 2]
```

## Run

```bash
cd day-54-python-atomic-export-manifest
pip install -r requirements.txt
PYTHONPATH=src python3 -m safeexport.cli export data/prices.csv out
PYTHONPATH=src python3 -m safeexport.cli verify out
pytest -q
```

Output layout:

```
out/
  date=2026-12-01/part-000.csv
  date=2026-12-02/part-000.csv
  date=2026-12-03/part-000.csv
  _manifest.json
  _SUCCESS
```

## Why it matters
This is the same idea as Spark's `_SUCCESS` file and Delta's transaction log: a downstream job
(or an SFTP/S3 hand-off to another team) should never read a half-written or tampered file.
