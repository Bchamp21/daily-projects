# Day 51 (Python): packaged risk CLI `stockrisk`

A real pip-installable package (`pyproject.toml`, src layout, console-script entry point) that reads a price CSV and reports total return, annualized volatility, Sharpe, and max drawdown (peak, trough, recovery). Exit codes make it usable as a pipeline gate. Stdlib only. `data/prices.csv` is made-up sample data.

```mermaid
flowchart LR
  A[prices.csv] --> B[load_prices: validate all rows]
  B -->|errors| X[exit 1]
  B --> C[daily returns]
  C --> D[ann vol + Sharpe]
  B --> E[max drawdown: running peak]
  D --> F[summary / JSON]
  E --> F
  F --> G{dd worse than --max-dd?}
  G -->|yes| H[exit 2]
  G -->|no| I[exit 0]
```

## Run

```bash
cd day-51-python-packaged-risk-cli
python3 -m venv .venv && source .venv/bin/activate
pip install -e ".[test]"        # installs the 'stockrisk' command
stockrisk data/prices.csv --rf 0.04
stockrisk data/prices.csv --json --max-dd 0.05; echo "exit=$?"   # exit=2
pytest -q
```

Without installing: `PYTHONPATH=src python3 -m stockrisk.cli data/prices.csv`.

## Key idea

`[project.scripts] stockrisk = "stockrisk.cli:main"` tells pip to create a `stockrisk` command that calls `main()`. `main` returns an int, so tests call it directly and check exit codes.

Max drawdown is one pass: keep the running peak, and the worst `price/peak - 1` wins.
