"""Plots: strategy equity vs buy-and-hold benchmark, plus drawdown."""

from __future__ import annotations

import matplotlib

matplotlib.use("Agg")  # headless-safe backend

import matplotlib.pyplot as plt
from matplotlib.ticker import FuncFormatter

from .backtester import BacktestResult
from .metrics import drawdown_series, sharpe_ratio, to_returns, \
    infer_periods_per_year, max_drawdown


def plot_result(result: BacktestResult, benchmark: BacktestResult,
                out_path: str, synthetic: bool = False) -> None:
    """Save a two-panel figure: equity curves on top, drawdown below."""
    fig, (ax_eq, ax_dd) = plt.subplots(
        2, 1, figsize=(11, 7), sharex=True,
        gridspec_kw={"height_ratios": [3, 1]},
    )

    ax_eq.plot(result.equity_curve.index, result.equity_curve,
               label=result.strategy_name, lw=1.5)
    ax_eq.plot(benchmark.equity_curve.index, benchmark.equity_curve,
               label="buy & hold", lw=1.2, alpha=0.8)

    ppy = infer_periods_per_year(result.equity_curve.index)
    sr = sharpe_ratio(to_returns(result.equity_curve), ppy)
    mdd = max_drawdown(result.equity_curve)
    title = (f"{result.ticker} — {result.strategy_name}   "
             f"(Sharpe {sr:.2f}, MaxDD {mdd:.0%})")
    if synthetic:
        title += "   [SYNTHETIC DEMO DATA]"
    ax_eq.set_title(title)
    ax_eq.set_ylabel("Equity")
    ax_eq.legend(loc="upper left")
    ax_eq.grid(alpha=0.3)

    dd = drawdown_series(result.equity_curve)
    ax_dd.fill_between(dd.index, dd, 0.0, color="tab:red", alpha=0.4)
    ax_dd.set_ylabel("Drawdown")
    ax_dd.yaxis.set_major_formatter(FuncFormatter(lambda v, _: f"{v:.0%}"))
    ax_dd.grid(alpha=0.3)

    fig.tight_layout()
    fig.savefig(out_path, dpi=150)
    plt.close(fig)
