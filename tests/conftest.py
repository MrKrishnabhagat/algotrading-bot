"""Shared pytest fixtures."""
import numpy as np
import pandas as pd
import pytest

from algotrader.data.market_data import synthetic_ohlcv


@pytest.fixture
def uptrend_ohlcv():
    """A clean rising series with positive momentum."""
    n = 120
    idx = pd.bdate_range(end=pd.Timestamp.today().normalize(), periods=n)
    close = pd.Series(np.linspace(100, 200, n), index=idx)
    high = close * 1.01
    low = close * 0.99
    vol = pd.Series(np.linspace(1_000_000, 2_000_000, n), index=idx)
    return pd.DataFrame(
        {"Open": close.shift(1).fillna(close.iloc[0]), "High": high, "Low": low,
         "Close": close, "Volume": vol.astype(int)}
    )


@pytest.fixture
def flat_ohlcv():
    """A flat series — neutral momentum."""
    n = 120
    idx = pd.bdate_range(end=pd.Timestamp.today().normalize(), periods=n)
    close = pd.Series(np.full(n, 100.0), index=idx)
    return pd.DataFrame(
        {"Open": close, "High": close * 1.001, "Low": close * 0.999,
         "Close": close, "Volume": pd.Series(np.full(n, 1_000_000), index=idx).astype(int)}
    )


@pytest.fixture
def universe_data():
    """Synthetic OHLCV for a small universe, deterministic via seeds."""
    return {f"SYM{i}": synthetic_ohlcv(f"SYM{i}", days=180, seed=i) for i in range(20)}
