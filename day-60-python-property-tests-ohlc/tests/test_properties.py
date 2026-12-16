"""Property-based tests: Hypothesis invents hundreds of inputs and checks rules that must ALWAYS hold."""
from datetime import date, timedelta

from hypothesis import given, settings, strategies as st

from ohlc import Bar, to_weekly
from ohlc.resample import to_weekly_naive, week_key

START = date(2026, 12, 1)


@st.composite
def bars(draw):
    """One valid daily bar: build low/high around open/close so the bar is always legal."""
    o = draw(st.floats(1, 1000, allow_nan=False))
    c = draw(st.floats(1, 1000, allow_nan=False))
    low = min(o, c) - draw(st.floats(0, 5))
    high = max(o, c) + draw(st.floats(0, 5))
    return Bar(draw(st.sampled_from(["AAPL", "MSFT"])), START + timedelta(days=draw(st.integers(0, 60))),
               o, high, low, c, draw(st.integers(0, 10_000)))


def unique_days(bs):
    """Keep one bar per (ticker, day) so volume totals are well defined."""
    return list({(b.ticker, b.day): b for b in bs}.values())


@given(st.lists(bars(), max_size=40))
def test_every_weekly_bar_is_valid(bs):
    for w in to_weekly(bs):  # Bar() itself re-checks low <= open/close <= high
        assert w.low <= w.open <= w.high and w.low <= w.close <= w.high


@given(st.lists(bars(), max_size=40).map(unique_days))
def test_volume_is_conserved(bs):
    assert sum(b.volume for b in to_weekly(bs)) == sum(b.volume for b in bs)


@given(st.lists(bars(), max_size=40).map(unique_days))
def test_one_bar_per_ticker_week(bs):
    assert len(to_weekly(bs)) == len({(b.ticker, week_key(b.day)) for b in bs})


@given(st.lists(bars(), max_size=40).map(unique_days), st.randoms())
def test_input_order_does_not_matter(bs, rnd):
    shuffled = bs[:]
    rnd.shuffle(shuffled)
    assert to_weekly(shuffled) == to_weekly(bs)


@settings(max_examples=300)
@given(st.lists(bars(), min_size=2, max_size=10).map(unique_days), st.randoms())
def _naive_order_property(bs, rnd):
    shuffled = bs[:]
    rnd.shuffle(shuffled)
    assert to_weekly_naive(shuffled) == to_weekly_naive(bs)


def test_hypothesis_catches_the_naive_bug():
    """The file-order draft passes hand-written tests but fails the shuffle property."""
    try:
        _naive_order_property()
    except AssertionError:
        return
    raise AssertionError("expected Hypothesis to find an order-dependent case")
