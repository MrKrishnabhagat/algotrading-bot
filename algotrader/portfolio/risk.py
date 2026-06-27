"""Capital allocation / position sizing.

Mirrors the original sleeve framework:
  total -> momentum sleeve -> deployable (rest is reserve), capped per-name.
Allocation per selected name scales with its momentum rank.
"""
from __future__ import annotations

from dataclasses import dataclass
from typing import Dict, List

from ..strategy.momentum import StockScore


@dataclass
class CapitalPlan:
    total: float
    momentum_capital: float
    deployable: float
    reserve: float
    max_per_stock: float
    max_positions: int

    @classmethod
    def from_config(
        cls,
        total: float = 100.0,
        momentum_fraction: float = 0.5,
        deployable_fraction: float = 0.6,
        max_per_stock_fraction: float = 0.05,
        max_positions: int = 15,
    ) -> "CapitalPlan":
        momentum_capital = total * momentum_fraction
        return cls(
            total=total,
            momentum_capital=momentum_capital,
            deployable=momentum_capital * deployable_fraction,
            reserve=momentum_capital * (1 - deployable_fraction),
            max_per_stock=momentum_capital * max_per_stock_fraction,
            max_positions=max_positions,
        )


def allocate(scores: List[StockScore], plan: CapitalPlan) -> Dict[str, float]:
    """Rank-weighted capital allocation across selected stocks.

    Higher momentum -> larger allocation, bounded by max_per_stock and total
    deployable capital. Returns {symbol: capital_amount}.
    """
    if not scores:
        return {}

    selected = scores[: plan.max_positions]
    max_score = selected[0].momentum_score
    min_score = selected[-1].momentum_score
    score_range = (max_score - min_score) or 1.0

    allocations: Dict[str, float] = {}
    deployed = 0.0
    for s in selected:
        ratio = (s.momentum_score - min_score) / score_range
        amount = 0.5 + ratio * 2.0           # base band 0.5 .. 2.5
        amount = min(amount, plan.max_per_stock)
        if deployed + amount > plan.deployable:
            break
        allocations[s.symbol] = round(amount, 4)
        deployed += amount
    return allocations
