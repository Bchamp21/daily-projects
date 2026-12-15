# Day 59 (AI): Numeric faithfulness checker for LLM summaries

LLMs love to "improve" numbers: Azure grew 29%, the summary says 31%. This tool pulls every number out of a summary and checks it against the source filing. Rounding is fine ($85,777 million -> $85.8 billion). Simple math is fine (4.9% growth, 0.9 points). Anything else is **UNSUPPORTED**, the sentence gets dropped, and the CLI exits 2.

```mermaid
flowchart LR
  S[summary<br/>Ollama or extractive] --> X[extract numbers<br/>kind: amt / pct / pp<br/>tol = half last digit]
  F[source filing] --> Y[extract numbers]
  X --> M{same kind<br/>within rounding?}
  Y --> M
  M -- yes --> OK[SUPPORTED]
  M -- no --> D{growth %, $ diff,<br/>or point gap<br/>from 2 source numbers?}
  D -- yes --> DV[DERIVED]
  D -- no --> U[UNSUPPORTED]
  U --> R[repair: drop sentence<br/>exit 2]
```

## How it works
- `src/numbers.py`: one regex finds `$85,777 million`, `46.3%`, `50 bps`, `0.9 points`; skips years and "Q3". Tolerance = half the last digit shown.
- `src/checker.py`: direct match (same kind) -> derived match (growth, difference, percentage-point gap) -> else unsupported. `repair()` drops bad sentences.
- `src/summarize.py`: Ollama if `OLLAMA_HOST` is set, else picks the first 2 sentences with numbers.
- `src/eval.py`: 8 summaries with 4 planted wrong numbers; compares against a naive "exact text appears in source" check.

## Run
```bash
pip install -r requirements.txt
python3 -m src.cli check d2 "Microsoft revenue grew 15% to \$64.7 billion, with Azure up 31%."
python3 -m src.cli summarize d1
OLLAMA_HOST=http://localhost:11434 OLLAMA_MODEL=llama3.2 python3 -m src.cli summarize d3   # optional LLM
python3 -m src.cli --eval      # exit 2 if precision or recall < 0.9
pytest -q
```

Eval: naive exact-text precision **0.36** (7 false alarms on rounding/derived numbers) -> checker precision **1.00**, recall **1.00**.

Limits: pairwise derivations can match by coincidence; "up 0.9%" vs "0.9 points" is treated as different on purpose. Filings in `data/` are made-up sample data.
