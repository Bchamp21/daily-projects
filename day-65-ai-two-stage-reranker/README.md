# Day 65 (AI): Two-stage retrieval + reranker for stock news

Fast retrievers (BM25 / TF-IDF / bi-encoders) are great at finding candidates, but bag-of-words scoring gets fooled when a competitor article mentions the same ticker and buzzwords. This project splits search into two stages: a fast **Stage 1** retriever pulls top 6 candidates, then a slower **Stage 2** reranker scores each `(query, doc)` pair on subject match, title coverage, bigrams, and tight token proximity (with optional Ollama or Groq listwise LLM reranking).

```mermaid
flowchart LR
  Q[query] --> S1[Stage 1: Fast TF-IDF<br/>all docs -> top 6]
  S1 --> S2{Stage 2: Reranker<br/>top 6 -> top 3}
  S2 -- OLLAMA_HOST / GROQ_API_KEY --> LLM[LLM listwise rank<br/>strict ID check]
  LLM -- invalid / offline --> CF[Cross-features<br/>subject + proximity + bigrams]
  S2 -- offline --> CF
  LLM -- valid --> OUT[Final Top 3 + rank delta]
  CF --> OUT
```

## How it works
- `src/retriever.py`: Stage 1 TF-IDF cosine retriever over document text — fast and high recall, but ignores word order and who the article is really about.
- `src/reranker.py`: Stage 2 scores each `(query, candidate)` pair on primary-subject ticker match, title coverage, bigram overlap, and minimum-span proximity. If `OLLAMA_HOST` or `GROQ_API_KEY` is set, it asks the LLM to return a JSON array of doc IDs and falls back safely if the output is invalid.
- `src/pipeline.py`: wires Stage 1 (`stage1_k=6`) into Stage 2 (`top_k=3`) and reports `rank_delta` for each result.
- `src/eval.py`: benchmarks Stage 1 vs Stage 2 on 8 stock-news queries with competitor distractors; exits `2` if Stage 2 fails the gate (`Hit@1 < 0.90` or `MRR@3` does not improve).

## Run
```bash
pip install -r requirements.txt
python3 -m src.cli "AAPL iPhone revenue growth" --offline
OLLAMA_HOST=http://localhost:11434 OLLAMA_MODEL=llama3.2 python3 -m src.cli "AAPL iPhone revenue growth"
GROQ_API_KEY=your_key python3 -m src.cli "NVDA Blackwell data center GPU shipments"
python3 -m src.cli --eval --offline   # exit 0 on pass, 2 on fail
pytest -q
```

Eval (8 queries, offline): Stage 1 Hit@1 **0.25**, MRR@3 **0.62** (Recall@3 **1.00**) -> Stage 2 Hit@1 **1.00**, MRR@3 **1.00** (fixed 6 of 6 distractor-ranked queries).

Limits: offline cross-features rely on lexical signals and ticker-subject alignment rather than semantic synonyms; use a neural cross-encoder or the optional LLM reranker for paraphrase-heavy queries. News snippets in `data/` are made-up sample data.
