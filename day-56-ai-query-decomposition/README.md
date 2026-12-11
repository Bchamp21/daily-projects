# Day 56 (AI): Query decomposition for multi-company stock questions

"Compare Apple and Microsoft gross margin" is really **two** searches. One combined search gets pulled toward market-wrap stories that just name both companies, or toward the company with the most coverage (Nvidia). This app splits the question into one sub-question per company, searches each, and gives every company a fair slot in the context. If a company has no matching story, it says **NO_EVIDENCE** instead of faking one.

```mermaid
flowchart LR
  Q[question] --> T{how many<br/>companies?}
  T -- 0-1 --> S1[search as is]
  T -- 2+ --> L{LLM set?}
  L -- yes --> V{validator:<br/>JSON list, 1 company each,<br/>same companies}
  V -- pass --> SUB[sub-questions]
  V -- fail --> R[rule split:<br/>TICKER + topic words]
  L -- no / error --> R
  R --> SUB
  SUB --> E[search each<br/>keep hits with company + topic]
  E --> F{any hit?}
  F -- no --> N[NO_EVIDENCE]
  F -- yes --> M[round-robin merge<br/>same budget k]
  S1 --> M
```

## How it works
- `src/retriever.py`: pure-Python TF-IDF; aliases map Apple -> `aapl` so names and tickers match.
- `src/decompose.py`: optional Ollama proposes sub-questions; `validate()` rejects anything that drops, merges or invents a company; rules are the fallback.
- `src/pipeline.py`: a hit counts only if it has the company **and** a topic word; merge takes rank 1 from each company, then rank 2, up to k docs.
- `src/eval.py`: recall@k for single query vs decomposed on 7 sample questions.

## Run
```bash
pip install -r requirements.txt
python3 -m src.cli "Compare Apple and Microsoft gross margin"
python3 -m src.cli --eval            # exit 2 if decomposed recall < 0.9
OLLAMA_HOST=http://localhost:11434 OLLAMA_MODEL=llama3.2 python3 -m src.cli "Tesla and Amazon margin"   # optional LLM split
pytest -q
```

Eval on the sample news (k=3): **single query 0.88 -> decomposed 1.00** recall. Apple + Microsoft margin: single gets `[w1 market wrap, a1, n1 Nvidia]`; decomposed gets `[a1, m1]`. Apple layoffs: flagged NO_EVIDENCE.

News in `data/news.json` is made-up sample data.
