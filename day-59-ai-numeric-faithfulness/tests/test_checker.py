import pytest

from src.checker import check, naive_check, repair
from src.eval import load, run
from src import summarize as summ

DOCS, _ = load()


def statuses(summary, doc):
    return {f.raw: f.status for f in check(summary, DOCS[doc])}


def test_rounding_and_derivations_pass():
    s = statuses("Apple revenue rose about 4.9% to $85.8 billion; gross margin improved 0.9 points to 46.3%.", "d1")
    assert s == {"4.9%": "DERIVED", "$85.8 billion": "SUPPORTED", "0.9 points": "DERIVED", "46.3%": "SUPPORTED"}


def test_dollar_difference_is_derived():
    assert statuses("Revenue of $64.7 billion was up $8.5 billion.", "d2")["$8.5 billion"] == "DERIVED"


def test_changed_number_is_flagged():
    s = statuses("Microsoft revenue grew 15% to $64.7 billion, with Azure up 31%.", "d2")
    assert s["31%"] == "UNSUPPORTED" and s["15%"] == "DERIVED"


def test_kind_mismatch_is_flagged():
    # 46.3 exists as a percent, not as dollars
    assert statuses("Apple earned $46.3 per share.", "d1")["$46.3"] == "UNSUPPORTED"


def test_naive_baseline_false_alarms_on_rounding():
    flagged = [f.raw for f in naive_check("Revenue hit $85.8 billion.", DOCS["d1"]) if f.status == "UNSUPPORTED"]
    assert flagged == ["$85.8 billion"]


def test_repair_drops_only_bad_sentence():
    s = "Gross margin was 78.4%. The board approved a $60 billion buyback."
    assert repair(s, DOCS["d3"]) == "Gross margin was 78.4%."


def test_eval_beats_baseline():
    res = run()
    assert res["faithfulness_checker"] == {"precision": 1.0, "recall": 1.0, "tp": 4, "fp": 0, "fn": 0}
    assert res["naive_exact_text"]["precision"] < 0.5


def test_fallback_summary_is_faithful(monkeypatch):
    monkeypatch.delenv("OLLAMA_HOST", raising=False)
    text, how = summ.summarize(DOCS["d2"])
    assert how == "extractive"
    assert all(f.status != "UNSUPPORTED" for f in check(text, DOCS["d2"]))
