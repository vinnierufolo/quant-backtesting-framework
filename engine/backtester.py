"""Event-driven daily backtester.

Execution model
---------------
* A strategy outputs a *target* position for each bar t using information up
  to and including t's close.
* The backtester acts on that target at the **open of bar t+1**. This one-bar
  delay is deliberate: it makes look-ahead bias structurally impossible, at
  the cost of slightly pessimistic fills versus trading "on the close".
* The portfolio is marked to market at every close:
  ``equity = cash + units * close``.
* Sizing: the full current equity goes into each position, and fractional
  units are allowed (a simplification; realistic for FX/crypto, approximate
  for stocks).
* An optional commission, in basis points of traded notional, is charged on
  every execution. Default is zero so headline results isolate the signal.
* Shorting is off by default (``allow_short=False``); when enabled, short
  proceeds are credited to cash and no borrow costs or margin requirements
  are modelled.
"""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np
import pandas as pd

from .metrics import summarise
from strategies.base import Strategy

TRADE_COLUMNS = [
    "entry_date", "exit_date", "side", "units", "entry_price", "exit_price",
    "pnl", "trade_return", "exit_reason",
]


@dataclass
class BacktestResult:
    """Everything produced by one backtest run."""

    strategy_name: str
    ticker: str
    initial_capital: float
    equity_curve: pd.Series      # marked-to-market at each close
    positions: pd.Series         # -1/0/1 exposure held during each bar
    trades: pd.DataFrame         # round-trip trade log

    def summary(self) -> dict:
        stats = summarise(self.equity_curve, self.trades)
        return {"ticker": self.ticker, "strategy": self.strategy_name,
                **stats}


class Backtester:
    """Runs a Strategy over one instrument's daily OHLCV data."""

    def __init__(self, initial_capital: float = 10_000.0,
                 commission_bps: float = 0.0,
                 allow_short: bool = False) -> None:
        if initial_capital <= 0:
            raise ValueError("initial_capital must be positive")
        self.initial_capital = float(initial_capital)
        self.fee = float(commission_bps) / 10_000.0
        self.allow_short = allow_short

    def run(self, data: pd.DataFrame, strategy: Strategy,
            ticker: str = "") -> BacktestResult:
        for col in ("Open", "Close"):
            if col not in data.columns:
                raise ValueError(f"data must contain an '{col}' column")

        data = data.sort_index().dropna(subset=["Open", "Close"])
        index = data.index
        n = len(index)
        if n < 2:
            raise ValueError("need at least two bars of data")

        # --- Signals ------------------------------------------------------
        signals = (strategy.generate_signals(data)
                   .reindex(index).astype(float).fillna(0.0))
        if not self.allow_short:
            signals = signals.clip(lower=0.0)
        sig = np.sign(signals.to_numpy())  # discretise to {-1, 0, 1}

        opens = data["Open"].to_numpy(dtype=float)
        closes = data["Close"].to_numpy(dtype=float)

        # --- Event loop ----------------------------------------------------
        cash = self.initial_capital
        units = 0.0
        equity = np.empty(n)
        held = np.empty(n)
        trades: list[dict] = []
        open_trade: dict | None = None

        for i in range(n):
            # Target decided on the *previous* bar's close; nothing can be
            # known before the first bar, so day 0 is always flat.
            target = sig[i - 1] if i > 0 else 0.0
            side = float(np.sign(units))

            if target != side:
                px = opens[i]

                # 1) Flatten any existing position.
                if units != 0.0:
                    notional = units * px
                    cost = abs(notional) * self.fee
                    cash += notional - cost
                    pnl = (units * (px - open_trade["entry_price"])
                           - open_trade["entry_cost"] - cost)
                    trades.append({
                        "entry_date": open_trade["entry_date"],
                        "exit_date": index[i],
                        "side": open_trade["side"],
                        "units": units,
                        "entry_price": open_trade["entry_price"],
                        "exit_price": px,
                        "pnl": pnl,
                        "trade_return": pnl / (abs(units)
                                               * open_trade["entry_price"]),
                        "exit_reason": "signal",
                    })
                    units = 0.0
                    open_trade = None

                # 2) Open the new position with all available equity.
                if target != 0.0:
                    new_units = target * cash / px
                    notional = new_units * px          # = target * cash
                    cost = abs(notional) * self.fee
                    cash -= notional + cost
                    units = new_units
                    open_trade = {
                        "entry_date": index[i],
                        "entry_price": px,
                        "side": "long" if target > 0 else "short",
                        "entry_cost": cost,
                    }

            equity[i] = cash + units * closes[i]
            held[i] = float(np.sign(units))

        # A position still open at the end is marked at the final close for
        # the trade log (equity already reflects this; no exit fee charged).
        if open_trade is not None:
            px = closes[-1]
            pnl = (units * (px - open_trade["entry_price"])
                   - open_trade["entry_cost"])
            trades.append({
                "entry_date": open_trade["entry_date"],
                "exit_date": index[-1],
                "side": open_trade["side"],
                "units": units,
                "entry_price": open_trade["entry_price"],
                "exit_price": px,
                "pnl": pnl,
                "trade_return": pnl / (abs(units)
                                       * open_trade["entry_price"]),
                "exit_reason": "end_of_data",
            })

        return BacktestResult(
            strategy_name=strategy.name,
            ticker=ticker,
            initial_capital=self.initial_capital,
            equity_curve=pd.Series(equity, index=index, name="equity"),
            positions=pd.Series(held, index=index, name="position"),
            trades=pd.DataFrame(trades, columns=TRADE_COLUMNS),
        )
