"""A benchmark-only move cannot change the basket that earned today's return."""

import pandas as pd
import pytest

from src.risk.beta_hedge import apply_beta_hedge_overlay


def simulate(last_market_move, hedge_ratio):
    # Three completed returns imply beta(A)=2 and beta(B)=0.
    returns = pd.DataFrame(
        {
            "SPY": [0, 0.01, -0.01, 0.01, last_market_move, 0.01],
            "A": [0, 0.02, -0.02, 0.02, 0.06, 0.02],
            "B": [0, 0, 0, 0, -0.03, 0],
        },
        index=pd.bdate_range("2024-01-02", periods=6),
    )
    prices = 100 * (1 + returns).cumprod()
    signals = pd.DataFrame({"SPY": 0, "A": 1, "B": 1}, index=prices.index)
    return apply_beta_hedge_overlay(
        prices,
        signals,
        beta_lookback=3,
        hedge_ratio=hedge_ratio,
        transaction_cost=0,
        rebalance_frequency="D",
    )


def test_market_return_only_matters_after_settlement():
    rally, selloff = (simulate(s, 1) for s in (0.1, -0.1))
    pd.testing.assert_frame_equal(rally.iloc[:5], selloff.iloc[:5])
    # With only three past returns, the hedge assigns all capital to B.
    assert rally.returns.iloc[4] == pytest.approx(-0.03)
    # From equal 50/50 holdings, A falls to 49 (NAV 99), then after
    # rebalancing rises to 51 (NAV 101). Switching to B trades both legs.
    assert rally.turnover.iloc[3] == pytest.approx(1 / 99)
    assert rally.turnover.iloc[4] == pytest.approx(102 / 101)
    # The now-observed benchmark move matters on the next rebalance.
    assert rally.returns.iloc[5] != pytest.approx(selloff.returns.iloc[5])


def test_disabled_hedge_remains_equal_weight():
    rally, selloff = (simulate(s, 0) for s in (0.1, -0.1))
    pd.testing.assert_frame_equal(rally, selloff)
    assert rally.returns.iloc[4] == pytest.approx(0.015)
