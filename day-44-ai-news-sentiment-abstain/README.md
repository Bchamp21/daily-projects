# Day 44 (AI): Stock-news sentiment with dynamic few-shot + abstain gate

A classifier that is right 87% of the time still gets 1 in 8 headlines wrong. In finance that hurts.
This project gives each headline a **confidence score**. If confidence is low, it says `needs_review`
and does not guess. Then it **picks the threshold** that lets it answer the most headlines while
still hitting a target accuracy.

```mermaid
flowchart LR
    H[(Headline)] --> S[TF-IDF kNN<br/>pick k similar<br/>train examples]
    S --> P[Few-shot prompt]
    P --> L{Ollama up?}
    L -- yes --> V{Valid label?}
    V -- no, retry once --> L
    V -- still no --> B
    L -- no --> B[Baseline<br/>lexicon + TF-IDF centroids]
    V -- yes --> C[Confidence =<br/>LLM self + kNN vote + baseline agree]
    B --> C2[Confidence = softmax top prob]
    C --> G{conf >= threshold?}
    C2 --> G
    G -- yes --> A[label]
    G -- no --> R[needs_review]
    A --> M[accuracy, P/R, confusion,<br/>coverage vs accuracy]
    M --> T[Pick lowest threshold<br/>meeting target accuracy]
```

## How it works
- `data/headlines.json` - 42 short headlines (27 train, 15 test), positive / negative / neutral.
- `textsim.py` - stdlib TF-IDF + cosine. No numpy, no sklearn.
- `baseline.py` - lexicon word votes + similarity to each class centroid, softmax gives the confidence.
- `fewshot.py` - `FewShotSelector.select` picks the k most similar train headlines; `build_prompt` makes the prompt.
- `classifier.py` - `SentimentClassifier.classify`: calls Ollama (`OLLAMA_HOST`, `OLLAMA_MODEL`, default `llama3.2`),
  `parse_label` checks the answer is a real label, retries once, falls back to the baseline if Ollama is down
  or the answer is still bad. `gate` turns low confidence into `needs_review`.
- `metrics.py` - accuracy, per-class precision/recall, confusion matrix, `coverage_table`, `pick_threshold`.
- `demo.py` - prints the full report. `TARGET_ACC` env sets the target (default 0.95).

## Run
```bash
python3 -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
pytest -q                              # 10 tests, offline (LLM is mocked)
python src/demo.py                     # no Ollama -> baseline fallback
# with an LLM: ollama pull llama3.2 && OLLAMA_HOST=http://localhost:11434 python src/demo.py
```

Sample output (no Ollama, baseline fallback):

| threshold | coverage | accuracy (answered) | answered |
|---|---|---|---|
| 0.00 | 100% | 86.7% | 15 |
| 0.60 | 100% | 86.7% | 15 |
| 0.70 | 67% | 100.0% | 10 |
| 0.80 | 53% | 100.0% | 8 |
| 0.90 | 13% | 100.0% | 2 |

Accuracy with no gate: 86.7%. Chosen threshold for target 95%: **0.70** -> coverage 67%, accuracy 100.0%.
The 5 headlines sent to review include both mistakes.

## Try this
1. Run `TARGET_ACC=0.85 python src/demo.py`. Which threshold is picked now, and how much coverage do you win back?
2. Add `"climb"` to `POS` in `baseline.py`. Does "Gringotts shares climb as bank holds dividend" move out of `needs_review`?
