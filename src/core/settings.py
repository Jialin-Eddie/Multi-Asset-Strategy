"""Validated inputs shared by callers of the beta hedge overlay."""
from dataclasses import dataclass
from math import isfinite
from numbers import Real


@dataclass(frozen=True)
class BacktestSettings:
    """Capital, cost per unit of turnover and the overlay's supported allocation."""

    initial_capital: float = 100.0
    transaction_cost: float = 0.0005
    rebalance_frequency: str = "M"
    position_size: str = "equal_weight"

    def validate(self) -> None:
        """Reject invalid values before the overlay enters its trading loop."""
        for name in ("initial_capital", "transaction_cost"):
            value = getattr(self, name)
            if isinstance(value, bool) or not isinstance(value, Real) or not isfinite(value):
                raise ValueError(f"{name} must be a finite number")
        if self.initial_capital <= 0:
            raise ValueError("initial_capital must be positive")
        if not 0 <= self.transaction_cost < 1:
            raise ValueError("transaction_cost must be a fraction in [0, 1)")
        if self.rebalance_frequency not in ("D", "W", "M"):
            raise ValueError("rebalance_frequency must be D, W or M")
        if self.position_size != "equal_weight":
            raise ValueError("position_size must be equal_weight for the beta overlay")
