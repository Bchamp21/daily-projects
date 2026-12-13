import io
import itertools
from pathlib import Path

import pytest

from movers import Row, Stats, TopK, daily_returns, main, read_rows, top_movers

DATA = Path(__file__).resolve().parents[1] / "data" / "prices.csv"


def csv_lines(*rows):
    return io.StringIO("ticker,date,close\n" + "".join(r + "\n" for r in rows))


def test_topk_keeps_k_largest_and_sorts():
    t = TopK(3)
    for x in [5, 1, 9, 3, 7, 2]:
        t.push((x,))
    assert t.result() == [(9,), (7,), (5,)]
    assert len(t.heap) == 3


def test_topk_rejects_bad_k():
    with pytest.raises(ValueError):
        TopK(0)


def test_bad_rows_counted_and_skipped():
    st = Stats()
    rows = list(read_rows(csv_lines("AAPL,2026-12-01,10", "AAPL,2026-12-02,x",
                                    ",2026-12-02,5", "MSFT,2026-12-02,-1"), st))
    assert rows == [Row("AAPL", "2026-12-01", 10.0)]
    assert st.rows == 4 and st.bad == 3 and len(st.errors) == 3


def test_out_of_order_and_duplicates_ignored():
    st = Stats()
    rows = [Row("A", "2026-12-02", 10), Row("A", "2026-12-01", 99),
            Row("A", "2026-12-02", 50), Row("A", "2026-12-03", 11)]
    out = list(daily_returns(rows, st))
    assert st.out_of_order == 2
    assert out == [(pytest.approx(0.1), "A", "2026-12-03")]


def test_sample_file_top_movers():
    with DATA.open() as f:
        gain, lose, st = top_movers(f, k=2)
    assert [(t, d) for _, t, d in gain] == [("TSLA", "2026-12-04"), ("NVDA", "2026-12-02")]
    assert gain[0][0] == pytest.approx(0.1)
    assert [(t, d) for _, t, d in lose] == [("TSLA", "2026-12-02"), ("NVDA", "2026-12-03")]
    assert st.bad == 1 and st.out_of_order == 1


def test_streams_one_million_rows_with_bounded_heap():
    def gen():  # 1M rows, never built as a list
        yield "ticker,date,close\n"
        for i in range(1_000_000):
            yield f"T{i % 5},{i // 5:010d},{100 + (i * 7919) % 50}\n"
    gain, lose, st = top_movers(gen(), k=3)
    assert st.rows == 1_000_000 and st.bad == 0
    assert len(gain) == 3 and len(lose) == 3
    assert gain[0][0] >= gain[1][0] >= gain[2][0]


def test_read_rows_is_lazy():
    calls = itertools.count()

    def lines():
        yield "ticker,date,close\n"
        while True:  # infinite source: only lazy code can finish
            next(calls)
            yield "A,2026-12-01,1\n"
    first = next(read_rows(lines(), Stats()))
    assert first.ticker == "A"
    assert next(calls) < 5


def test_cli_exit_codes(capsys):
    assert main([str(DATA), "--top", "1"]) == 0
    out = capsys.readouterr().out
    assert "TSLA" in out and "bad=1" in out
    assert main([str(DATA), "--max-bad-pct", "1"]) == 1
