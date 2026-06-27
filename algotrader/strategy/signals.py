"""Translate momentum scores + current holdings into actionable BUY/SELL signals."""
from __future__ import annotations

from dataclasses import dataclass
from typing import Dict, List

from .momentum import StockScore


@dataclass
class Signal:
    symbol: str
    action: str          # "BUY" | "SELL" | "HOLD"
    reason: str
    score: float = 0.0
    price: float = 0.0


@dataclass
class RiskParams:
    stop_loss_pct: float = 0.05
    take_profit_pct: float = 0.20
    rsi_exit_overbought: float = 80.0
    adx_exit_weak: float = 20.0


def generate_signals(
    screened: List[StockScore],
    all_scores: Dict[str, StockScore],
    positions: Dict[str, dict],
    risk: RiskParams,
    max_positions: int = 15,
) -> List[Signal]:
    """Produce signals.

    BUY:  screened names not already held (until max_positions reached).
    SELL: held names that hit stop/target, weak trend, overbought RSI, or dropped
          out of the screened set.
    """
    signals: List[Signal] = []
    screened_symbols = {s.symbol for s in screened}

    # --- exits on existing positions ---
    for symbol, pos in positions.items():
        score = all_scores.get(symbol)
        price = score.price if score else pos.get("last_price", pos["avg_price"])
        entry = pos["avg_price"]
        ret = (price - entry) / entry if entry else 0.0

        reason = None
        if ret <= -risk.stop_loss_pct:
            reason = f"stop-loss hit ({ret:.1%})"
        elif ret >= risk.take_profit_pct:
            reason = f"take-profit hit ({ret:.1%})"
        elif score is not None and score.adx < risk.adx_exit_weak:
            reason = f"trend weakened (ADX {score.adx:.0f})"
        elif score is not None and score.rsi > risk.rsi_exit_overbought:
            reason = f"overbought (RSI {score.rsi:.0f})"
        elif symbol not in screened_symbols:
            reason = "dropped out of momentum screen"

        if reason:
            signals.append(Signal(symbol, "SELL", reason, score=score.momentum_score if score else 0.0, price=price))

    selling = {s.symbol for s in signals if s.action == "SELL"}
    held_after = set(positions) - selling

    # --- entries ---
    slots = max_positions - len(held_after)
    for s in screened:
        if slots <= 0:
            break
        if s.symbol in positions:
            continue
        signals.append(
            Signal(s.symbol, "BUY", f"momentum {s.momentum_score:.1f}/10, quality {s.quality_score}/4",
                   score=s.momentum_score, price=s.price)
        )
        slots -= 1

    return signals
