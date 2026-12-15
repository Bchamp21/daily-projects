from src.numbers import extract


def test_units_years_and_quarters():
    qs = extract("In Q3 2026 revenue was $85,777 million, margin 46.3%, up 50 bps, 228,000 staff.")
    got = {(q.raw, q.kind) for q in qs}
    assert got == {("$85,777 million", "amt"), ("46.3%", "pct"), ("50 bps", "pp"), ("228,000", "amt")}
    bps = next(q for q in qs if q.kind == "pp")
    assert abs(bps.value - 0.5) < 1e-12


def test_tolerance_follows_shown_digits():
    q = extract("$85.8 billion")[0]
    assert q.value == 85.8e9 and abs(q.tol - 0.05e9) < 1
