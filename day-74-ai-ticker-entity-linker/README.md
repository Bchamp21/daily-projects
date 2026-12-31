# Day 74 · AI · Ticker entity linker

News says "Apple shares rose" or "I ate an apple". Your RAG, alerts, or sentiment bot must know **which stock** a sentence is about, and must not tag fruit.
This tool finds company names and turns them into tickers.

```mermaid
flowchart LR
    T[News sentence] --> C{"$TSLA or AAPL?"}
    C -- yes --> L[Link]
    C -- no --> N{Known name?<br/>longest first}
    N -- "clear: Microsoft, Apple Inc" --> L
    N -- "unclear: Apple, Amazon, Meta, Tesla" --> U{Capitalized?}
    U -- no --> S[Skip]
    U -- yes --> X{Nearby words}
    X -- "rainforest, Nikola" --> S
    X -- "shares, earnings" --> L
    X -- none --> Q{Optional local LLM}
    Q -- yes --> L
    Q -- "no / error / off" --> S
```

## Run it
No key or download needed.
```bash
cd day-74-ai-ticker-entity-linker
pip install -r requirements.txt
python linker.py                          # tags 12 demo sentences
python linker.py "Apple shares jumped"    # tag your own sentence
python linker.py --eval                   # naive precision 0.73 vs linker 1.00
python linker.py --json
python -m pytest -q                       # 10 tests
```

Optional local LLM for unclear names:
```bash
ollama pull llama3.2
python linker.py --ollama "Apple opened a new office in Denver"
```
Set `OLLAMA_MODEL` to use another model. No API key is used.

## How it works
- **Cashtags** (`$TSLA`) and upper-case symbols (`AAPL`) link right away.
- **Longest name first**: "Apple Inc" wins over "Apple". "Nvidia's" becomes "Nvidia".
- **Unclear words** need a capital letter and a finance word within 6 words.
- **Stop words** like "rainforest" or "Nikola" block a link, even if the LLM says yes.
- The LLM is asked only when the rules can't decide. Any error means no link.

## The key piece
```python
near = {t[2] for t in toks[max(0, i - WINDOW): i + n + WINDOW]}
if near & NEGATIVE_CUES:  return None        # "Amazon rainforest"
if near & FINANCE_CUES:   return "name+cue"  # "Apple shares"
```
A set of nearby words, then two set overlaps. Cheap, clear, and easy to test.

## Eval (12 labeled sentences)
| Method | Precision | Recall | Wrong links |
|---|---|---|---|
| Naive: any name, any case | 0.73 | 1.00 | 4 |
| This linker | 1.00 | 1.00 | 0 |

`--eval` exits with code 2 if precision drops below 0.9, so CI can catch it.

## Try this
Add Walmart (`WMT`) and Target (`TGT`). "Target" is an unclear word ("price target"). Add it to `AMBIGUOUS`, add "price" to `NEGATIVE_CUES`, and write a test for "Analysts raised their price target on Apple shares".
