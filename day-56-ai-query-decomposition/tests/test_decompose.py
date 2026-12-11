from src.decompose import decompose, find_tickers, rule_decompose, validate
from src.retriever import tokenize


def test_aliases_map_to_tickers():
    assert tokenize("Apple's layoffs") == ["aapl", "layoff"]
    assert find_tickers("Compare Apple and MSFT and apple") == ["AAPL", "MSFT"]


def test_rule_split_one_per_company():
    assert rule_decompose("Compare Apple and Microsoft gross margin") == ["AAPL gross margin", "MSFT gross margin"]


def test_single_company_not_split():
    assert decompose("Nvidia gross margin")["subqueries"] == ["Nvidia gross margin"]


def test_validator():
    q = "Compare Apple and Microsoft margin"
    assert validate('["Apple margin", "Microsoft margin"]', q)[0] == ["Apple margin", "Microsoft margin"]
    assert validate('```json\n["Apple margin","MSFT margin"]\n```', q)[0]
    assert validate('["Apple margin"]', q)[0] is None  # dropped a company
    assert validate('["Apple and Microsoft margin"]', q)[0] is None  # two in one
    assert validate('["Apple margin", "Tesla margin"]', q)[0] is None  # invented company
    assert validate("Sure! Here you go", q)[0] is None


def test_bad_or_crashing_llm_falls_back_to_rules():
    q = "Tesla and Amazon margin"
    bad = decompose(q, llm=lambda _: '["Tesla margin"]')
    assert bad["source"] == "rule" and "!=" in bad["reason"]

    def boom(_):
        raise TimeoutError("down")
    crash = decompose(q, llm=boom)
    assert crash["source"] == "rule" and "LLM error" in crash["reason"]
    good = decompose(q, llm=lambda _: '["Tesla margin", "Amazon margin"]')
    assert good["source"] == "llm"
