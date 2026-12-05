# Day 50 (AI): MMR diverse retrieval for stock news

Plain top-k retrieval returns the **same wire story 3 times**. MMR (Maximal Marginal Relevance) picks docs that are relevant **and** different from what's already picked, and a duplicate collapser groups wire copies.

```mermaid
flowchart LR
  Q[Query] --> E[Embed: TF-IDF or Ollama]
  N[(news.json)] --> E
  E --> P[Candidate pool: top 10 by similarity]
  P --> M{MMR loop}
  M -->|score = lam*relevance - (1-lam)*max sim to picked| S[Pick best]
  S --> M
  S --> R[Top k: diverse stories]
  P --> C[Collapse near-duplicates]
```

## Result (k=3, lam=0.6)
| query | plain distinct stories | MMR |
|---|---|---|
| apple iphone earnings | 1 | 3 |
| nvidia chip earnings | 2 | 2 |
| apple stock news | 1 | 3 |

## Run
```bash
pip install -r requirements.txt
python3 -m pytest -q            # 9 tests
python3 -m src.evaluate         # plain vs MMR table
python3 -m src.cli "apple iphone earnings" --k 3 --lam 0.6
python3 -m src.cli "apple stock news" --ollama   # optional: ollama pull nomic-embed-text
```
`OLLAMA_HOST` (env var) points at Ollama; if it's down the app falls back to TF-IDF. No keys needed.

## Files
- `src/vectors.py` pure-Python TF-IDF + cosine, optional Ollama `/api/embed`
- `src/mmr.py` `top_k`, `mmr`, `collapse_duplicates`
- `src/evaluate.py` distinct relevant stories @k
- `src/cli.py` side-by-side demo
