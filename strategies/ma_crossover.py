"""Moving-average crossover: the classic trend-following baseline."""

from __future__ import annotations

import pandas as pd

from .base import Strategy


class MovingAverageCrossover(Strategy):
    """Long when the fast SMA is above the slow SMA, flat otherwise.

    Parameters
    ----------
    fast, slow : int
        Lookback windows in bars. ``fast`` must be strictly smaller than
        ``slow``.
    """

    def __init__(self, fast: int = 20, slow: int = 50) -> None:
        if fast >= slow:
            raise ValueError("fast window must be smaller than slow window")
        self.fast = fast
        self.slow = slow
        self.name = f"ma_crossover_{fast}_{slow}"

    def generate_signals(self, data: pd.DataFrame) -> pd.Series:
        close = data["Close"]
        fast_ma = close.rolling(self.fast).mean()
        slow_ma = close.rolling(self.slow).mean()

        signal = (fast_ma > slow_ma).astype(float)
        signal[slow_ma.isna()] = 0.0  # stay flat during the warm-up period
        return signal
