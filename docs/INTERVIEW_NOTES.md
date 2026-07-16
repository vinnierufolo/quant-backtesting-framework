# Interview defence notes

The roadmap is explicit: if you cannot answer these questions about your own
project, the project counts against you. Below are the five questions with
answers grounded in this specific codebase, plus pointers to where each
concept lives in the code.

## 1. Why is Sharpe annualised with √252?

Daily Sharpe is mean daily excess return divided by daily volatility. To
quote it in annual terms, both numerator and denominator must be scaled to a
year. Under an assumption of independent, identically distributed daily
returns, the *variance* of returns adds linearly across days, so annual
variance ≈ 252 × daily variance, and annual volatility ≈ √252 × daily
volatility. Mean return scales with 252. The ratio therefore scales with
252/√252 = √252 ≈ 15.87.

Two caveats worth volunteering in an interview. First, 252 is the number of
US equity trading days; crypto trades every day, so `engine/metrics.py`
infers 365 when the index contains weekends (`infer_periods_per_year`).
Second, the i.i.d. assumption is false in practice — returns show
autocorrelation and volatility clustering — so √N annualisation is a
convention, not an exact law. Knowing that it is an approximation, and why,
is the mark of understanding rather than memorisation.

## 2. Why does max drawdown matter to a risk manager?

Sharpe describes average behaviour; drawdown describes the path. A risk
manager cares about the path because capital is impaired along it:

- **Recovery is asymmetric.** A 50% drawdown requires a 100% gain just to
  get back to flat. Compounding punishes deep losses disproportionately.
- **Forced exits happen at the trough.** Investor redemptions, margin calls
  and risk limits all bind during the drawdown, potentially crystallising
  losses at the worst possible moment. A strategy that "recovers eventually"
  is worthless if the fund is stopped out before eventually arrives.
- **It is the survivable-loss question.** Position limits and capital
  allocation are set off worst-case path loss, not average return.

In this repo, `max_drawdown` in `engine/metrics.py` computes the worst
peak-to-trough decline of the equity curve, and the drawdown panel in every
plot shows when it occurred and how long recovery took.

## 3. What are look-ahead bias and survivorship bias, and where could this framework be exposed to each?

**Look-ahead bias** is using information at decision time that was not yet
available at that moment in history. The framework's central defence is the
signal/execution split: a signal computed on bar *t*'s close fills at bar
*t+1*'s open (`engine/backtester.py`), and
`tests/test_engine.py::test_execution_is_next_bar_open` locks that in.
Residual exposure to be honest about: `auto_adjust=True` in the data layer
means past prices are adjusted using *future* splits and dividends, and any
strategy that (incorrectly) used full-sample statistics — say, normalising by
the whole period's standard deviation — would leak the future. The current
strategies only use rolling windows, which is why they are safe.

**Survivorship bias** is testing only on assets that survived to the
present. This framework is exposed through instrument selection: SPY, QQQ,
AAPL, BTC and GBPUSD were chosen in 2026 precisely because they exist and
are liquid in 2026. A single-stock strategy tested on AAPL inherits the fact
that Apple did not go bankrupt. The proper fix is point-in-time universes
(e.g. historical index constituents), which is out of scope for daily-bar
single instruments but essential for any cross-sectional strategy.

## 4. Why does optimising parameters in-sample overstate performance?

Any parameter search fits two things at once: genuine structure and sample
noise. Picking the best of many parameter combinations on the same data used
for evaluation selects, in expectation, a combination that got lucky —
classic overfitting compounded by multiple testing. The reported in-sample
Sharpe of the winner is biased upwards, and out-of-sample performance
regresses towards (or below) the mean.

Concretely for this repo: the MA crossover uses (20, 50). If I had scanned
all (fast, slow) pairs and reported the best, that number would be close to
meaningless. The remedies, in increasing order of rigour: a held-out
out-of-sample period, walk-forward analysis (rolling re-fit and forward
test — a stretch goal here), and treating parameter *stability* across
neighbouring values as more informative than any single peak.

## 5. How sensitive are results to transaction costs?

Sensitivity scales with turnover: costs are paid per execution, so a
strategy's edge per trade must exceed its round-trip cost. In this framework
the experiment is one flag:

```bash
python run_backtest.py --fee-bps 0
python run_backtest.py --fee-bps 10
```

Expect the ranking of strategies to shift. Mean reversion trades most
often (20–30 round trips here) with a small average return per trade, so a
few basis points per side eat a large fraction of its edge; a slow trend
follower with ~15 trades in five years barely notices; buy-and-hold pays
essentially once. The honest headline: any strategy whose profitability
disappears at realistic cost levels was never profitable — and this
framework's zero-cost default is a stated limitation, not a claim.

## Walking the code in an interview

Be ready to open and explain, in order: `strategies/base.py` (the contract
and why the one-bar delay exists), `engine/backtester.py` (the event loop —
trace one position flip through cash and units by hand),
`engine/metrics.py` (derive Sharpe annualisation on the whiteboard), and
`tests/test_engine.py` (why the timing test is the most important test in
the repo). If you can hand-trace a single trade through the loop — target
flips, position flattened at the open, new units bought, equity marked at
the close — you can defend the whole project.
