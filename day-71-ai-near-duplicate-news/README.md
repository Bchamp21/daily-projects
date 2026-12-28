# Day 71 · AI · Spot near-duplicate news

Five sites post the same story. Your RAG or alert bot should see it **once**.
This tool groups near-duplicates fast, keeps the **earliest** one, and drops the rest.

```mermaid
flowchart LR
    N[News articles] --> S[Cut into 3-word pieces]
    S --> M[MinHash: 64 small numbers per article]
    M --> L[LSH buckets: only same-bucket pairs move on]
    L --> J{Real overlap<br/>Jaccard}
    J -- ">= 0.5" --> D[Duplicate]
    J -- "0.25 to 0.5" --> Q{Optional local LLM<br/>same event?}
    Q -- yes --> D
    Q -- "no / error" --> K[Keep both]
    J -- "< 0.25" --> K
    D --> G[Group, keep earliest]
```

## Run it
No key or download needed.
```bash
cd day-71-ai-near-duplicate-news
pip install -r requirements.txt
python dedup.py            # 10 articles, checked 7 of 45 pairs ... keep 6
python dedup.py --eval     # naive recall 0.00 vs minhash recall 1.00
python dedup.py --json
python dedup.py --file my_news.jsonl   # one {"id","published","text"} per line
python -m pytest -q
```

Optional local LLM for the borderline pairs:
```bash
ollama pull llama3.2
python dedup.py --ollama
```

## How it works
- **Shingles**: "shares rose 6%" is one piece. Same pieces = same wording.
- **Jaccard** = shared pieces / all pieces. 1.0 = same text.
- **MinHash**: 64 tiny numbers per article. The share of equal numbers is about the Jaccard.
- **LSH**: split the 64 numbers into 32 bands of 2. Two articles are compared only if one band matches exactly. Here it checks 7 of 45 pairs.
- The LLM is asked only about the few borderline pairs. If it errors, we keep both.

## The key piece
```python
for band in range(bands):
    key = (band, tuple(sig[band*rows:(band+1)*rows]))
    buckets[key].append(doc_id)
```
Articles in the same bucket become a candidate pair. Every other pair is skipped without being compared.

## Good to know
- Wording, not meaning: "beat ... rose 6%" vs "missed ... fell 6%" scores 0.31. It stays separate, which is right.
- An LLM that always says "yes" would merge them. The tests check this.
- Fixed seed = same answer every run.

## Try this
Run with `--threshold 0.3`. Which wrong pair gets merged? Then add a rule: never merge two articles whose numbers (`6%`, `$2`) differ, and write a test for it.
