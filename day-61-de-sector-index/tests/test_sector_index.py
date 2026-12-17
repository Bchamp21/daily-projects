import sys, pathlib
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1] / "src"))
from sector_index import build, load_prices, load_constituents, main  # noqa: E402

DATA = pathlib.Path(__file__).resolve().parents[1] / "data"
P, C = str(DATA / "prices.csv"), str(DATA / "constituents.csv")


def pts(**kw):
    return {(p.sector, p.trade_date): p for p in build(load_prices(P), load_constituents(C), **kw)}


def test_base_100_and_single_member_tracks_price():
    r = pts()
    assert r[("ENERGY", "2026-01-05")].level == 100.0
    assert r[("ENERGY", "2026-01-05")].daily_return is None
    assert r[("ENERGY", "2026-01-09")].level == 102.5  # 100 * 82/80


def test_new_member_joins_without_jump():
    r = pts()
    p = r[("TECH", "2026-01-07")]
    assert p.members == 3  # NVDA joined
    # return uses only AAPL+MSFT (on both days): (1010+1010)/(1020+990) - 1
    assert abs(p.daily_return - (2020 / 2010 - 1)) < 1e-6


def test_return_equals_prev_weight_weighted_returns():
    r = pts()
    w_aapl, w_msft = 1000 / 2000, 1000 / 2000
    expected = w_aapl * (102 / 100 - 1) + w_msft * (198 / 200 - 1)
    assert abs(r[("TECH", "2026-01-06")].daily_return - expected) < 1e-6


def test_missing_price_carried_as_stale():
    r = pts()
    p = r[("FIN", "2026-01-07")]
    assert p.members == 2 and p.stale == 1
    # GS carried at 303, so only JPM moved: (152*4+606)/(151*4+606) - 1
    assert abs(p.daily_return - ((608 + 606) / (604 + 606) - 1)) < 1e-6


def test_too_stale_is_dropped():
    p = pts(max_stale_days=0)[("FIN", "2026-01-07")]
    assert p.members == 1 and p.stale == 0


def test_dedupe_last_row_wins(tmp_path):
    f = tmp_path / "p.csv"
    f.write_text("ticker,trade_date,close\nXOM,2026-01-05,80\nXOM,2026-01-06,999\nXOM,2026-01-06,88\n")
    r = {p.trade_date: p for p in build(load_prices(str(f)), {"XOM": ("ENERGY", 1)})}
    assert r["2026-01-06"].level == 110.0


def test_cli_exit_codes(capsys):
    assert main([P, C]) == 2  # ENERGY has 1 member -> top_weight 1.0 > 0.6
    assert "CONCENTRATED" in capsys.readouterr().out
    assert main([P, C, "1.0"]) == 0
    assert main([]) == 1
