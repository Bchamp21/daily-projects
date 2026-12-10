from datetime import date as d
import io
import pytest
from src.adjust import Action, adjust, suspect_jumps, validate_actions, returns
from src.cli import main


def P(t, day, c, v=1000):
    return {"ticker": t, "date": day, "close": c, "volume": v}

NV = [P("NVDA", d(2024, 6, 7), 1200.0, 100), P("NVDA", d(2024, 6, 10), 121.0, 1000)]
SPLIT = [Action("NVDA", d(2024, 6, 10), "split", 10)]


def test_split_divides_old_prices_and_multiplies_old_volume():
    r = {x["date"]: x for x in adjust(NV, SPLIT)}
    assert r[d(2024, 6, 7)]["adj_close"] == 120.0
    assert r[d(2024, 6, 7)]["adj_volume"] == 1000
    assert r[d(2024, 6, 10)]["adj_close"] == 121.0   # ex-date itself not adjusted


def test_split_removes_fake_crash_from_returns():
    rows = adjust(NV, SPLIT)
    assert returns(rows, "close")[0] < -0.8          # raw looks like -90%
    assert abs(returns(rows, "adj_close")[0]) < 0.02  # adjusted ~ +0.8%


def test_dividend_factor_uses_prior_close():
    rows = [P("MSFT", d(2024, 8, 14), 400.0), P("MSFT", d(2024, 8, 15), 399.0)]
    r = adjust(rows, [Action("MSFT", d(2024, 8, 15), "dividend", 4.0)])
    assert r[0]["factor"] == 0.99 and r[0]["adj_close"] == 396.0
    assert r[1]["factor"] == 1.0


def test_factors_compound_and_latest_row_equals_raw():
    rows = [P("X", d(2024, 1, 1), 100.0), P("X", d(2024, 1, 2), 50.0), P("X", d(2024, 1, 3), 49.0)]
    acts = [Action("X", d(2024, 1, 2), "split", 2), Action("X", d(2024, 1, 3), "dividend", 1.0)]
    r = adjust(rows, acts)
    assert r[0]["factor"] == pytest.approx(0.5 * 0.98)
    assert r[-1]["adj_close"] == r[-1]["close"]


def test_rerun_is_idempotent_raw_untouched():
    once = adjust(NV, SPLIT)
    twice = adjust(NV, SPLIT)
    assert once == twice and NV[0]["close"] == 1200.0


def test_suspect_jump_only_when_no_split_on_file():
    acme = [P("ACME", d(2024, 3, 1), 90.0), P("ACME", d(2024, 3, 4), 45.2)]
    assert suspect_jumps(acme, [])[0]["implied_ratio"] == pytest.approx(1.991, abs=1e-3)
    assert suspect_jumps(NV, SPLIT) == []


def test_validation_catches_bad_actions():
    errs = validate_actions([Action("A", d(2024, 1, 1), "split", 0),
                             Action("A", d(2024, 1, 2), "merger", 1),
                             Action("B", d(2024, 1, 1), "dividend", 1),
                             Action("B", d(2024, 1, 1), "dividend", 1)])
    assert len(errs) == 3


def test_dividend_bigger_than_price_rejected():
    rows = [P("Z", d(2024, 1, 1), 1.0), P("Z", d(2024, 1, 2), 1.0)]
    with pytest.raises(ValueError):
        adjust(rows, [Action("Z", d(2024, 1, 2), "dividend", 2.0)])


def test_cli_sample_flags_acme_exit_1():
    out, err = io.StringIO(), io.StringIO()
    code = main(["data/prices.csv", "data/actions.csv"], out, err)
    assert code == 1 and "SUSPECT_SPLIT ACME" in err.getvalue()
    assert "NVDA,2024-06-07,1208.88,120.888" in out.getvalue()
