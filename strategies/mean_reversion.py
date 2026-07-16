"""Mean reversion to a Bollinger band.

Enter long when price closes below the lower band (mean - k standard
deviations); exit when price closes back above the rolling mean. The position
is *stateful* -- we hold between entry and exit -- which is expressed
vectorised via forward-fill rather than a Python loop.
"""

from __future__ import annotations

import numpy as np
import pandas as pd

from .base import Strategy


class MeanReversion(Strategy):
    """Bollinger-band mean reversion (long-only).

    Parameters
    ----------
    window : int
        Lookback for the rolling mean and standard deviation.
    num_std : float
        How many standard deviations below the mean the entry band sits.
    """

    def __init__(self, window: int = 20, num_std: float = 2.0) -> None:
        self.window = window
        self.num_std = num_std
        self.name = f"mean_reversion_{window}_{num_std:g}"

    def generate_signals(self, data: pd.DataFrame) -> pd.Series:
        close = data["Close"]
        mean = close.rolling(self.window).mean()
        std = close.rolling(self.window).std(ddof=0)
        lower = mean - self.num_std * std

        position = pd.Series(np.nan, index=close.index)
        position[close < lower] = 1.0   # entry: oversold vs the band
        position[close > mean] = 0.0    # exit: reverted to the mean
        position = position.ffill().fillna(0.0)
        position[mean.isna()] = 0.0     # flat during warm-up
        return position
