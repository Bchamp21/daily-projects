from src.eval import load_index, run_eval
from src.pipeline import decomposed


def test_every_company_gets_a_slot():
    out = decomposed(load_index(), "Compare Apple and Microsoft gross margin", k=2)
    assert out["context_ids"] == ["a1", "m1"]


def test_no_evidence_is_flagged_not_faked():
    out = decomposed(load_index(), "Microsoft, Amazon and Apple layoffs and job cuts", k=3)
    status = {p["subquery"].split()[0]: p["status"] for p in out["per_subquery"]}
    assert status == {"MSFT": "OK", "AMZN": "OK", "AAPL": "NO_EVIDENCE"}
    assert not any(i.startswith("a") for i in out["context_ids"])


def test_decomposition_beats_single_query():
    res = run_eval(k=3)
    assert res["decomposed_recall"] >= 0.9
    assert res["decomposed_recall"] > res["single_recall"]
