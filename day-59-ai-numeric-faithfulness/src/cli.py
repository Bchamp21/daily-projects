"""python3 -m src.cli check d2 "summary" | summarize d1 | --eval
Exit codes: 0 ok, 2 unsupported number found / eval below bar."""
import argparse
import json
import sys

from .checker import check, repair
from .eval import load, run
from .summarize import summarize


def show(summary: str, source: str) -> int:
    findings = check(summary, source)
    print("summary:", summary)
    for f in findings:
        print(f"  {f.status:<11} {f.raw:<16} {f.evidence}")
    bad = [f for f in findings if f.status == "UNSUPPORTED"]
    if bad:
        print("repaired:", repair(summary, source) or "(nothing safe left)")
    print("verdict:", "FAIL" if bad else "PASS")
    return 2 if bad else 0


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("cmd", nargs="?", choices=["check", "summarize"])
    ap.add_argument("doc", nargs="?")
    ap.add_argument("summary", nargs="?")
    ap.add_argument("--eval", action="store_true")
    a = ap.parse_args(argv)
    if a.eval:
        res = run()
        print(json.dumps(res, indent=2))
        f = res["faithfulness_checker"]
        return 0 if f["precision"] >= 0.9 and f["recall"] >= 0.9 else 2
    docs, _ = load()
    if a.doc not in docs:
        ap.error(f"doc must be one of {sorted(docs)}")
    if a.cmd == "summarize":
        text, how = summarize(docs[a.doc])
        print("made by:", how)
        return show(text, docs[a.doc])
    if a.cmd == "check" and a.summary:
        return show(a.summary, docs[a.doc])
    ap.error("use: check DOC SUMMARY | summarize DOC | --eval")


if __name__ == "__main__":
    sys.exit(main())
