# Day 47 (AI): Follow-up question rewriting for chat RAG

Chat users ask follow-ups like **"Did it raise the dividend?"**. A retriever sees no company there and pulls the wrong news.
This project rewrites each follow-up into a **standalone query** before searching, and then measures how much that helps.

```mermaid
flowchart LR
  Q[Follow-up: Did it raise the dividend?] --> RW{Rewriter}
  H[(Chat memory: last company + topic)] --> RW
  RW -- Ollama up and output valid --> L[LLM rewrite]
  RW -- down or invalid --> R[Rule rewrite: add Apple AAPL]
  L --> S[TF-IDF search over news]
  R --> S
  S --> A{score >= 0.05?}
  A -- yes --> ANS[Answer + citation n02]
  A -- no --> IDK[I don't know]
```

## Results (16 news docs, 4 chats, 13 turns)

| mode | hit@1 | MRR |
|---|---|---|
| raw follow-up | 0.462 | 0.641 |
| rewritten | **1.000** | **1.000** |

## How it works
- `rewriter.py` **RuleRewriter**: remembers the last company and topic; adds them when a follow-up leaves them out ("What about Microsoft?" gets "dividend").
- **OllamaRewriter**: asks a local LLM, then `valid_rewrite` checks it is one short line and names the **same company** the chat is about. Otherwise it falls back to rules.
- `retriever.py`: stdlib TF-IDF with a tiny stemmer.
- `chat.py`: rewrite, search, extractive answer with a source id, abstain on low score.
- `evaluate.py`: hit@1 and MRR, raw vs rewritten.

## Run
```bash
pip install -r requirements.txt
pytest -q                      # 9 tests
python src/demo.py             # eval table + which turns got fixed
python src/demo.py --chat      # interactive; uses Ollama if running
# optional: ollama pull llama3.2 ; OLLAMA_MODEL / OLLAMA_URL env vars override defaults
```
