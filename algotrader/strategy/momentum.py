"""Momentum scoring and screening.

Refactored from the original Momentum_screening.py into a clean, testable class.
Produces a composite 0-10 momentum score per stock plus a 0-4 quality score, then
ranks the universe.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Dict

import numpy as np
import pandas as pd

from ..indicators import add_all_indicators

DEFAULT_WEIGHTS = {
    "roc_10": 0.10,
    "roc_20": 0.05,
    "roc_50": 0.03,
    "rsi": 0.13,
    "adx": 0.13,
    "cci": 0.13,
    "macd": 0.13,
    "volume": 0.30,
}


@dataclass
class StockScore:
    symbol: str
    momentum_score: float          # normalised 0-10
    raw_score: float
    quality_score: int             # 0-4
    price: float
    rsi: float
    adx: float
    cci: float
    macd_hist: float
    volume_ratio: float
    roc_20: float
    atr_pct: float
    is_bullish_macd: bool
    details: dict = field(default_factory=dict)


def normalize_score(raw: float) -> float:
    """Map an unbounded raw score onto a 0-10 interpretability scale."""
    excellent, good, neutral, poor, very_poor = 20, 8, 0, -8, -20
    if raw >= excellent:
        out = 8.5 + min((raw - excellent) / 10, 1.5)
    elif raw >= good:
        out = 6.5 + (raw - good) / (excellent - good) * 2
    elif raw >= neutral:
        out = 5 + (raw - neutral) / (good - neutral) * 1.5
    elif raw >= poor:
        out = 3 + (raw - poor) / (neutral - poor) * 2
    elif raw >= very_poor:
        out = 1 + (raw - very_poor) / (poor - very_poor) * 2
    else:
        out = max(0, 1 + (raw - very_poor) / 10)
    return float(max(0, min(10, out)))


class MomentumStrategy:
    def __init__(self, weights: dict | None = None, min_volume_ratio: float = 1.0):
        self.weights = {**DEFAULT_WEIGHTS, **(weights or {})}
        self.min_volume_ratio = min_volume_ratio

    # scoring ---------------------------------------------------------------
    def score_stock(self, symbol: str, ohlcv: pd.DataFrame) -> StockScore | None:
        if ohlcv is None or len(ohlcv) < 50:
            return None
        df = add_all_indicators(ohlcv)
        latest = df.iloc[-1]
        w = self.weights

        roc_10 = float(latest["ROC_10"])
        roc_20 = float(latest["ROC_20"])
        roc_50 = float(latest["ROC_50"])
        rsi = float(latest["RSI"])
        adx = float(latest["ADX"])
        cci = float(latest["CCI"])
        macd_hist = float(latest["MACD_Hist"])
        vol_ratio = float(latest["Volume_Ratio"])

        components = {
            "roc_10": roc_10 * w["roc_10"],
            "roc_20": max(min(roc_20, 50), -50) / 50 * w["roc_20"],
            "roc_50": max(min(roc_50, 50), -50) / 50 * w["roc_50"],
            "rsi": (rsi - 50) * w["rsi"],
            "adx": (adx - 25) * w["adx"],
            "cci": max(min(cci, 200), -200) / 200 * w["cci"],
            "macd": macd_hist * 20 * w["macd"],
            "volume": (vol_ratio - 1) * 5 * w["volume"],
        }
        raw = float(sum(components.values()))
        if np.isnan(raw):
            return None
        normalized = normalize_score(raw)

        strong_adx = adx > 25
        bullish_macd = bool(latest["MACD"] > latest["MACD_Signal"])
        positive_roc = roc_20 > 0
        good_volume = vol_ratio > 0.8
        quality = int(sum([strong_adx, bullish_macd, positive_roc, good_volume]))

        return StockScore(
            symbol=symbol,
            momentum_score=normalized,
            raw_score=raw,
            quality_score=quality,
            price=float(latest["Close"]),
            rsi=rsi,
            adx=adx,
            cci=cci,
            macd_hist=macd_hist,
            volume_ratio=vol_ratio,
            roc_20=roc_20,
            atr_pct=float(latest["ATR_Pct"]),
            is_bullish_macd=bullish_macd,
            details=components,
        )

    def rank_universe(self, price_data: Dict[str, pd.DataFrame]) -> list[StockScore]:
        scores: list[StockScore] = []
        for symbol, df in price_data.items():
            s = self.score_stock(symbol, df)
            if s is not None:
                scores.append(s)
        scores.sort(key=lambda s: s.momentum_score, reverse=True)
        return scores

    def screen(
        self,
        price_data: Dict[str, pd.DataFrame],
        top_n: int = 15,
        min_quality_score: int = 3,
    ) -> list[StockScore]:
        """Top-N momentum names that clear volume and quality filters."""
        ranked = self.rank_universe(price_data)
        top = ranked[:top_n]
        return [
            s for s in top
            if s.volume_ratio > self.min_volume_ratio
            and s.quality_score >= min_quality_score
        ]
