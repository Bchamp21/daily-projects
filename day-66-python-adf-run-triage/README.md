# Day 66 - Python: ADF failed-run triage

One failed Azure Data Factory (ADF) run can show many red activities. This tool tells you **which one to open first**.

```mermaid
flowchart TD
  A[Activity runs JSON] --> B[Keep the last try<br/>of each activity]
  B --> C{Any failures?}
  C -- No --> OK[OK or still running]
  C -- Yes --> D[Set wrappers aside<br/>ForEach, If, Until]
  D --> E[Pick the earliest failure]
  E --> F[Match the error text<br/>to a first check]
```

## How it works
1. ADF can log one row per retry. We keep the last try.
2. Loop items stay separate, using `iterationHash`.
3. A `ForEach` often fails only because something inside it failed. We look inside first.
4. The earliest failure left is the best place to start. It is a strong clue, not proof.
5. Simple text rules suggest what to check first.

## Run (Python 3.11+)
```bash
pip install -r requirements.txt
PYTHONPATH=src python -m adftriage data/failed_run.json
python -m pytest -q
```

Exit codes: `0` no failure (OK or still running), `1` failed, `2` bad input.

The sample data is made up. The error rules are a starter set, so add the messages you see.

## Use a real run
```bash
az datafactory activity-run query-by-pipeline-run \
  --resource-group <group> --factory-name <factory> --run-id <run-id> \
  --last-updated-after <start-time> --last-updated-before <end-time> > run.json
PYTHONPATH=src python -m adftriage run.json
```
This command needs the Azure CLI `datafactory` extension. Run files can hold private data, so don't commit them.

## Try this
Before you run the tool, open `data/failed_run.json` and find the root failure yourself. Then add a `DISK_FULL` rule and a test for it.
