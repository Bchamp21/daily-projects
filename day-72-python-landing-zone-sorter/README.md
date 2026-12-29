# Day 72 - Python: landing-zone file sorter

Source systems drop CSV files in a folder. Some are good, some are resent copies, some are broken. This tool sorts them safely, like the first step of an ADF or Lakeflow pipeline.

```mermaid
flowchart TD
  A[File in inbox/] --> B[SHA-256 fingerprint]
  B --> C{Name OK?<br/>prices_TICKER_YYYYMMDD.csv}
  C -- No --> R[rejected/]
  C -- Yes --> D{Header OK?}
  D -- No --> R
  D -- Yes --> E{Fingerprint<br/>seen before?}
  E -- Yes --> U[duplicate/]
  E -- No --> G[accepted/YYYY-MM-DD/]
  R & U & G --> M[Add 1 line to manifest.jsonl]
```

## How it works
1. A **SHA-256 hash** is a fingerprint of the file's bytes. Same bytes = same fingerprint, even with a different name.
2. The **name** is checked with a regex, and the date must be a real date.
3. The **header** must match the expected columns.
4. **manifest.jsonl** remembers every accepted fingerprint, so a resent file goes to `duplicate/`.
5. Moves never overwrite: a second file with the same name becomes `.1.csv`.
6. Exit code: 0 = all good, 1 = some rejected, 2 = no inbox folder.

## Run (Python 3.11+)
```bash
pip install -r requirements.txt
python make_demo.py demo_zone
python sorter.py demo_zone      # exit 1: 2 accepted, 1 duplicate, 3 rejected
python sorter.py demo_zone      # inbox empty now, nothing to do
python -m pytest -q
```

## Try this
Add a size check: a file with only a header (no data rows) goes to `rejected/` with reason `empty file`. Write the test first.
