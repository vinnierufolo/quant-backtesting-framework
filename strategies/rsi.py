"""RSI oversold-bounce strategy using Wilder's smoothing."""

from __future__ import annotations

import numpy as np
import pandas as pd

from .base import Strategy


def wilder_rsi(close: pd.Series, period: int = 14) -> pd.Series:
    """Relative Strength Index with Wilder's exponential smoothing."""
    delta = close.diff()
    gain = delta.clip(lower=0.0)
    loss = (-delta).clip(lower=0.0)

    # Wilder smoothing is an EMA with alpha = 1/period.
    avg_gain = gain.ewm(alpha=1.0 / period, min_periods=period,
                        adjust=False).mean()
    avg_loss = loss.ewm(alpha=1.0 / period, min_periods=period,
                        adjust=False).mean()

    rs = avg_gain / avg_loss.where(avg_loss > 0)
    rsi = 100.0 - 100.0 / (1.0 + rs)
    rsi = rsi.where(avg_loss > 0, 100.0)          # pure gains -> RSI = 100
    rsi[avg_gain.isna() | avg_loss.isna()] = np.nan  # warm-up stays undefined
    return rsi


class RSIStrategy(Strategy):
    """Long when RSI drops below ``oversold``; exit once it recovers.

    Parameters
    ----------
    period : int
        RSI lookback.
    oversold : float
        Entry threshold (classically 30).
    exit_level : float
        Exit threshold; set above 50 so winners are given room to run.
    """

    def __init__(self, period: int = 14, oversold: float = 30.0,
                 exit_level: float = 55.0) -> None:
        if oversold >= exit_level:
            raise ValueError("oversold must be below exit_level")
        self.period = period
        self.oversold = oversold
        self.exit_level = exit_level
        self.name = f"rsi_{period}_{oversold:g}_{exit_level:g}"

    def generate_signals(self, data: pd.DataFrame) -> pd.Series:
        rsi = wilder_rsi(data["Close"], self.period)

        position = pd.Series(np.nan, index=data.index)
        position[rsi < self.oversold] = 1.0
        position[rsi > self.exit_level] = 0.0
        position = position.ffill().fillna(0.0)
        position[rsi.isna()] = 0.0
        return position
