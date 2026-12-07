from datetime import date as d
import pytest
from src.pit import Fact, as_of_join, naive_join, leakage_report, latest_known
from src.cli import main

FACTS = [
    Fact("AAPL", d(2025, 9, 27), d(2025, 10, 30), 1.85),
    Fact("AAPL", d(2025, 12, 27), d(2026, 1, 29), 2.40, 1),
    Fact("AAPL", d(2025, 12, 27), d(2026, 1, 29), 2.42, 2),
]

def P(t, day, c=100.0):
    return {"ticker": t, "date": day, "close": c}

def test_uses_value_known_on_date_not_period_end():
    # Jan 2: Q4 ended Dec 27 but was not published until Jan 29
    r = as_of_join([P("AAPL", d(2026, 1, 2))], FACTS)[0]
    assert r["fact_value"] == 1.85 and r["status"] == "OK"

def test_on_publish_day_new_value_visible_and_restatement_wins():
    r = as_of_join([P("AAPL", d(2026, 1, 29))], FACTS)[0]
    assert r["fact_value"] == 2.42 and r["age_days"] == 0

def test_missing_when_nothing_known_yet():
    r = as_of_join([P("AAPL", d(2025, 10, 1)), P("NVDA", d(2026, 1, 2))], FACTS)
    assert [x["status"] for x in r] == ["MISSING", "MISSING"]

def test_stale_after_max_age():
    r = as_of_join([P("AAPL", d(2026, 7, 1))], FACTS, max_age_days=120)[0]
    assert r["status"] == "STALE" and r["age_days"] == 153

def test_naive_join_leaks_and_report_finds_it():
    prices = [P("AAPL", d(2026, 1, 2)), P("AAPL", d(2026, 2, 2))]
    assert naive_join(prices, FACTS)[0]["fact_value"] == 2.42  # future value!
    leaks = leakage_report(prices, FACTS)
    assert len(leaks) == 1 and leaks[0]["pit"] == 1.85

def test_rejects_published_before_period_end():
    with pytest.raises(ValueError):
        latest_known([Fact("X", d(2026, 3, 31), d(2026, 3, 1), 1.0)])

def test_series_sorted_per_ticker():
    idx = latest_known(list(reversed(FACTS)))
    assert [k for k, _ in idx["AAPL"]] == sorted(k for k, _ in idx["AAPL"])

def test_cli_sample(capsys):
    code = main(["data/prices.csv", "data/fundamentals.csv", "--fail-on-leak"])
    out = capsys.readouterr().out
    assert code == 2 and "naive join would leak future data on 2 of 9 rows" in out
    assert main(["data/prices.csv", "data/fundamentals.csv"]) == 1  # NVDA missing, MSFT stale
