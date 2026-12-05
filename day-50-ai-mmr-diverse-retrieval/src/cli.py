"""python3 -m src.cli "apple iphone earnings" --k 3 --lam 0.6 [--ollama]"""
import argparse

from .evaluate import load
from .mmr import collapse_duplicates, mmr, top_k
from .vectors import embed_all


def main(argv=None):
    p = argparse.ArgumentParser()
    p.add_argument("query")
    p.add_argument("--k", type=int, default=3)
    p.add_argument("--lam", type=float, default=0.6)
    p.add_argument("--ollama", action="store_true", help="use local Ollama embeddings if up")
    a = p.parse_args(argv)
    news, _ = load()
    texts = [n["text"] for n in news]
    qv, dv, backend = embed_all(a.query, texts, a.ollama)
    print(f"backend={backend}")
    print("PLAIN top-k:")
    for i in top_k(qv, dv, a.k):
        print(f"  [{news[i]['story']}] {texts[i]}")
    print(f"MMR (lam={a.lam}):")
    for i in mmr(qv, dv, a.k, a.lam):
        print(f"  [{news[i]['story']}] {texts[i]}")
    print("Duplicate groups in plain top-10:")
    for kept, dupes in collapse_duplicates(top_k(qv, dv, 10), dv):
        if dupes:
            print(f"  {news[kept]['id']} absorbs {[news[d]['id'] for d in dupes]}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
