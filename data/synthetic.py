"""Synthetic daily OHLCV generator (geometric Brownian motion).

For offline testing and demos ONLY. Results computed on synthetic data say
nothing about real-world performance -- the point is to exercise the engine,
metrics and plotting end-to-end without a network connection.

Generation is deterministic per ticker (seeded via CRC32 of the ticker name)
so demo runs are reproducible.
"""

from __future__ import annotations

import zlib

import numpy as np
import pandas as pd

# Rough annualised drift/vol presets so demo output looks plausible.
PRESETS: dict[str, dict] = {
    "SPY":      dict(mu=0.08, sigma=0.16, s0=400.0,   calendar="b"),
    "QQQ":      dict(mu=0.11, sigma=0.22, s0=350.0,   calendar="b"),
    "AAPL":     dict(mu=0.12, sigma=0.28, s0=150.0,   calendar="b"),
    "BTC-USD":  dict(mu=0.30, sigma=0.65, s0=30000.0, calendar="d"),
    "GBPUSD=X": dict(mu=0.00, sigma=0.09, s0=1.27,    calendar="b"),
}
DEFAULT = dict(mu=0.06, sigma=0.20, s0=100.0, calendar="b")


def generate(ticker: str, start: str, end: str,
             seed: int | None = None) -> pd.DataFrame:
    """Simulate a daily OHLCV path for ``ticker`` between ``start`` and ``end``."""
    params = PRESETS.get(ticker, DEFAULT)
    mu, sigma, s0 = params["mu"], params["sigma"], params["s0"]

    if params["calendar"] == "b":          # equities / FX: business days
        idx = pd.bdate_range(start, end)
        ppy = 252
    else:                                  # crypto trades every day
        idx = pd.date_range(start, end, freq="D")
        ppy = 365

    if seed is None:
        seed = zlib.crc32(ticker.encode())
    rng = np.random.default_rng(seed)

    n = len(idx)
    dt = 1.0 / ppy
    z = rng.standard_normal(n)

    log_ret = (mu - 0.5 * sigma**2) * dt + sigma * np.sqrt(dt) * z
    close = s0 * np.exp(np.cumsum(log_ret))
    prev_close = np.concatenate([[s0], close[:-1]])

    # Overnight gap + intraday range, scaled off daily vol.
    gap = rng.standard_normal(n) * 0.25 * sigma * np.sqrt(dt)
    open_ = prev_close * np.exp(gap)
    hi_ext = np.abs(rng.standard_normal(n)) * 0.5 * sigma * np.sqrt(dt)
    lo_ext = np.abs(rng.standard_normal(n)) * 0.5 * sigma * np.sqrt(dt)
    high = np.maximum(open_, close) * np.exp(hi_ext)
    low = np.minimum(open_, close) * np.exp(-lo_ext)
    volume = np.round(rng.lognormal(mean=0.0, sigma=0.5, size=n) * 1e6)

    return pd.DataFrame(
        {"Open": open_, "High": high, "Low": low, "Close": close,
         "Volume": volume},
        index=pd.DatetimeIndex(idx, name="Date"),
    )
