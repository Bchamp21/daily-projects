# Day 62 (AI): Structured JSON output validator + self-repair loop

LLMs love breaking JSON: markdown fences, chatty intros, trailing commas, wrong enum words, or `confidence: 95` instead of `0.95`. This tool cleans the text, validates every field at once, feeds the exact errors back to the LLM to self-repair (up to 2 retries), and fails closed (exit `2`) if it still can't produce valid JSON.

```mermaid
flowchart LR
  N[earnings note] --> L[LLM call<br/>Ollama / Groq / offline]
  L --> P[extract_json<br/>strip fences + trailing commas]
  P --> V{validate_event<br/>all fields OK?}
  V -- yes --> OK[typed EarningsEvent<br/>exit 0]
  V -- no --> R{retries left?}
  R -- yes --> F[repair prompt<br/>with exact error list] --> L
  R -- no --> FAIL[fail closed: ok=false<br/>exit 2]
```

## How it works
- `src/parser.py`: unwraps ```json fences, scans for the first balanced `{...}` (ignoring braces inside strings), strips trailing commas, and runs `json.loads`.
- `src/schema.py`: checks `ticker`, `event_type`, `sentiment`, `revenue_b`, `guidance`, and `confidence` (rejecting booleans as numbers) and returns **all** errors at once.
- `src/repair.py`: loops up to `1 + max_retries` times; each retry sends the previous bad output plus the exact list of validation errors.
- `src/llm.py`: uses `OLLAMA_HOST` (+ `OLLAMA_MODEL`) or `GROQ_API_KEY` if set, otherwise a deterministic offline extractor so everything runs with zero keys.
- `src/eval.py`: 8 messy LLM output cases comparing naive `json.loads` against the extract + repair loop.

## Run
```bash
pip install -r requirements.txt
python3 -m src.cli extract n1
python3 -m src.cli validate '```json {"ticker":"AAPL","event_type":"earnings_beat","sentiment":"bullish","revenue_b":94.9,"guidance":"raised","confidence":0.9,} ```'
OLLAMA_HOST=http://localhost:11434 OLLAMA_MODEL=llama3.2 python3 -m src.cli extract n2   # optional Ollama
GROQ_API_KEY=your_key python3 -m src.cli extract n3                                     # optional Groq
python3 -m src.cli --eval      # exit 2 if repair_pass_rate < 0.9 or fail_closed_rate < 1.0
pytest -q
```

Eval: naive single-shot `json.loads` pass rate **0.14** (1/7) -> extract + repair loop **1.00** (7/7), with **1.00** fail-closed rate on unrecoverable text.

Limits: checks structure and types, not whether the numbers match the source text (pair with Day 59's numeric faithfulness checker for factual checks). Notes in `data/` are made-up sample data.
