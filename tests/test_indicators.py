"""Tests for technical indicators, including known-value checks."""
import numpy as np
import pandas as pd
import pytest

from algotrader.indicators import (
    roc, rsi, atr, true_range, adx, cci, macd, volume_ratio, add_all_indicators,
)


def test_roc_known_value():
    s = pd.Series([10, 11, 12, 13, 14], dtype=float)
    out = roc(s, 1)
    # (11-10)/10*100 = 10
    assert out.iloc[1] == pytest.approx(10.0)
    assert np.isnan(out.iloc[0])


def test_rsi_all_gains_is_100():
    s = pd.Series(np.arange(1, 30, dtype=float))  # strictly increasing
    out = rsi(s, 14)
    assert out.dropna().iloc[-1] == pytest.approx(100.0)


def test_rsi_all_losses_is_low():
    s = pd.Series(np.arange(30, 1, -1, dtype=float))  # strictly decreasing
    out = rsi(s, 14)
    assert out.dropna().iloc[-1] == pytest.approx(0.0, abs=1e-6)


def test_rsi_bounds(uptrend_ohlcv):
    out = rsi(uptrend_ohlcv["Close"]).dropna()
    assert (out >= 0).all() and (out <= 100).all()


def test_true_range_nonnegative(universe_data):
    df = next(iter(universe_data.values()))
    tr = true_range(df).dropna()
    assert (tr >= 0).all()


def test_atr_positive(uptrend_ohlcv):
    a = atr(uptrend_ohlcv).dropna()
    assert (a > 0).all()


def test_macd_histogram_is_line_minus_signal(uptrend_ohlcv):
    m = macd(uptrend_ohlcv["Close"])
    assert np.allclose((m["MACD"] - m["MACD_Signal"]).values, m["MACD_Hist"].values)


def test_adx_columns_and_range(uptrend_ohlcv):
    a = adx(uptrend_ohlcv).dropna()
    assert set(["ADX", "Plus_DI", "Minus_DI"]).issubset(a.columns)
    assert (a["ADX"] >= 0).all() and (a["ADX"] <= 100).all()


def test_uptrend_has_strong_adx_and_positive_di(uptrend_ohlcv):
    a = adx(uptrend_ohlcv).dropna()
    # A clean uptrend should have +DI above -DI at the end
    assert a["Plus_DI"].iloc[-1] > a["Minus_DI"].iloc[-1]


def test_cci_clipped(universe_data):
    df = next(iter(universe_data.values()))
    c = cci(df).dropna()
    assert (c >= -300).all() and (c <= 300).all()


def test_volume_ratio_around_one_for_constant_volume(flat_ohlcv):
    vr = volume_ratio(flat_ohlcv["Volume"]).dropna()
    assert vr.iloc[-1] == pytest.approx(1.0)


def test_add_all_indicators_no_nan_on_latest(universe_data):
    df = next(iter(universe_data.values()))
    out = add_all_indicators(df)
    cols = ["ROC_10", "ROC_20", "ROC_50", "RSI", "ADX", "CCI", "MACD_Hist", "Volume_Ratio"]
    latest = out.iloc[-1]
    assert not latest[cols].isna().any()
