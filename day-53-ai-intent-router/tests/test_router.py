import json
import pathlib
import subprocess
import sys

import pytest

from src.router import CLARIFY, Router, evaluate, load, sweep, tokens

ROOT = pathlib.Path(__file__).resolve().parents[1]
EX, ROWS = load(ROOT / "data/routes.json", ROOT / "data/eval.jsonl")


def test_tokens_drop_stopwords_and_stem():
    assert tokens("What are the prices of AAPL?") == ["price", "aapl"]


@pytest.mark.parametrize("q,route", [
    ("closing price of NVDA last Friday", "price_lookup"),
    ("latest news headlines on AAPL", "news_search"),
    ("calculate the return of my portfolio", "portfolio_math"),
    ("write a poem about dogs", "off_topic"),
])
def test_clear_questions_route_by_embedding(q, route):
    d = Router(EX).route(q)
    assert (d.route, d.source) == (route, "embed")


def test_gibberish_asks_to_clarify():
    d = Router(EX).route("zzqx blorp")
    assert d.route == CLARIFY and d.score == 0.0


def test_gray_zone_uses_llm_but_only_top2_labels():
    seen = {}

    def fake_llm(q, choices):
        seen["choices"] = choices
        return choices[1].upper() + "\n"  # messy casing/whitespace is normalised

    r = Router(EX, min_margin=1.0, llm=fake_llm)  # force gray zone
    d = r.route("AAPL close price news")
    assert d.source == "llm" and len(seen["choices"]) == 2 and d.route == seen["choices"][1]


def test_llm_bad_label_or_crash_falls_back_to_clarify():
    for llm in (lambda q, c: "off_topic_maybe", lambda q, c: 1 / 0):
        assert Router(EX, min_margin=1.0, llm=llm).route("AAPL price").route == CLARIFY


def test_unknown_route_rejected():
    with pytest.raises(ValueError):
        Router({"crypto": ["btc price"]})


def test_eval_meets_bar_and_confusion_counts():
    rep = evaluate(Router(EX), ROWS)
    assert rep["accuracy"] >= 0.9 and rep["wrong_tool"] <= 1
    assert sum(sum(v.values()) for v in rep["confusion"].values()) == rep["n"] == len(ROWS)


def test_higher_margin_trades_coverage_for_safety():
    s = sweep(EX, ROWS)
    cov = [x["coverage"] for x in s]
    wrong = [x["wrong_tool"] for x in s]
    assert cov == sorted(cov, reverse=True) and wrong == sorted(wrong, reverse=True)


def test_cli_single_question_and_eval(tmp_path):
    out = subprocess.run([sys.executable, "-m", "src.cli", "tell me a joke"], cwd=ROOT,
                         capture_output=True, text=True, env={"PATH": ""})
    assert out.returncode == 0 and json.loads(out.stdout)["route"] == "off_topic"
    ev = subprocess.run([sys.executable, "-m", "src.cli", "--eval"], cwd=ROOT,
                        capture_output=True, text=True, env={"PATH": ""})
    assert ev.returncode == 0 and '"coverage"' in ev.stdout
