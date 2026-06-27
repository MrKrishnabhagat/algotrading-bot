"""Tests for momentum scoring and screening."""
import pytest

from algotrader.strategy.momentum import MomentumStrategy, normalize_score


def test_normalize_score_bounds():
    assert normalize_score(1000) == 10
    assert normalize_score(-1000) == 0
    assert 0 <= normalize_score(0) <= 10


def test_normalize_score_monotonic():
    vals = [normalize_score(x) for x in range(-30, 31, 5)]
    assert vals == sorted(vals)  # non-decreasing


def test_score_stock_uptrend_beats_flat(uptrend_ohlcv, flat_ohlcv):
    strat = MomentumStrategy()
    up = strat.score_stock("UP", uptrend_ohlcv)
    flat = strat.score_stock("FLAT", flat_ohlcv)
    assert up is not None and flat is not None
    assert up.momentum_score > flat.momentum_score


def test_score_stock_short_series_returns_none():
    import pandas as pd
    df = pd.DataFrame({"Open": [1, 2], "High": [1, 2], "Low": [1, 2],
                       "Close": [1, 2], "Volume": [1, 2]})
    assert MomentumStrategy().score_stock("X", df) is None


def test_rank_universe_sorted_desc(universe_data):
    scores = MomentumStrategy().rank_universe(universe_data)
    assert len(scores) > 0
    vals = [s.momentum_score for s in scores]
    assert vals == sorted(vals, reverse=True)


def test_quality_score_range(universe_data):
    scores = MomentumStrategy().rank_universe(universe_data)
    assert all(0 <= s.quality_score <= 4 for s in scores)


def test_screen_respects_filters(universe_data):
    strat = MomentumStrategy(min_volume_ratio=1.0)
    screened = strat.screen(universe_data, top_n=15, min_quality_score=3)
    assert all(s.volume_ratio > 1.0 for s in screened)
    assert all(s.quality_score >= 3 for s in screened)
    assert len(screened) <= 15
