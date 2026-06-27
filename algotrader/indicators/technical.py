"""Vectorised technical indicators (pure functions over pandas frames/series).

Each function returns a Series (or DataFrame) aligned to the input index so they
compose cleanly and are easy to unit-test against known values.

Expected OHLCV column names: 'Open','High','Low','Close','Volume'.
"""
from __future__ import annotations

import numpy as np
import pandas as pd


def roc(close: pd.Series, window: int) -> pd.Series:
    """Rate of Change (%) over `window` periods."""
    return (close - close.shift(window)) / close.shift(window) * 100.0


def rsi(close: pd.Series, window: int = 14) -> pd.Series:
    """Wilder-style RSI using simple moving averages of gains/losses."""
    delta = close.diff()
    gain = delta.where(delta > 0, 0.0).rolling(window).mean()
    loss = (-delta.where(delta < 0, 0.0)).rolling(window).mean()
    rs = gain / loss.replace(0, np.nan)
    out = 100 - (100 / (1 + rs))
    # When there are no losses RSI is 100; when no gains, 0.
    out = out.where(loss != 0, 100.0)
    out = out.where(~((gain == 0) & (loss == 0)), 50.0)
    return out


def true_range(df: pd.DataFrame) -> pd.Series:
    high_low = df["High"] - df["Low"]
    high_close = (df["High"] - df["Close"].shift(1)).abs()
    low_close = (df["Low"] - df["Close"].shift(1)).abs()
    return pd.concat([high_low, high_close, low_close], axis=1).max(axis=1)


def atr(df: pd.DataFrame, window: int = 14) -> pd.Series:
    """Average True Range."""
    return true_range(df).rolling(window).mean()


def adx(df: pd.DataFrame, window: int = 14) -> pd.DataFrame:
    """Average Directional Index plus +DI / -DI. Returns DataFrame[ADX,Plus_DI,Minus_DI]."""
    tr = true_range(df)
    up_move = df["High"].diff()
    down_move = -df["Low"].diff()

    plus_dm = up_move.where((up_move > down_move) & (up_move > 0), 0.0)
    minus_dm = down_move.where((down_move > up_move) & (down_move > 0), 0.0)

    atr_w = tr.rolling(window).mean()
    plus_di = 100 * (plus_dm.rolling(window).mean() / atr_w)
    minus_di = 100 * (minus_dm.rolling(window).mean() / atr_w)

    di_sum = (plus_di + minus_di).replace(0, np.nan)
    dx = 100 * (plus_di - minus_di).abs() / di_sum
    adx_series = dx.rolling(window).mean()
    return pd.DataFrame(
        {"ADX": adx_series, "Plus_DI": plus_di, "Minus_DI": minus_di}, index=df.index
    )


def cci(df: pd.DataFrame, window: int = 20) -> pd.Series:
    """Commodity Channel Index (clipped to +/-300)."""
    tp = (df["High"] + df["Low"] + df["Close"]) / 3.0
    sma = tp.rolling(window).mean()
    mad = tp.rolling(window).apply(lambda s: np.abs(s - s.mean()).mean(), raw=True)
    mad = mad.replace(0, 1e-9)
    out = (tp - sma) / (0.015 * mad)
    return out.clip(-300, 300)


def macd(
    close: pd.Series, fast: int = 12, slow: int = 26, signal: int = 9
) -> pd.DataFrame:
    """MACD line, signal line, histogram. Returns DataFrame[MACD,MACD_Signal,MACD_Hist]."""
    ema_fast = close.ewm(span=fast, adjust=False).mean()
    ema_slow = close.ewm(span=slow, adjust=False).mean()
    line = ema_fast - ema_slow
    sig = line.ewm(span=signal, adjust=False).mean()
    return pd.DataFrame(
        {"MACD": line, "MACD_Signal": sig, "MACD_Hist": line - sig}, index=close.index
    )


def volume_ratio(volume: pd.Series, window: int = 20) -> pd.Series:
    """Volume relative to its `window`-period moving average."""
    return volume / volume.rolling(window).mean()


def add_all_indicators(df: pd.DataFrame) -> pd.DataFrame:
    """Attach the full indicator set used by the momentum strategy.

    Returns a copy; neutral fills applied so the latest row is always usable.
    """
    out = df.copy()
    out["ROC_10"] = roc(out["Close"], 10)
    out["ROC_20"] = roc(out["Close"], 20)
    out["ROC_50"] = roc(out["Close"], 50)
    out["RSI"] = rsi(out["Close"], 14)

    adx_df = adx(out, 14)
    out["ADX"] = adx_df["ADX"]
    out["Plus_DI"] = adx_df["Plus_DI"]
    out["Minus_DI"] = adx_df["Minus_DI"]

    out["CCI"] = cci(out, 20)

    macd_df = macd(out["Close"])
    out["MACD"] = macd_df["MACD"]
    out["MACD_Signal"] = macd_df["MACD_Signal"]
    out["MACD_Hist"] = macd_df["MACD_Hist"]

    out["ATR"] = atr(out, 14)
    out["ATR_Pct"] = out["ATR"] / out["Close"] * 100.0
    out["Volume_Ratio"] = volume_ratio(out["Volume"], 20)

    neutral = {
        "ROC_10": 0, "ROC_20": 0, "ROC_50": 0, "RSI": 50, "ADX": 20,
        "Plus_DI": 20, "Minus_DI": 20, "CCI": 0, "MACD": 0, "MACD_Signal": 0,
        "MACD_Hist": 0, "ATR_Pct": 2, "Volume_Ratio": 1,
    }
    for col, val in neutral.items():
        out[col] = out[col].fillna(val)
    return out
