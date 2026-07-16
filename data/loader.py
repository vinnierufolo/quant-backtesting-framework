"""Data layer.

Downloads daily OHLCV data via yfinance and caches each instrument to CSV so
repeat runs are instant and reproducible. If the machine is offline (or Yahoo
is unreachable), the loader raises a clear error pointing the user to
``--synthetic`` mode, which exercises the whole framework on generated data.

Notes
-----
* ``auto_adjust=True`` is used, so OHLC prices are adjusted for splits and
  dividends. This approximates a total-return series, but be aware that
  adjusted prices technically embed information from *future* corporate
  actions (see docs/INTERVIEW_NOTES.md on look-ahead bias).
"""

from __future__ import annotations

import os
import re

import pandas as pd

REQUIRED_COLS = ["Open", "High", "Low", "Close"]
OPTIONAL_COLS = ["Volume"]


def safe_ticker_name(ticker: str) -> str:
    """Filesystem-safe version of a ticker (e.g. ``GBPUSD=X`` -> ``GBPUSD_X``)."""
    return re.sub(r"[^A-Za-z0-9._-]", "_", ticker)


def cache_path(cache_dir: str, ticker: str) -> str:
    return os.path.join(cache_dir, f"{safe_ticker_name(ticker)}.csv")


def download(ticker: str, start: str, end: str) -> pd.DataFrame:
    """Fetch daily OHLCV from Yahoo Finance. Raises on failure/empty data."""
    import yfinance as yf  # lazy import: framework works offline without it

    df = yf.download(ticker, start=start, end=end, auto_adjust=True,
                     progress=False)
    if df is None or len(df) == 0:
        raise RuntimeError(f"yfinance returned no data for {ticker!r}")

    # Newer yfinance versions return MultiIndex columns even for one ticker.
    if isinstance(df.columns, pd.MultiIndex):
        df.columns = df.columns.get_level_values(0)

    keep = [c for c in REQUIRED_COLS + OPTIONAL_COLS if c in df.columns]
    missing = [c for c in REQUIRED_COLS if c not in keep]
    if missing:
        raise RuntimeError(f"{ticker!r} is missing columns: {missing}")

    df = df[keep].rename_axis("Date").sort_index()
    df = df.dropna(subset=REQUIRED_COLS)
    return df


def load_prices(
    ticker: str,
    start: str,
    end: str,
    cache_dir: str = "data/cache",
    refresh: bool = False,
    synthetic: bool = False,
) -> pd.DataFrame:
    """Return a daily OHLCV DataFrame indexed by date.

    Resolution order: synthetic (if requested) -> local CSV cache -> yfinance.
    """
    if synthetic:
        from .synthetic import generate
        return generate(ticker, start=start, end=end)

    path = cache_path(cache_dir, ticker)
    if os.path.exists(path) and not refresh:
        return pd.read_csv(path, index_col=0, parse_dates=True)

    try:
        df = download(ticker, start, end)
    except Exception as exc:  # noqa: BLE001 - surface a helpful message
        raise RuntimeError(
            f"Could not download data for {ticker!r} ({exc}). "
            "If you are offline, run with --synthetic to test the framework "
            "on generated data."
        ) from exc

    os.makedirs(cache_dir, exist_ok=True)
    df.to_csv(path, index_label="Date")
    return df
