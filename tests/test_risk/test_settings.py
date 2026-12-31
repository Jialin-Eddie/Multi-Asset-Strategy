"""Public settings contract and fee arithmetic on a synthetic flat market."""
import pandas as pd
import pytest

from src.core.settings import BacktestSettings
from src.risk.beta_hedge import apply_beta_hedge_overlay


@pytest.mark.parametrize("frequency", ["D", "W", "M"])
def test_valid_frequencies_with_zero_cost(frequency):
    BacktestSettings(rebalance_frequency=frequency, transaction_cost=0.0).validate()


@pytest.mark.parametrize(("field", "value"), [
    ("initial_capital", 0),
    ("initial_capital", float("inf")),
    ("initial_capital", True),
    ("transaction_cost", -0.01),
    ("transaction_cost", 1.0),
    ("transaction_cost", float("nan")),
    ("transaction_cost", "0.05"),
    ("rebalance_frequency", "Q"),
    ("position_size", "unknown"),
])
def test_invalid_input(field, value):
    with pytest.raises(ValueError, match=field):
        BacktestSettings(**{field: value}).validate()


def test_settings_override_scalar_arguments():
    dates = pd.bdate_range("2000-01-03", periods=3)
    prices = pd.DataFrame(100.0, index=dates, columns=["SPY", "ETF"])
    signals = pd.DataFrame({"SPY": 0, "ETF": [1, 0, 0]}, index=dates)
    result = apply_beta_hedge_overlay(
        prices, signals, hedge_ratio=0, initial_capital=50, transaction_cost=0,
        rebalance_frequency="M",
        settings=BacktestSettings(initial_capital=200, transaction_cost=0.01,
                                  rebalance_frequency="D"),
    )
    # One entry and one exit, each costing 1% of the previous balance.
    assert result.turnover.tolist() == [0.0, 1.0, 1.0]
    assert result.portfolio_value.tolist() == pytest.approx([200, 198, 196.02])
