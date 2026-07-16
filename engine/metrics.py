"""Performance metrics for equity curves and trade logs.

All ratio metrics are annualised. The annualisation factor is inferred from
the equity curve's calendar: if the index contains weekend timestamps the
instrument trades every day (crypto -> 365 periods/year), otherwise standard
equity/FX trading days are assumed (252). Under an i.i.d. returns assumption
variance scales linearly with time, so volatility -- and therefore Sharpe --
scales with the square root of the number of periods.
"""

from __future__ import annotations

import numpy as np
import pandas as pd


def infer_periods_per_year(index: pd.DatetimeIndex) -> int:
    """365 if the series includes weekends (crypto), else 252."""
    if (index.dayofweek >= 5).any():
        return 365
    return 252


def to_returns(equity: pd.Series) -> pd.Series:
    return equity.pct_change().dropna()


def annualised_return(equity: pd.Series, periods_per_year: int) -> float:
    """Compound annual growth rate implied by the equity curve."""
    n = len(equity) - 1
    if n <= 0 or equity.iloc[0] <= 0:
        return float("nan")
    total = equity.iloc[-1] / equity.iloc[0]
    return float(total ** (periods_per_year / n) - 1.0)


def annualised_vol(returns: pd.Series, periods_per_year: int) -> float:
    if len(returns) < 2:
        return float("nan")
    return float(returns.std(ddof=1) * np.sqrt(periods_per_year))


def sharpe_ratio(returns: pd.Series, periods_per_year: int,
                 risk_free: float = 0.0) -> float:
    """Annualised Sharpe: mean excess return over volatility, scaled sqrt(N)."""
    if len(returns) < 2:
        return float("nan")
    excess = returns - risk_free / periods_per_year
    sd = excess.std(ddof=1)
    if sd == 0 or np.isnan(sd):
        return float("nan")
    return float(excess.mean() / sd * np.sqrt(periods_per_year))


def sortino_ratio(returns: pd.Series, periods_per_year: int,
                  target: float = 0.0) -> float:
    """Like Sharpe but penalises only downside deviation below ``target``."""
    if len(returns) < 2:
        return float("nan")
    downside = np.sqrt(np.mean(np.square(np.minimum(returns - target, 0.0))))
    if downside == 0:
        return float("nan")
    return float((returns.mean() - target) / downside
                 * np.sqrt(periods_per_year))


def drawdown_series(equity: pd.Series) -> pd.Series:
    """Percentage decline from the running peak at each point in time."""
    return equity / equity.cummax() - 1.0


def max_drawdown(equity: pd.Series) -> float:
    """Worst peak-to-trough decline over the whole sample (negative number)."""
    return float(drawdown_series(equity).min())


def trade_stats(trades: pd.DataFrame | None) -> dict:
    """Win rate, average PnL/return and holding period from a trade log."""
    if trades is None or len(trades) == 0:
        return {
            "n_trades": 0,
            "win_rate": float("nan"),
            "avg_trade_pnl": float("nan"),
            "avg_trade_return": float("nan"),
            "avg_holding_days": float("nan"),
        }
    holding = (pd.to_datetime(trades["exit_date"])
               - pd.to_datetime(trades["entry_date"])).dt.days
    return {
        "n_trades": int(len(trades)),
        "win_rate": float((trades["pnl"] > 0).mean()),
        "avg_trade_pnl": float(trades["pnl"].mean()),
        "avg_trade_return": float(trades["trade_return"].mean()),
        "avg_holding_days": float(holding.mean()),
    }


def summarise(equity: pd.Series, trades: pd.DataFrame | None = None) -> dict:
    """One-stop summary used for the results table."""
    ppy = infer_periods_per_year(equity.index)
    rets = to_returns(equity)
    out = {
        "final_equity": float(equity.iloc[-1]),
        "total_return": float(equity.iloc[-1] / equity.iloc[0] - 1.0),
        "cagr": annualised_return(equity, ppy),
        "ann_vol": annualised_vol(rets, ppy),
        "sharpe": sharpe_ratio(rets, ppy),
        "sortino": sortino_ratio(rets, ppy),
        "max_drawdown": max_drawdown(equity),
        "periods_per_year": ppy,
    }
    out.update(trade_stats(trades))
    return out
