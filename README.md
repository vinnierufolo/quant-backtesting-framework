# Backtesting Framework

This is a Python framework for backtesting daily-bar trading strategies. You can feed in the OHLCV data and the strategy object to it, and it will generate the equity curve and all the statistics including annualised Sharpe and Sortino ratios, maximum drawdown, win rate, and the full trade log, all of which can be benchmarked to the buy-and-hold strategy across five instruments from three asset classes: SPY, QQQ, AAPL, BTC-USD, and GBPUSD=X.

## Design rationale

**Strategy as an interface.** Each and every strategy is a subclass of an abstract Strategy base class and has to implement a single method, generate_signals(data), that returns a target-position series. The engine is not aware of any specific strategy and so, in order to add a new one, you would not need to change the engine at all -- it goes from moving-average crossover to mean reversion and RSI without ever touching Backtester.

**Signals are decisions; execution is separate.** A signal that is generated on bar *t* (through data available before the close of *t*) is executed at the **open of the next bar t+1**. This one-bar delay structurally makes it impossible for the look-ahead bias: a strategy cannot execute a trade based on a price that it has not observed yet. The downside is that there would be slightly poorer risk management in the fill versus that of an idealized trade-on-close model, but this is a conservative position to err on.

**The benchmark is executed using the same engine.** `BuyAndHold` is
`Strategy` itself (long signal with constant value), it is thus subjected to the
same execution timing, sizing, and costs as the benchmarks against which it is
compared.

**Construct a control loop.** A backtester uses a bar-by-bar iteration,
where cash, units, and mark-to market equity are tracked, instead of a purely
vectorized shortcut. It is a little slower, but each intermediate state is
open to inspection, and the trade log is generated naturally.

## Execution model

- Signal at the close of the bar *t* → fill at the open of the bar *t+1*; day 0 
is always flat.
- Sizing: the entire current equity is used in each position; fractional units 
are included (realistic for FX/crypto, an approximation for stocks).
- Equity is marked to market at every closing day: `equity = cash + units × 
close`.
- This is an optional commission in the basis points of the traded notional 
(`--fee-bps`, the default settings for 0 so the headline results would isolate 
the signal).
- Long-only strategy is the default; `--allow-short` introduces a simple 
short model (proceeds will be added in cash, no borrow costs, and no margin).

## Project structure

```
├── data/
│   ├── loader.py        # yfinance download + CSV cache
│   └── synthetic.py     # GBM generator for offline demos/tests
├── strategies/
│   ├── base.py          # Strategy ABC + BuyAndHold benchmark
│   ├── ma_crossover.py  # trend following 
│   ├── mean_reversion.py# Bollinger-band reversion 
│   └── rsi.py           # Wilder RSI oversold bounce
├── engine/
│   ├── backtester.py    # event loop: position, cash, equity, trade log
│   ├── metrics.py       # Sharpe, Sortino, max DD, CAGR, trade stats 
│   └── plotting.py      # equity vs buy-and-hold + drawdown chart
├── results/             # plots, trade logs, summary.csv / summary.md
├── tests/               # incl. a test that execution is next-bar-open 
└── run_backtest.py      # CLI entry point
```

## Quickstart

```bash
pip install -r requirements.txt 

# Real data: downloads ~5 years of daily bars, caches to data/cache/
python run_backtest.py 

# Offline demo on synthetic (GBM) data
python run_backtest.py --synthetic 

# Cost sensitivity: rerun with 10 bps per execution and compare
python run_backtest.py --fee-bps 10 

# Tests
python -m pytest tests/ -q 
```

Other options include: `--tickers`, `--start`, `--end`, `--strategies ma meanrev rsi`,
`--capital`, `--allow-short`, `--refresh` (ignore cache), `--out`. 

Metric Defs:

Sharpe and Sortino are annualized using √N, where N is inferred from the instrument's calendar - 252 for equities/FX, 365 for crypto (BTC trades weekends). Sharpe's approach is to divide mean excess return by total volatility; on the other hand, Sortino's method is to only penalize downside deviation. The maximum drawdown indicates the worst peak-to-trough loss of the equity curve. The win rate and average trade return derive from the round-trip trade log which contains information on entry/exit dates and prices, PnL, and exit reason for every trade.

## Demo results (synthetic data)

The table below was generated with `--synthetic` exclusively to demonstrate the pipeline end-to-end — **these are not real market results**. Use `python run_backtest.py` to redo everything (table, plots, trade logs) on the data from real Yahoo Finance; the files in `results/` will be overwritten with the exact same files. 

The backtest time frame is 2021-07-17 to 2026-07-16 with an initial capital of 10,000 and fees of 0 bps.

| ticker | strategy | final_equity | total_return | cagr | ann_vol | sharpe | sortino | max_drawdown | n_trades | win_rate | avg_trade_return |
|---|---|---|---|---|---|---|---|---|---|---|---|
| SPY | buy_and_hold | 17,207 | 72.1% | 11.1% | 16.1% | 0.73 | 1.08 | -18.7% | 1 | 100.0% | 72.1% |
| SPY | ma_crossover_20_50 | 12,711 | 27.1% | 4.7% | 12.8% | 0.43 | 0.62 | -15.3% | 14 | 64.3% | 1.9% |
| SPY |  mean_reversion_20_2 | 13,748 | 37.5% | 6.3% | 7.4% | 0.87 | 1.40 | -12.4% | 23 | 87.0% | 1.4% |
| SPY | rsi_14_30_55 | 9,955 | -0.5% | -0.1% | 4.9% | 0.56 | 0.81 | -9.7% | 8 | 50.0% | -0.1% |