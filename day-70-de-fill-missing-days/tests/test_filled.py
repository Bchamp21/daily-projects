import random
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parents[1]))
from run_local import HERE, build, daily_totals, get_filled, load_csv, run_checks


def prices(ticker, closes):
    """None means the row never arrived."""
    return [
        (ticker, f"2026-12-{i:02d}", float(c), f"2026-12-{i:02d}T21:00:00Z")
        for i, c in enumerate(closes, 1)
        if c is not None
    ]


def shape(db, ticker):
    return [(r["close"], r["days_old"]) for r in get_filled(db) if r["ticker"] == ticker]


FULL = prices("FULL", [1, 1, 1, 1, 1])  # trades every day, so every day is on the list


def test_gap_takes_last_real_price():
    db = build(FULL + prices("A", [10, None, None, 13, 14]))
    assert shape(db, "A") == [(10, 0), (10, 1), (10, 2), (13, 0), (14, 0)]


def test_uses_last_price_not_highest():
    # Prices fall before the gap: a plain running MAX would wrongly give 20.
    db = build(FULL + prices("A", [20, 15, None, None, 16]))
    assert shape(db, "A") == [(20, 0), (15, 0), (15, 1), (15, 2), (16, 0)]


def test_gap_at_the_end_is_filled():
    db = build(FULL + prices("A", [10, 11, 12, None, None]))
    assert shape(db, "A")[-2:] == [(12, 1), (12, 2)]


def test_no_rows_before_a_tickers_first_day():
    db = build(FULL + prices("NEW", [None, None, 50, None, 52]))
    assert shape(db, "NEW") == [(50, 0), (50, 1), (52, 0)]


def test_tickers_do_not_share_prices():
    db = build(FULL + prices("A", [10, None, 12, 13, 14]) + prices("B", [99, 98, 97, 96, 95]))
    assert shape(db, "A")[1] == (10, 1)


def test_newest_duplicate_wins_and_is_the_one_carried():
    rows = FULL + prices("A", [10, None, 12, 13, 14]) + [("A", "2026-12-01", 11.0, "2026-12-01T23:00:00Z")]
    assert shape(build(rows), "A")[:2] == [(11, 0), (11, 1)]


def test_empty_price_counts_as_missing():
    rows = FULL + prices("A", [10, None, 12, 13, 14]) + [("A", "2026-12-02", None, "2026-12-02T21:00:00Z")]
    assert shape(build(rows), "A")[1] == (10, 1)


def test_day_missing_for_everyone_is_not_found():
    # Known limit: the day list comes from the data itself.
    db = build(prices("A", [10, None, 12]) + prices("B", [20, None, 22]))
    assert len(get_filled(db)) == 4


def test_sample_portfolio_no_longer_drops():
    db = build(load_csv(HERE / "data" / "prices.csv"))
    assert daily_totals(db, "silver_prices")["2026-12-17"] == 101
    assert daily_totals(db, "gold_prices_filled")["2026-12-17"] == 604


def test_checks_pass_on_sample_and_random_gaps():
    rng = random.Random(70)
    rows = load_csv(HERE / "data" / "prices.csv")
    for ticker in "ABCDE":
        rows += prices(ticker, [rng.choice([None, 8, 9, 10]) for _ in range(28)])
    assert not any(run_checks(build(rows)).values())


def test_checks_catch_a_broken_table():
    db = build(FULL + prices("A", [10, None, 12, 13, 14]))
    db.execute("DELETE FROM gold_prices_filled WHERE ticker = 'A' AND trade_date = '2026-12-03'")
    db.execute("UPDATE gold_prices_filled SET close = NULL WHERE ticker = 'A' AND trade_date = '2026-12-02'")
    db.execute("INSERT INTO gold_prices_filled SELECT * FROM gold_prices_filled WHERE ticker = 'A' AND trade_date = '2026-12-05'")
    assert run_checks(db) == {"no_duplicates": 1, "no_empty_close": 1, "real_days_kept": 1}
