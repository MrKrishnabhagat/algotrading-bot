"""Tests for the paper-trading engine."""
import pytest

from algotrader.portfolio.paper_broker import PaperBroker


def test_buy_reduces_cash_and_opens_position():
    b = PaperBroker(starting_cash=100)
    b.buy("AAA", capital=50, price=10)
    assert "AAA" in b.positions
    assert b.positions["AAA"].quantity == pytest.approx(5)
    assert b.cash == pytest.approx(50)


def test_buy_capped_at_available_cash():
    b = PaperBroker(starting_cash=30)
    b.buy("AAA", capital=50, price=10)  # only 30 cash available
    assert b.cash == pytest.approx(0, abs=1e-9)
    assert b.positions["AAA"].quantity == pytest.approx(3)


def test_averaging_into_position():
    b = PaperBroker(starting_cash=100)
    b.buy("AAA", capital=10, price=10)   # 1 share @ 10
    b.buy("AAA", capital=20, price=20)   # 1 share @ 20
    pos = b.positions["AAA"]
    assert pos.quantity == pytest.approx(2)
    assert pos.avg_price == pytest.approx(15)


def test_sell_realizes_pnl_and_closes():
    b = PaperBroker(starting_cash=100)
    b.buy("AAA", capital=50, price=10)   # 5 @ 10
    b.sell("AAA", price=12)              # +2 per share * 5 = +10
    assert "AAA" not in b.positions
    assert b.realized_pnl == pytest.approx(10)
    assert b.cash == pytest.approx(110)


def test_partial_sell():
    b = PaperBroker(starting_cash=100)
    b.buy("AAA", capital=50, price=10)   # 5 shares
    b.sell("AAA", price=10, quantity=2)
    assert b.positions["AAA"].quantity == pytest.approx(3)


def test_equity_and_return():
    b = PaperBroker(starting_cash=100)
    b.buy("AAA", capital=100, price=10)  # 10 shares
    b.mark_to_market({"AAA": 11})
    assert b.equity() == pytest.approx(110)
    assert b.total_return_pct() == pytest.approx(10)


def test_sell_nonexistent_returns_none():
    b = PaperBroker(starting_cash=100)
    assert b.sell("ZZZ", price=10) is None


def test_persistence_roundtrip(tmp_path):
    state = tmp_path / "state.json"
    b = PaperBroker(starting_cash=100, state_file=state)
    b.buy("AAA", capital=40, price=8)
    b.buy("BBB", capital=30, price=15)
    b.save()

    b2 = PaperBroker.load(state)
    assert b2.cash == pytest.approx(b.cash)
    assert set(b2.positions) == {"AAA", "BBB"}
    assert b2.positions["AAA"].avg_price == pytest.approx(8)
    assert len(b2.trades) == 2


def test_summary_keys():
    b = PaperBroker(starting_cash=100)
    s = b.summary()
    for k in ["cash", "equity", "realized_pnl", "unrealized_pnl", "total_return_pct", "num_positions"]:
        assert k in s
