# Day 75 - Python: SQL linter for your pipeline repo

A small CLI that reads `.sql` files and flags risky SQL before it reaches Databricks or Snowflake. Think of it as a pre-commit or CI check.

```mermaid
flowchart LR
  A[.sql files] --> B[Mask comments + strings<br/>same length, same lines]
  B --> C[Split on ; ]
  C --> D{Rules}
  D --> E[L001 SELECT * warn]
  D --> F[L002/L003 DELETE/UPDATE no WHERE error]
  D --> G[L004 DROP no IF EXISTS warn]
  D --> H[L005 hard-coded secret error]
  E & F & G & H --> I[file:line rule level message]
  I --> J{Any error?}
  J -- yes --> K[exit 1 - CI fails]
  J -- no --> L[exit 0]
```

## How it works
1. **Mask**: comments and text inside quotes become spaces. Length and newlines stay the same, so line numbers stay right.
2. **Split** on `;` - safe now, because a `;` inside a string was masked.
3. **Rules** run on the masked text, so `-- select *` in a comment never fires.
4. The secret rule reads the raw text (secrets live inside quotes) but skips comments.
5. Add `-- lint: ignore=L001` on a line to allow it on purpose.
6. Exit codes: 0 = clean or warnings only, 1 = at least one error, 2 = bad path.

## Run (Python 3.10+)
```bash
pip install -r requirements.txt
python sqllint.py demo_sql          # exit 1: 1 error, 2 warnings
python sqllint.py ../day-73-de-monthly-candles   # lint a real day's SQL
python -m pytest -q
```

## Use it in CI (example)
```yaml
- run: python day-75-python-sql-linter/sqllint.py sql/
```

## Try this
Add rule **L006**: `INSERT INTO t VALUES (...)` without a column list is a warning (`INSERT INTO t (a, b) VALUES` is fine). Write the test first.
