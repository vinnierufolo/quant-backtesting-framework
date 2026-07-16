"""Strategy interface.

Contract
--------
``generate_signals(data)`` must return a ``pd.Series`` of *target positions*
aligned to ``data.index``:

* ``1``  -> long
* ``0``  -> flat
* ``-1`` -> short (only acted on if the backtester allows shorting)

The signal at timestamp *t* may only use information available up to and
including the **close of bar t**. The backtester then executes any position
change at the **open of bar t+1**. This one-bar delay between decision and
execution is what keeps the framework free of look-ahead bias -- a strategy
physically cannot trade on a price it has not yet observed.

Values are discretised by sign inside the engine (any positive value means
fully long). Partial position sizing is a stretch goal.
"""

from __future__ import annotations

from abc import ABC, abstractmethod

import pandas as pd


class Strategy(ABC):
    """Base class every strategy must implement."""

    name: str = "strategy"

    @abstractmethod
    def generate_signals(self, data: pd.DataFrame) -> pd.Series:
        """Return target positions ({-1, 0, 1}) indexed like ``data``."""

    def __repr__(self) -> str:  # pragma: no cover - cosmetic
        return self.name


class BuyAndHold(Strategy):
    """Always long.

    Used as the benchmark, and deliberately run through the *same* engine as
    every other strategy so it faces identical execution timing, sizing and
    costs -- an apples-to-apples comparison.
    """

    name = "buy_and_hold"

    def generate_signals(self, data: pd.DataFrame) -> pd.Series:
        return pd.Series(1.0, index=data.index)
