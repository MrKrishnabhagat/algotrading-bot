"""Daily pipeline: data -> screen -> fundamentals tilt -> signals -> paper trade -> report/email."""
from __future__ import annotations

import logging
from datetime import date
from typing import Dict, List

from .alerts.email_notifier import EmailNotifier, build_html_report
from .config import Config
from .data.market_data import get_price_data
from .data.universe import load_universe, symbols as universe_symbols
from .portfolio.paper_broker import PaperBroker
from .portfolio.risk import CapitalPlan, allocate
from .scrapers.institutional import InstitutionalScraper
from .strategy.momentum import MomentumStrategy, StockScore
from .strategy.signals import RiskParams, generate_signals

logger = logging.getLogger(__name__)


class DailyPipeline:
    def __init__(self, config: Config, demo: bool = False):
        self.cfg = config
        self.demo = demo

    def _strategy(self) -> MomentumStrategy:
        weights = self.cfg.section("strategy", "momentum", "weights", default={})
        min_vol = self.cfg.section("strategy", "momentum", "min_volume_ratio", default=1.0)
        return MomentumStrategy(weights=weights, min_volume_ratio=min_vol)

    def _plan(self) -> CapitalPlan:
        cap = self.cfg.section("capital", default={}) or {}
        return CapitalPlan.from_config(
            total=cap.get("total", 100.0),
            momentum_fraction=cap.get("momentum_fraction", 0.5),
            deployable_fraction=cap.get("deployable_fraction", 0.6),
            max_per_stock_fraction=cap.get("max_per_stock_fraction", 0.05),
            max_positions=cap.get("max_positions", 15),
        )

    def _risk_params(self) -> RiskParams:
        r = self.cfg.section("strategy", "risk", default={}) or {}
        return RiskParams(
            stop_loss_pct=r.get("stop_loss_pct", 0.05),
            take_profit_pct=r.get("take_profit_pct", 0.20),
            rsi_exit_overbought=r.get("rsi_exit_overbought", 80),
            adx_exit_weak=r.get("adx_exit_weak", 20),
        )

    def _apply_fundamental_tilt(self, scores: List[StockScore]) -> List[StockScore]:
        """Bump momentum score slightly for names with positive institutional signal."""
        if self.demo or not self.cfg.section("fundamentals", "use_institutional_signal", default=False):
            return scores
        try:
            tickers = InstitutionalScraper().increased_tickers()
        except Exception:
            tickers = set()
        if not tickers:
            return scores
        for s in scores:
            if s.symbol in tickers:
                s.momentum_score = min(10.0, s.momentum_score + 0.5)
                s.details["institutional_tilt"] = 0.5
        scores.sort(key=lambda s: s.momentum_score, reverse=True)
        return scores

    def run(self) -> dict:
        plan = self._plan()
        strategy = self._strategy()
        risk = self._risk_params()

        # 1. universe + data
        uni = load_universe(self.cfg.path(self.cfg.section("universe", "csv", default="config/nifty50.csv")))
        syms = universe_symbols(uni)
        source = "synthetic" if self.demo else self.cfg.section("data", "source", default="yfinance")
        period = self.cfg.section("data", "period", default="6mo")
        price_data: Dict[str, "pd.DataFrame"] = get_price_data(syms, period=period, source=source)

        # 2. screen + fundamental tilt
        all_scores = strategy.rank_universe(price_data)
        all_scores = self._apply_fundamental_tilt(all_scores)
        score_map = {s.symbol: s for s in all_scores}
        min_q = self.cfg.section("strategy", "momentum", "min_quality_score", default=3)
        screened = [
            s for s in all_scores[:15]
            if s.volume_ratio > strategy.min_volume_ratio and s.quality_score >= min_q
        ]

        # 3. broker state
        state_file = self.cfg.path(self.cfg.section("paper", "state_file", default="data/runtime/portfolio.json"))
        broker = PaperBroker.load(state_file, starting_cash=plan.total)
        broker.mark_to_market({s.symbol: s.price for s in all_scores})

        # 4. signals
        signals = generate_signals(screened, score_map, _positions_as_dict(broker), risk,
                                   max_positions=plan.max_positions)

        # 5. execute (sells first to free cash, then buys with allocation)
        for sig in [s for s in signals if s.action == "SELL"]:
            broker.sell(sig.symbol, sig.price, reason=sig.reason)

        buy_scores = [score_map[s.symbol] for s in signals if s.action == "BUY" and s.symbol in score_map]
        target_alloc = allocate(buy_scores, plan)
        for sig in [s for s in signals if s.action == "BUY"]:
            amount = target_alloc.get(sig.symbol, 0.0)
            if amount > 0:
                broker.buy(sig.symbol, amount, sig.price, reason=sig.reason)

        broker.save(state_file)

        # 6. report + email
        summary = broker.summary()
        date_str = date.today().isoformat()
        html = build_html_report(date_str, summary, signals, screened)
        notifier = EmailNotifier(self.cfg.email, runtime_dir=self.cfg.path("data/runtime"))
        subject = f"Daily report {date_str} · equity {summary['equity']:.1f} ({summary['total_return_pct']:+.1f}%)"
        sent = notifier.send(subject, html)

        return {
            "summary": summary,
            "signals": signals,
            "screened": screened,
            "email_sent": sent,
            "num_universe": len(syms),
            "num_scored": len(all_scores),
        }


def _positions_as_dict(broker: PaperBroker) -> dict:
    return {
        sym: {"avg_price": p.avg_price, "quantity": p.quantity, "last_price": p.last_price}
        for sym, p in broker.positions.items()
    }
