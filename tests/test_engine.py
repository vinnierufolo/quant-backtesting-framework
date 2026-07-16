"""Sanity tests for the engine.

The most important test here is execution timing: a signal produced on bar t
must fill at the open of bar t+1, never on bar t itself. If that ever breaks,
every backtest in this repo is silently contaminated with look-ahead bias.
"""

import numpy as np
import pandas as pd

from engine.backtester import Backtester
from engine.metrics import max_drawdown
from strategies.base import BuyAndHold, Strategy


def make_data(opens, closes):
    idx = pd.bdate_range("2024-01-01", periods=len(closes))
    opens = np.asarray(opens, dtype=float)
    closes = np.asarray(closes, dtype=float)
    return pd.DataFrame(
        {"Open": opens,
         "High": np.maximum(opens, closes) * 1.01,
         "Low": np.minimum(opens, closes) * 0.99,
         "Close": closes},
        index=idx,
    )


class OneShot(Strategy):
    """Signals long from a fixed bar index onwards (for timing tests)."""

    name = "one_shot"

    def __init__(self, from_i: int) -> None:
        self.from_i = from_i

    def generate_signals(self, data: pd.DataFrame) -> pd.Series:
        sig = pd.Series(0.0, index=data.index)
        sig.iloc[self.from_i:] = 1.0
        return sig


def test_execution_is_next_bar_open():
    data = make_data(opens=[100, 110, 120, 130, 140],
                     closes=[105, 115, 125, 135, 145])
    result = Backtester(initial_capital=1_000).run(data, OneShot(from_i=1))

    # First long signal appears on bar 1 -> fill must be bar 2's open (120).
    assert result.trades.iloc[0]["entry_price"] == 120
    # Flat through bars 0-1, long from bar 2.
    assert result.positions.iloc[1] == 0
    assert result.positions.iloc[2] == 1


def test_buy_and_hold_matches_price_return():
    data = make_data(opens=[100, 102, 104, 106, 108],
                     closes=[101, 103, 105, 107, 109])
    result = Backtester(initial_capital=1_000).run(data, BuyAndHold())

    # BuyAndHold signals from bar 0 -> entry at bar 1's open; zero fees, so
    # final equity is exactly capital * close[-1] / open[1].
    expected = 1_000 * data["Close"].iloc[-1] / data["Open"].iloc[1]
    assert abs(result.equity_curve.iloc[-1] - expected) < 1e-9


def test_max_drawdown_known_series():
    equity = pd.Series([100.0, 120.0, 90.0, 110.0, 80.0])
    # Peak 120 -> trough 80: 80/120 - 1 = -33.33%.
    assert np.isclose(max_drawdown(equity), 80 / 120 - 1)


def test_commission_reduces_equity():
    data = make_data(opens=[100, 102, 104, 106, 108],
                     closes=[101, 103, 105, 107, 109])
    free = Backtester(initial_capital=1_000, commission_bps=0)
    costly = Backtester(initial_capital=1_000, commission_bps=50)
    eq_free = free.run(data, BuyAndHold()).equity_curve.iloc[-1]
    eq_costly = costly.run(data, BuyAndHold()).equity_curve.iloc[-1]
    assert eq_costly < eq_free
