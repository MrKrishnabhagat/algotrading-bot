"""Price data access.

Two sources:
  * yfinance  -- real OHLCV (requires network + the optional `yfinance` package)
  * synthetic -- deterministic random-walk generator for offline demos & tests

`get_price_data` falls back to synthetic automatically if yfinance is missing or
a download fails, so the pipeline always produces a result.
"""
from __future__ import annotations

import logging
from typing import Dict, List

import numpy as np
import pandas as pd

logger = logging.getLogger(__name__)

_PERIOD_DAYS = {"1mo": 22, "3mo": 66, "6mo": 132, "1y": 252, "2y": 504}


def synthetic_ohlcv(
    symbol: str, days: int = 180, seed: int | None = None, start_price: float | None = None
) -> pd.DataFrame:
    """Deterministic geometric-random-walk OHLCV for a symbol."""
    rng = np.random.default_rng(seed if seed is not None else abs(hash(symbol)) % (2**32))
    start = start_price if start_price is not None else float(rng.uniform(80, 4000))
    drift = rng.normal(0.0004, 0.0006)          # slight per-symbol trend
    vol = rng.uniform(0.012, 0.03)
    rets = rng.normal(drift, vol, days)
    close = start * np.cumprod(1 + rets)

    intraday = np.abs(rng.normal(0, vol, days))
    high = close * (1 + intraday)
    low = close * (1 - intraday)
    open_ = np.concatenate([[close[0]], close[:-1]])
    base_vol = rng.uniform(5e5, 5e6)
    volume = (base_vol * (1 + np.abs(rng.normal(0, 0.5, days)))).astype(np.int64)

    idx = pd.bdate_range(end=pd.Timestamp.today().normalize(), periods=days)
    return pd.DataFrame(
        {"Open": open_, "High": high, "Low": low, "Close": close, "Volume": volume},
        index=idx,
    )


def _from_yfinance(symbols: List[str], period: str) -> Dict[str, pd.DataFrame]:
    import yfinance as yf  # local import: optional dependency

    out: Dict[str, pd.DataFrame] = {}
    for sym in symbols:
        ticker = f"{sym}.NS"
        try:
            data = yf.Ticker(ticker).history(period=period)
            if len(data) > 50:
                out[sym] = data[["Open", "High", "Low", "Close", "Volume"]]
        except Exception as exc:  # pragma: no cover - network path
            logger.warning("yfinance failed for %s: %s", ticker, exc)
    return out


def get_price_data(
    symbols: List[str], period: str = "6mo", source: str = "yfinance"
) -> Dict[str, pd.DataFrame]:
    """Fetch OHLCV for each symbol. Falls back to synthetic data on any failure."""
    days = _PERIOD_DAYS.get(period, 132)
    if source == "yfinance":
        try:
            data = _from_yfinance(symbols, period)
            if data:
                logger.info("Fetched %d/%d symbols from yfinance", len(data), len(symbols))
                return data
            logger.warning("yfinance returned no data; using synthetic")
        except ImportError:
            logger.warning("yfinance not installed; using synthetic data")
        except Exception as exc:  # pragma: no cover
            logger.warning("yfinance error (%s); using synthetic data", exc)

    return {sym: synthetic_ohlcv(sym, days=days) for sym in symbols}
