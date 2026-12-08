"""python3 -m src.cli "what did AAPL close at yesterday"   |   python3 -m src.cli --eval"""
import argparse
import json
import sys

from .router import Router, evaluate, load, ollama_llm, sweep


def main(argv=None) -> int:
    p = argparse.ArgumentParser(description="Route a stock question to the right tool")
    p.add_argument("question", nargs="?")
    p.add_argument("--routes", default="data/routes.json")
    p.add_argument("--evalset", default="data/eval.jsonl")
    p.add_argument("--eval", action="store_true", help="run eval + margin sweep")
    p.add_argument("--min-accuracy", type=float, default=0.9)
    a = p.parse_args(argv)
    examples, rows = load(a.routes, a.evalset)
    router = Router(examples, llm=ollama_llm())
    if a.eval:
        rep = evaluate(router, rows)
        print(json.dumps(rep, indent=2))
        for s in sweep(examples, rows):
            print(s)
        return 0 if rep["accuracy"] >= a.min_accuracy else 2
    if not a.question:
        p.error("give a question or --eval")
    d = router.route(a.question)
    print(json.dumps(d.__dict__))
    return 0


if __name__ == "__main__":
    sys.exit(main())
