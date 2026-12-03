from datetime import date

from tradecal import (add_trading_days, easter, holidays, is_trading_day,
                      next_trading_day, prev_trading_day, trading_days)


def test_easter_known_years():
    assert easter(2024) == date(2024, 3, 31)
    assert easter(2026) == date(2026, 4, 5)


def test_2024_nyse_holidays():
    assert list(holidays(2024)) == [
        date(2024, 1, 1), date(2024, 1, 15), date(2024, 2, 19), date(2024, 3, 29),
        date(2024, 5, 27), date(2024, 6, 19), date(2024, 7, 4), date(2024, 9, 2),
        date(2024, 11, 28), date(2024, 12, 25)]


def test_2024_has_252_trading_days():
    assert len(trading_days(date(2024, 1, 1), date(2024, 12, 31))) == 252


def test_observed_rules():
    assert date(2021, 7, 5) in holidays(2021)      # July 4 on Sunday -> Monday
    assert date(2021, 12, 24) in holidays(2021)    # Christmas on Saturday -> Friday
    assert is_trading_day(date(2021, 12, 31))      # New Year's on Sat is NOT moved back
    assert date(2022, 6, 20) in holidays(2022)     # Juneteenth on Sunday -> Monday
    assert "Juneteenth" not in holidays(2021).values()  # market holiday starts 2022


def test_thanksgiving_2026_and_weekends():
    assert not is_trading_day(date(2026, 11, 26))
    assert is_trading_day(date(2026, 11, 27))
    assert not is_trading_day(date(2026, 11, 28))  # Saturday


def test_next_prev_and_settlement():
    assert next_trading_day(date(2026, 11, 25)) == date(2026, 11, 27)   # skips Thanksgiving
    assert prev_trading_day(date(2026, 11, 30)) == date(2026, 11, 27)   # skips weekend
    assert add_trading_days(date(2024, 3, 28), 1) == date(2024, 4, 1)  # Good Friday + weekend
    assert add_trading_days(date(2024, 4, 1), -1) == date(2024, 3, 28)
    assert add_trading_days(date(2024, 4, 1), 0) == date(2024, 4, 1)
