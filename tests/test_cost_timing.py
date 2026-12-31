"""Point-in-time fee checks using fixed synthetic prices."""

from math import sqrt
from statistics import median, stdev

import numpy as np
import pandas as pd
import pytest

from src.diagnostics.experiment_05_costs import (
    backtest_with_dynamic_costs,
    dynamic_cost_model,
)


def prices(shock=0.07, extra=0):
    returns = [0] + [0.01, -0.01] * 8 + [shock, -0.01] + [0.20, -0.20] * extra
    return pd.DataFrame(
        {"A": 100 * np.cumprod(1 + np.array(returns))},
        index=pd.bdate_range("2024-01-02", periods=len(returns)),
    )


def test_shock_enters_only_after_settlement():
    normal = dynamic_cost_model(prices(0.01), vol_lookback=10)
    shock = dynamic_cost_model(prices(), vol_lookback=10)
    pd.testing.assert_series_equal(normal.iloc[:18], shock.iloc[:18])
    # The last ten known returns in percentage points are five -1s,
    # four +1s and one +7. The earlier windows each have five of each sign.
    ratio = sqrt((9 + 7**2 - 6**2 / 10) / 10)
    assert shock.iloc[17] * 10000 == pytest.approx(5)
    assert shock.iloc[18] * 10000 == pytest.approx(5 * (1 + 2 * (ratio - 1)))
    assert normal.iloc[18] * 10000 == pytest.approx(5)


def test_appending_volatile_tail_preserves_every_previous_rate():
    rates = dynamic_cost_model(prices(), vol_lookback=10)
    extended = dynamic_cost_model(prices(extra=30), vol_lookback=10)
    pd.testing.assert_series_equal(rates, extended.iloc[: len(rates)], check_exact=True)


def test_zero_median_and_warmup_use_base_rate():
    panel = prices(extra=10)
    panel.iloc[:32] = 100
    result = dynamic_cost_model(panel, base_cost=0.001, vol_lookback=10)
    assert result.eq(0.001).all()


@pytest.mark.parametrize("order", [[1, 0], [0, 0]])
def test_ambiguous_observation_order_is_rejected(order):
    with pytest.raises(ValueError, match="increasing and unique"):
        dynamic_cost_model(prices().iloc[order])


def test_entry_and_exit_debit_only_known_fees():
    # The backtest uses a 21-day window. Fewer than 21 returns have settled.
    moves = [0.01, -0.01] * 8 + [0.07]
    vols = [stdev(moves[:i]) for i in range(10, 18)]
    entry = 0.0005
    exit_fee = entry * (1 + 2 * (vols[-1] / median(vols) - 1))
    after_entry = 100 * (1 - entry) * 1.07
    for extra in (0, 30):
        panel = prices(extra=extra)
        signals = panel * 0
        signals.iloc[16] = 1
        out = backtest_with_dynamic_costs(panel, signals, rebalance_frequency="D")
        trade = out.iloc[17:19]
        assert trade.turnover.tolist() == pytest.approx([1, 1])
        assert trade.cost_paid.tolist() == pytest.approx([entry, exit_fee])
        assert trade.portfolio_value.tolist() == pytest.approx(
            [after_entry, after_entry * (1 - exit_fee)]
        )
