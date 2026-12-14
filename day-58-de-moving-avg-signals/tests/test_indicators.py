import sys, pathlib
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1] / "src"))
from indicators import Row, compute, main  # noqa: E402

DATA = pathlib.Path(__file__).resolve().parents[1] / "data" / "prices.csv"


def series(ticker, closes):
    return [Row(ticker, f"2026-01-{i+1:02d}", c) for i, c in enumerate(closes)]


def test_sma_and_warmup():
    out = compute(series("A", [1, 2, 3, 4, 5]), short=2, long=3)
    assert [r.sma_s for r in out] == [None, 1.5, 2.5, 3.5, 4.5]
    assert [r.sma_l for r in out] == [None, None, 2.0, 3.0, 4.0]
    assert out[0].ret_1d is None and out[1].ret_1d == 1.0


def test_golden_and_death_cross():
    closes = [10, 9, 8, 7, 6, 8, 10, 12, 10, 8, 6, 4]
    out = compute(series("A", closes), short=2, long=4)
    sigs = [(r.trade_date, r.signal) for r in out if r.signal]
    assert sigs[0][1] == "GOLDEN_CROSS"
    assert sigs[-1][1] == "DEATH_CROSS"
    assert len(sigs) == 2


def test_no_signal_during_warmup():
    out = compute(series("A", [5, 1, 9]), short=2, long=3)
    assert all(r.signal is None for r in out)


def test_tickers_isolated_and_unordered_input():
    a = series("A", [1, 2, 3, 4])
    b = series("B", [100, 200, 300, 400])
    mixed = [b[2], a[3], a[0], b[0], a[2], b[3], a[1], b[1]]
    out = compute(mixed, short=2, long=3)
    a_out = [r for r in out if r.ticker == "A"]
    assert [r.trade_date for r in a_out] == sorted(r.trade_date for r in a_out)
    assert a_out[-1].sma_l == 3.0  # B's prices never leak into A


def test_rsi_all_up_is_100_and_warmup():
    out = compute(series("A", list(range(1, 20))), short=2, long=3)
    assert all(r.rsi_14 is None for r in out[:14])
    assert out[14].rsi_14 == 100.0


def test_rsi_mixed_in_range():
    closes = [44, 44.3, 44.1, 43.6, 44.3, 44.8, 45.1, 45.4, 45.8, 46.1, 45.9, 46.3, 46.0, 46.4, 46.2, 45.6]
    out = compute(series("A", closes), short=2, long=3)
    assert 0 < out[-1].rsi_14 < 100


def test_duplicate_date_last_wins():
    rows = series("A", [1, 2, 3]) + [Row("A", "2026-01-03", 30)]
    out = compute(rows, short=2, long=3)
    assert len(out) == 3 and out[-1].close == 30


def test_bad_windows():
    import pytest
    with pytest.raises(ValueError):
        compute(series("A", [1, 2]), short=5, long=5)


def test_cli_sample(capsys):
    assert main([str(DATA), "5", "20"]) == 0
    text = capsys.readouterr().out
    assert "GOLDEN_CROSS" in text and "DEATH_CROSS" in text
