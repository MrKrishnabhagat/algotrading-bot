"""Vectorised-ish walk-forward backtester for the momentum strategy.

Rebalances every `rebalance_days` using the same MomentumStrategy + allocation as
live trading, then marks the book daily. Reports Sharpe, max drawdown, CAGR, etc.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Dict, List

import numpy as np
import pandas as pd

from ..portfolio.risk import CapitalPlan, allocate
from ..strategy.momentum import MomentumStrategy


def performance_metrics(equity_curve: pd.Series, periods_per_year: int = 252) -> dict:
    """Standard return/risk metrics from an equity curve."""
    if len(equity_curve) < 2:
        return {"total_return_pct": 0.0, "cagr_pct": 0.0, "sharpe": 0.0,
                "max_drawdown_pct": 0.0, "volatility_pct": 0.0}

    returns = equity_curve.pct_change().dropna()
    total_return = equity_curve.iloc[-1] / equity_curve.iloc[0] - 1
    years = len(equity_curve) / periods_per_year
    cagr = (equity_curve.iloc[-1] / equity_curve.iloc[0]) ** (1 / years) - 1 if years > 0 else 0.0

    vol = returns.std()
    sharpe = (returns.mean() / vol * np.sqrt(periods_per_year)) if vol > 0 else 0.0

    running_max = equity_curve.cummax()
    drawdown = (equity_curve - running_max) / running_max
    max_dd = drawdown.min()

    return {
        "total_return_pct": round(total_return * 100, 3),
        "cagr_pct": round(cagr * 100, 3),
        "sharpe": round(float(sharpe), 3),
        "max_drawdown_pct": round(float(max_dd) * 100, 3),
        "volatility_pct": round(float(vol) * np.sqrt(periods_per_year) * 100, 3),
    }


@dataclass
class BacktestResult:
    equity_curve: pd.Series
    metrics: dict
    rebalances: int
    final_equity: float
    trades: List[dict] = field(default_factory=list)


class Backtester:
    def __init__(
        self,
        strategy: MomentumStrategy | None = None,
        plan: CapitalPlan | None = None,
        rebalance_days: int = 10,
        warmup: int = 55,
    ):
        self.strategy = strategy or MomentumStrategy()
        self.plan = plan or CapitalPlan.from_config()
        self.rebalance_days = rebalance_days
        self.warmup = warmup

    def run(self, price_data: Dict[str, pd.DataFrame], top_n: int = 15) -> BacktestResult:
        # Common trading calendar (intersection of all symbols' dates)
        common_index = None
        for df in price_data.values():
            idx = df.index
            common_index = idx if common_index is None else common_index.intersection(idx)
        if common_index is None or len(common_index) <= self.warmup + 1:
            raise ValueError("Not enough overlapping data to backtest")
        common_index = common_index.sort_values()

        closes = pd.DataFrame(
            {sym: df["Close"].reindex(common_index) for sym, df in price_data.items()}
        )

        cash = self.plan.total
        holdings: Dict[str, float] = {}   # symbol -> quantity
        equity_points: list[float] = []
        rebalances = 0
        trades: List[dict] = []

        for i, date in enumerate(common_index):
            prices = closes.loc[date]

            if i >= self.warmup and (i - self.warmup) % self.rebalance_days == 0:
                window = {
                    sym: df.loc[:date].tail(self.warmup + 5)
                    for sym, df in price_data.items()
                    if date in df.index
                }
                scores = self.strategy.rank_universe(window)
                target = allocate(scores[:top_n], self.plan)

                # liquidate everything to cash, then re-buy targets (simple rebalance)
                for sym, qty in holdings.items():
                    px = prices.get(sym, np.nan)
                    if not np.isnan(px):
                        cash += qty * px
                holdings = {}
                for sym, amount in target.items():
                    px = prices.get(sym, np.nan)
                    if not np.isnan(px) and px > 0 and amount <= cash:
                        qty = amount / px
                        holdings[sym] = qty
                        cash -= amount
                        trades.append({"date": str(date.date()), "symbol": sym, "amount": round(amount, 4)})
                rebalances += 1

            mkt = sum(qty * prices.get(sym, 0.0) for sym, qty in holdings.items())
            equity_points.append(cash + mkt)

        equity_curve = pd.Series(equity_points, index=common_index, name="equity")
        return BacktestResult(
            equity_curve=equity_curve,
            metrics=performance_metrics(equity_curve),
            rebalances=rebalances,
            final_equity=float(equity_curve.iloc[-1]),
            trades=trades,
        )
