# Day 53 (AI): Semantic intent router for a stock assistant

A question comes in and the router picks the tool: **SQL** for prices, **RAG** for news, a **calculator** for portfolio math, or **refuse** for off-topic. If it isn't sure, it asks an LLM (optional Ollama) to choose between the top 2 routes, or asks the user to clarify. A wrong tool is worse than a clarifying question.

```mermaid
flowchart LR
  Q[question] --> V[TF-IDF vector]
  V --> S[score per route<br/>= closest example]
  S --> G{best >= 0.25 and<br/>margin >= 0.08?}
  G -- yes --> R[route: price / news / math / off_topic]
  G -- no --> L{LLM set?}
  L -- yes --> P[LLM picks from top 2 only]
  P -- valid label --> R
  P -- bad/crash --> C[clarify]
  L -- no --> C
```

## How it works
- `data/routes.json` has 7 example questions per route. Add examples to teach it.
- Route score = cosine similarity to that route's **closest** example (1-NN).
- **Margin** = best minus second-best. A small margin means two routes look alike.
- The LLM is only a tie-breaker, limited to 2 labels, and its answer is validated.
- `--eval` prints coverage, accuracy, wrong-tool count, a confusion matrix and a margin sweep.

## Run
```bash
pip install -r requirements.txt
python3 -m src.cli "what did AAPL close at yesterday"
python3 -m src.cli --eval          # exit 2 if accuracy < 0.9
OLLAMA_HOST=http://localhost:11434 python3 -m src.cli "AAPL close price news"   # optional LLM tie-break
pytest -q
```

Sample eval (22 questions): coverage 0.91, accuracy 1.00, 0 wrong-tool calls. A higher margin gives fewer answers but safer ones.
