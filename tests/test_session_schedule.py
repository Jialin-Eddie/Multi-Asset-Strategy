"""Session boundaries and actual trades, without any market observations."""

import pandas as pd
import pytest

from src.backtest.engine import calculate_strategy_returns
from src.backtest.schedule import rebalance_dates_for
from src.diagnostics.experiment_05_costs import backtest_with_dynamic_costs
from src.risk.beta_hedge import apply_beta_hedge_overlay
from src.risk.overlay import apply_risk_overlay

# NYSE full closures only. Early closes remain in the index.
# https://ir.theice.com/press/news-details/2023/NYSE-Group-Announces-2024-2025-and-2026-Holiday-and-Early-Closings-Calendar/default.aspx
CLOSED = "01-01 01-15 02-19 03-29 05-27 06-19 07-04 09-02 11-28 12-25"


def sessions():
    holidays = pd.to_datetime(["2024-" + day for day in CLOSED.split()])
    return pd.bdate_range("2023-12-28", "2024-12-31").difference(holidays)


@pytest.mark.parametrize("freq,expected", [("W", 53), ("M", 12), ("D", 252)])
def test_calendar_year(freq, expected):
    index = sessions()
    dates = rebalance_dates_for(index, freq)
    dates = dates[dates.year == 2024]
    assert len(dates) == expected
    assert dates[0] == pd.Timestamp("2024-01-02")
    if freq == "M":
        assert list(dates.day) == [2, 1, 1, 1, 1, 3, 1, 1, 3, 1, 1, 2]
    if freq == "W":
        assert pd.Timestamp("2024-01-16") in dates
        assert dates[-1] == pd.Timestamp("2024-12-30")


@pytest.mark.parametrize(
    "engine",
    [
        calculate_strategy_returns,
        apply_risk_overlay,
        apply_beta_hedge_overlay,
        backtest_with_dynamic_costs,
    ],
)
@pytest.mark.parametrize("freq", ["M", "W"])
def test_boundary_order_uses_previous_signal(engine, freq):
    # September 1 was a Sunday. September 2 was Labor Day.
    index = pd.to_datetime(
        ["2024-08-28", "2024-08-29", "2024-08-30", "2024-09-03", "2024-09-04"]
    )
    prices = pd.DataFrame({"SPY": 100.0, "B": [100, 100, 100, 110, 110]}, index=index)
    signals = pd.DataFrame({"SPY": [1, 0, 0, 1, 1], "B": [0, 1, 1, 0, 0]}, index=index)
    result = engine(prices, signals, rebalance_frequency=freq)
    assert result.turnover.tolist() == [0, 1, 0, 2, 0]
    assert result.returns.iloc[3] == pytest.approx((1 - 2 * 0.0005) * 1.1 - 1)


def test_year_week_timezone_and_truncated_history():
    idx = pd.DatetimeIndex(
        ["2020-12-31 16:00", "2021-01-01 16:00", "2021-01-04 16:00"],
        tz="America/New_York",
    )
    assert rebalance_dates_for(idx, "W").equals(idx[[0, 2]])
    assert rebalance_dates_for(idx, "M").equals(idx[[0, 1]])
    for freq in ("W", "M"):
        first = rebalance_dates_for(idx[:2], freq)
        assert first.equals(rebalance_dates_for(idx, freq).intersection(idx[:2]))


def test_reject_bad_dates():
    idx = sessions()[:4]
    for bad in (idx[::-1], idx.insert(1, idx[0]), idx.insert(1, pd.NaT)):
        with pytest.raises(ValueError):
            rebalance_dates_for(bad, "W")


@pytest.mark.parametrize("freq", ["W", "M", "D"])
def test_full_year_trade_dates(freq):
    index = sessions()
    # Each date has a distinct, nonempty basket. With flat prices, positive
    # turnover identifies scheduled trades, independent of returns or fees.
    signals = pd.DataFrame(
        [[(i >> bit) & 1 for bit in range(8)] for i in range(1, len(index) + 1)],
        index=index,
        columns=["SPY", *list("ABCDEFG")],
    )
    prices = signals * 0.0 + 100.0

    def key(day):
        if freq == "W":
            return day.isocalendar()[:2]
        if freq == "M":
            return day.year, day.month
        return day

    expected = [
        d for prev, d in zip(index, index[1:]) if d.year == 2024 and key(d) != key(prev)
    ]
    for engine in (
        calculate_strategy_returns,
        apply_risk_overlay,
        apply_beta_hedge_overlay,
        backtest_with_dynamic_costs,
    ):
        result = engine(prices, signals, rebalance_frequency=freq)
        actual = index[(index.year == 2024) & result.turnover.gt(0)].tolist()
        assert actual == expected, (engine.__name__, freq, len(actual))
