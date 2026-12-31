"""Effective return dates for close-to-close portfolio simulations."""

import pandas as pd


def rebalance_dates_for(index: pd.DatetimeIndex, frequency: str) -> pd.DatetimeIndex:
    """Select the first supplied session per period, using exchange-local dates.

    Row zero supplies a signal but has no preceding close. Row one remains
    the initial allocation in all four callers. A period boundary on that
    row is a single event. A missing session is indistinguishable from a
    holiday here, so callers must check the completeness of their calendar.
    """
    if not isinstance(index, pd.DatetimeIndex):
        raise TypeError("Expected a DatetimeIndex of daily sessions")
    if (
        index.hasnans
        or not index.is_monotonic_increasing
        or not index.normalize().is_unique
    ):
        raise ValueError("Expected increasing dates with one row per session")
    if frequency == "D":
        return index
    if frequency not in ("W", "M"):
        raise ValueError("Expected D, W or M for the rebalance frequency")
    local = index.tz_localize(None) if index.tz is not None else index
    periods = local.to_period("W-SUN" if frequency == "W" else "M")
    return index[~periods.duplicated()]
