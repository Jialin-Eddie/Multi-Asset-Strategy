"""Reconcile each return path to a two-asset cash ledger."""

from functools import partial

import pandas as pd
import pytest

from src.backtest.engine import calculate_strategy_returns
from src.diagnostics.experiment_05_costs import backtest_with_dynamic_costs
from src.risk.beta_hedge import apply_beta_hedge_overlay
from src.risk.overlay import apply_risk_overlay

PATHS = [
    pytest.param(
        partial(calculate_strategy_returns, transaction_cost=0.01), id="plain"
    ),
    pytest.param(partial(apply_risk_overlay, transaction_cost=0.01), id="risk"),
    pytest.param(
        partial(apply_beta_hedge_overlay, transaction_cost=0.01, hedge_ratio=0),
        id="beta",
    ),
    pytest.param(
        partial(backtest_with_dynamic_costs, base_cost=0.01, vol_multiplier=0),
        id="cost",
    ),
]


def ledger(run, frequency):
    # Allow the diagnostic's volatility estimate to warm up while in cash.
    dates = pd.bdate_range("2024-01-15", "2024-02-02")
    prices = pd.DataFrame(100.0, index=dates, columns=["SPY", "B"])
    prices.loc["2024-02-01":, "SPY"] = [120, 132]
    signals = pd.DataFrame(0, index=dates, columns=prices.columns)
    signals.loc["2024-01-31":] = 1
    return run(prices, signals, rebalance_frequency=frequency).tail(3)


@pytest.mark.parametrize("run", PATHS)
def test_daily_rebalance_charges_for_drift(run):
    result = ledger(run, "D")
    # Entry costs 1. Holdings of 49.50 each settle at 59.40 and 49.50.
    # Restoring equal weights requires trading 4.95 in each direction.
    turnover = 9.90 / 108.90
    assert result.turnover.tolist() == pytest.approx([0, 1, turnover])
    expected = [100, 108.90, (108.90 - 0.099) * 1.05]
    assert result.portfolio_value.tolist() == pytest.approx(expected)


@pytest.mark.parametrize("run", PATHS)
def test_monthly_hold_preserves_units_after_rebalance(run):
    result = ledger(run, "M")
    # Neither asset trades again. The winner gains another 10% on 59.40.
    assert result.turnover.tolist() == pytest.approx([0, 1, 0])
    assert result.portfolio_value.tolist() == pytest.approx(
        [100, 108.90, 65.34 + 49.50]
    )
