"""Tests for capital allocation and signal generation."""
import pytest

from algotrader.portfolio.risk import CapitalPlan, allocate
from algotrader.strategy.momentum import StockScore
from algotrader.strategy.signals import RiskParams, generate_signals


def _score(symbol, mom, price=100.0, vr=1.5, q=4, rsi=60, adx=30):
    return StockScore(
        symbol=symbol, momentum_score=mom, raw_score=mom, quality_score=q,
        price=price, rsi=rsi, adx=adx, cci=0, macd_hist=0, volume_ratio=vr,
        roc_20=5, atr_pct=2, is_bullish_macd=True,
    )


def test_capital_plan_fractions():
    plan = CapitalPlan.from_config(total=100, momentum_fraction=0.5,
                                   deployable_fraction=0.6, max_per_stock_fraction=0.05)
    assert plan.momentum_capital == pytest.approx(50)
    assert plan.deployable == pytest.approx(30)
    assert plan.reserve == pytest.approx(20)
    assert plan.max_per_stock == pytest.approx(2.5)


def test_allocate_respects_deployable_cap():
    plan = CapitalPlan.from_config(total=100)
    scores = [_score(f"S{i}", mom=10 - i * 0.1) for i in range(30)]
    alloc = allocate(scores, plan)
    assert sum(alloc.values()) <= plan.deployable + 1e-6


def test_allocate_per_stock_cap():
    plan = CapitalPlan.from_config(total=100)
    scores = [_score("A", 10), _score("B", 5)]
    alloc = allocate(scores, plan)
    assert all(v <= plan.max_per_stock + 1e-9 for v in alloc.values())


def test_allocate_higher_momentum_gets_more():
    plan = CapitalPlan.from_config(total=1000)  # loose cap
    scores = [_score("HIGH", 10), _score("LOW", 1)]
    alloc = allocate(scores, plan)
    assert alloc["HIGH"] >= alloc["LOW"]


def test_generate_buy_signals_for_empty_book():
    screened = [_score("A", 9), _score("B", 8)]
    sigs = generate_signals(screened, {s.symbol: s for s in screened}, {}, RiskParams(), max_positions=15)
    buys = [s for s in sigs if s.action == "BUY"]
    assert {s.symbol for s in buys} == {"A", "B"}


def test_stop_loss_triggers_sell():
    held = {"A": {"avg_price": 100, "quantity": 1, "last_price": 90}}
    score = _score("A", 5, price=90)  # down 10% -> beyond 5% stop
    sigs = generate_signals([], {"A": score}, held, RiskParams(stop_loss_pct=0.05))
    assert any(s.action == "SELL" and "stop-loss" in s.reason for s in sigs)


def test_take_profit_triggers_sell():
    held = {"A": {"avg_price": 100, "quantity": 1, "last_price": 130}}
    score = _score("A", 9, price=130)
    sigs = generate_signals([score], {"A": score}, held, RiskParams(take_profit_pct=0.20))
    assert any(s.action == "SELL" and "take-profit" in s.reason for s in sigs)


def test_dropped_from_screen_triggers_sell():
    held = {"A": {"avg_price": 100, "quantity": 1, "last_price": 101}}
    score = _score("A", 4, price=101)
    sigs = generate_signals([], {"A": score}, held, RiskParams())
    assert any(s.action == "SELL" and "screen" in s.reason for s in sigs)


def test_max_positions_limits_buys():
    held = {f"H{i}": {"avg_price": 100, "quantity": 1, "last_price": 100} for i in range(14)}
    # keep all held in screen so none are sold
    screened = [_score(f"H{i}", 9) for i in range(14)] + [_score("NEW", 8)]
    score_map = {s.symbol: s for s in screened}
    sigs = generate_signals(screened, score_map, held, RiskParams(), max_positions=15)
    buys = [s for s in sigs if s.action == "BUY"]
    assert len(buys) == 1  # only one free slot
