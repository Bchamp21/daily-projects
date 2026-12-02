"""python src/demo.py            -> eval table (raw vs rewritten)
python src/demo.py --chat     -> interactive chat (uses Ollama if running, else rules)"""
import sys

from chat import ChatRAG
from evaluate import compare, load
from retriever import Retriever
from rewriter import OllamaRewriter


def report():
    docs, convs = load()
    res = compare(docs, convs)
    lines = [f"{'mode':10} hit@1  MRR"]
    for mode in ("raw", "rewritten"):
        lines.append(f"{mode:10} {res[mode]['hit@1']:.3f}  {res[mode]['mrr']:.3f}")
    lines.append("")
    for raw, rw in zip(res["raw"]["rows"], res["rewritten"]["rows"]):
        if raw["rank"] != 1 and rw["rank"] == 1:
            lines.append(f"fixed: '{raw['q']}' -> '{rw['query']}'")
    return "\n".join(lines)


def chat():
    docs, _ = load()
    bot = ChatRAG(Retriever(docs), OllamaRewriter())
    print("Ask about AAPL/MSFT/NVDA/TSLA news. Empty line quits.")
    while (q := input("> ").strip()):
        out = bot.ask(q)
        print(f"  [query] {out['query']}\n  {out['answer']} [{out['source']}]")


if __name__ == "__main__":
    chat() if "--chat" in sys.argv else print(report())
