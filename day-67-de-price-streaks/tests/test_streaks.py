import random
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parents[1]))
from run_local import HERE, build, get_streaks, load_csv, run_checks


def prices(ticker, closes):
    return [(ticker, f"2026-12-{i:02d}", float(c), f"2026-12-{i:02d}T21:00:00Z") for i, c in enumerate(closes, 1)]


def shape(db, ticker="A"):
    return [(s["direction"], s["days"]) for s in get_streaks(db) if s["ticker"] == ticker]


def test_same_direction_twice_stays_two_streaks():
    # A plain GROUP BY direction would merge these into UP = 3.
    assert shape(build(prices("A", [10, 11, 12, 9, 10]))) == [("UP", 2), ("DOWN", 1), ("UP", 1)]


def test_flat_day_breaks_a_streak():
    assert shape(build(prices("A", [10, 11, 11, 12]))) == [("UP", 1), ("FLAT", 1), ("UP", 1)]


def test_first_day_has_no_streak():
    assert get_streaks(build(prices("A", [10]))) == []


def test_tickers_do_not_mix():
    db = build(prices("A", [10, 11, 12]) + prices("B", [10, 9, 8]))
    assert shape(db, "A") == [("UP", 2)]
    assert shape(db, "B") == [("DOWN", 2)]


def test_newest_duplicate_wins():
    rows = prices("A", [10, 11, 12]) + [("A", "2026-12-02", 9.0, "2026-12-02T23:00:00Z")]
    assert shape(build(rows)) == [("DOWN", 1), ("UP", 1)]


def test_pct_change_starts_from_close_before_streak():
    streaks = get_streaks(build(prices("A", [100, 110, 120, 90, 60])))
    assert [s["pct_change"] for s in streaks] == [20.0, -50.0]
    assert [s["is_current"] for s in streaks] == [0, 1]


def test_checks_pass_on_sample_and_random_prices():
    rng = random.Random(67)
    rows = load_csv(HERE / "data" / "prices.csv")
    for ticker in "ABCDE":
        rows += prices(ticker, [rng.randint(8, 12) for _ in range(28)])
    assert run_checks(build(rows)) == {"days_add_up": 0, "neighbors_differ": 0, "one_current": 0}


def test_checks_catch_a_broken_table():
    db = build(prices("A", [10, 11, 12, 9]))
    db.execute("DELETE FROM gold_price_streaks WHERE direction = 'DOWN'")
    checks = run_checks(db)
    assert checks["days_add_up"] == 1
    assert checks["one_current"] == 1
