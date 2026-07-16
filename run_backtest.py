#!/usr/bin/env python3
"""Run backtests across instruments and strategies; write plots and a summary.

Examples
--------
Real data (downloads ~5 years of daily bars and caches to data/cache/):

    python run_backtest.py

Offline demo on synthetic data:

    python run_backtest.py --synthetic

Cost-sensitivity check (10 bps per side):

    python run_backtest.py --fee-bps 10
"""

from __future__ import annotations

import argparse
import os
from datetime import date, timedelta

import pandas as pd

from data.loader import load_prices, safe_ticker_name
from engine.backtester import Backtester
from engine.plotting import plot_result
from strategies import (BuyAndHold, MeanReversion, MovingAverageCrossover,
                        RSIStrategy)

DEFAULT_TICKERS = ["SPY", "QQQ", "AAPL", "BTC-USD", "GBPUSD=X"]

STRATEGY_FACTORIES = {
    "ma": lambda: MovingAverageCrossover(fast=20, slow=50),
    "meanrev": lambda: MeanReversion(window=20, num_std=2.0),
    "rsi": lambda: RSIStrategy(period=14, oversold=30, exit_level=55),
}

SUMMARY_COLUMNS = [
    "ticker", "strategy", "final_equity", "total_return", "cagr", "ann_vol",
    "sharpe", "sortino", "max_drawdown", "n_trades", "win_rate",
    "avg_trade_return",
]


def parse_args() -> argparse.Namespace:
    today = date.today()
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--tickers", nargs="+", default=DEFAULT_TICKERS)
    parser.add_argument("--start", default=str(today - timedelta(days=5 * 365)))
    parser.add_argument("--end", default=str(today))
    parser.add_argument("--strategies", nargs="+",
                        default=list(STRATEGY_FACTORIES),
                        choices=list(STRATEGY_FACTORIES))
    parser.add_argument("--capital", type=float, default=10_000.0)
    parser.add_argument("--fee-bps", type=float, default=0.0,
                        help="commission per execution, basis points of "
                             "traded notional (default 0)")
    parser.add_argument("--allow-short", action="store_true")
    parser.add_argument("--synthetic", action="store_true",
                        help="use generated data (offline demo/testing)")
    parser.add_argument("--refresh", action="store_true",
                        help="re-download data, ignoring the CSV cache")
    parser.add_argument("--cache-dir", default="data/cache")
    parser.add_argument("--out", default="results")
    return parser.parse_args()


# --- Formatting helpers -----------------------------------------------------

def _pct(x: float) -> str:
    return "—" if pd.isna(x) else f"{x * 100:.1f}%"


def _num(x: float, d: int = 2) -> str:
    return "—" if pd.isna(x) else f"{x:.{d}f}"


def format_summary(df: pd.DataFrame) -> pd.DataFrame:
    out = df.copy()
    out["final_equity"] = out["final_equity"].map(lambda x: f"{x:,.0f}")
    for col in ("total_return", "cagr", "ann_vol", "max_drawdown",
                "win_rate", "avg_trade_return"):
        out[col] = out[col].map(_pct)
    for col in ("sharpe", "sortino"):
        out[col] = out[col].map(_num)
    return out


def to_markdown_table(df: pd.DataFrame) -> str:
    cols = list(df.columns)
    lines = ["| " + " | ".join(cols) + " |",
             "|" + "|".join(["---"] * len(cols)) + "|"]
    for _, row in df.iterrows():
        lines.append("| " + " | ".join(str(v) for v in row) + " |")
    return "\n".join(lines)


# --- Main --------------------------------------------------------------------

def main() -> None:
    args = parse_args()
    os.makedirs(args.out, exist_ok=True)

    backtester = Backtester(initial_capital=args.capital,
                            commission_bps=args.fee_bps,
                            allow_short=args.allow_short)

    rows: list[dict] = []
    for ticker in args.tickers:
        data = load_prices(ticker, start=args.start, end=args.end,
                           cache_dir=args.cache_dir, refresh=args.refresh,
                           synthetic=args.synthetic)
        safe = safe_ticker_name(ticker)

        benchmark = backtester.run(data, BuyAndHold(), ticker=ticker)
        rows.append(benchmark.summary())

        for key in args.strategies:
            strategy = STRATEGY_FACTORIES[key]()
            result = backtester.run(data, strategy, ticker=ticker)
            rows.append(result.summary())

            plot_result(result, benchmark,
                        os.path.join(args.out, f"{safe}_{strategy.name}.png"),
                        synthetic=args.synthetic)
            result.trades.to_csv(
                os.path.join(args.out, f"{safe}_{strategy.name}_trades.csv"),
                index=False)

    summary = pd.DataFrame(rows)[SUMMARY_COLUMNS]
    summary.to_csv(os.path.join(args.out, "summary.csv"), index=False)

    formatted = format_summary(summary)
    header = (f"Backtest summary — {args.start} to {args.end}, "
              f"capital {args.capital:,.0f}, fees {args.fee_bps:g} bps"
              + (", SHORTING ENABLED" if args.allow_short else "")
              + ("\n**SYNTHETIC DEMO DATA — not real market results.**"
                 if args.synthetic else ""))
    with open(os.path.join(args.out, "summary.md"), "w") as fh:
        fh.write(header + "\n\n" + to_markdown_table(formatted) + "\n")

    print(header, end="\n\n")
    print(formatted.to_string(index=False))
    print(f"\nPlots, trade logs and summary written to {args.out}/")


if __name__ == "__main__":
    main()
