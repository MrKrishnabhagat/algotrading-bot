"""Paper-trading engine: positions, fills, realised/unrealised P&L, persistence.

No real orders are ever placed. State is a JSON file so runs are stateful across
invocations (a daily cron can pick up yesterday's book).
"""
from __future__ import annotations

import json
import logging
from dataclasses import asdict, dataclass, field
from datetime import datetime, timezone
from pathlib import Path
from typing import Dict, List, Optional

logger = logging.getLogger(__name__)


@dataclass
class Position:
    symbol: str
    quantity: float
    avg_price: float
    opened_at: str
    last_price: float = 0.0

    def market_value(self, price: Optional[float] = None) -> float:
        return self.quantity * (price if price is not None else self.last_price)

    def unrealized_pnl(self, price: Optional[float] = None) -> float:
        p = price if price is not None else self.last_price
        return (p - self.avg_price) * self.quantity


@dataclass
class Trade:
    timestamp: str
    symbol: str
    action: str
    quantity: float
    price: float
    cash_after: float
    reason: str = ""


class PaperBroker:
    def __init__(self, starting_cash: float = 100.0, state_file: str | Path | None = None):
        self.starting_cash = starting_cash
        self.cash = starting_cash
        self.positions: Dict[str, Position] = {}
        self.trades: List[Trade] = []
        self.realized_pnl = 0.0
        self.state_file = Path(state_file) if state_file else None

    # --- trading ops -------------------------------------------------------
    def buy(self, symbol: str, capital: float, price: float, reason: str = "") -> Optional[Trade]:
        if price <= 0 or capital <= 0:
            return None
        capital = min(capital, self.cash)
        qty = capital / price
        if qty <= 0:
            return None
        if symbol in self.positions:
            pos = self.positions[symbol]
            new_qty = pos.quantity + qty
            pos.avg_price = (pos.avg_price * pos.quantity + price * qty) / new_qty
            pos.quantity = new_qty
            pos.last_price = price
        else:
            self.positions[symbol] = Position(
                symbol=symbol, quantity=qty, avg_price=price,
                opened_at=_now(), last_price=price,
            )
        self.cash -= qty * price
        return self._record("BUY", symbol, qty, price, reason)

    def sell(self, symbol: str, price: float, quantity: Optional[float] = None, reason: str = "") -> Optional[Trade]:
        pos = self.positions.get(symbol)
        if pos is None or price <= 0:
            return None
        qty = pos.quantity if quantity is None else min(quantity, pos.quantity)
        self.realized_pnl += (price - pos.avg_price) * qty
        self.cash += qty * price
        pos.quantity -= qty
        pos.last_price = price
        if pos.quantity <= 1e-9:
            del self.positions[symbol]
        return self._record("SELL", symbol, qty, price, reason)

    # --- valuation ---------------------------------------------------------
    def mark_to_market(self, prices: Dict[str, float]) -> None:
        for sym, pos in self.positions.items():
            if sym in prices and prices[sym] > 0:
                pos.last_price = prices[sym]

    def positions_value(self) -> float:
        return sum(p.market_value() for p in self.positions.values())

    def equity(self) -> float:
        return self.cash + self.positions_value()

    def unrealized_pnl(self) -> float:
        return sum(p.unrealized_pnl() for p in self.positions.values())

    def total_return_pct(self) -> float:
        if self.starting_cash == 0:
            return 0.0
        return (self.equity() - self.starting_cash) / self.starting_cash * 100.0

    def summary(self) -> dict:
        return {
            "cash": round(self.cash, 4),
            "positions_value": round(self.positions_value(), 4),
            "equity": round(self.equity(), 4),
            "realized_pnl": round(self.realized_pnl, 4),
            "unrealized_pnl": round(self.unrealized_pnl(), 4),
            "total_return_pct": round(self.total_return_pct(), 4),
            "num_positions": len(self.positions),
        }

    # --- persistence -------------------------------------------------------
    def _record(self, action, symbol, qty, price, reason) -> Trade:
        t = Trade(_now(), symbol, action, round(qty, 6), round(price, 4), round(self.cash, 4), reason)
        self.trades.append(t)
        logger.info("%s %s qty=%.4f @ %.2f (%s)", action, symbol, qty, price, reason)
        return t

    def to_dict(self) -> dict:
        return {
            "starting_cash": self.starting_cash,
            "cash": self.cash,
            "realized_pnl": self.realized_pnl,
            "positions": {s: asdict(p) for s, p in self.positions.items()},
            "trades": [asdict(t) for t in self.trades],
        }

    def save(self, path: str | Path | None = None) -> None:
        target = Path(path) if path else self.state_file
        if not target:
            return
        target.parent.mkdir(parents=True, exist_ok=True)
        with open(target, "w", encoding="utf-8") as fh:
            json.dump(self.to_dict(), fh, indent=2)

    @classmethod
    def load(cls, path: str | Path, starting_cash: float = 100.0) -> "PaperBroker":
        path = Path(path)
        broker = cls(starting_cash=starting_cash, state_file=path)
        if not path.exists():
            return broker
        with open(path, "r", encoding="utf-8") as fh:
            data = json.load(fh)
        broker.starting_cash = data.get("starting_cash", starting_cash)
        broker.cash = data.get("cash", broker.starting_cash)
        broker.realized_pnl = data.get("realized_pnl", 0.0)
        broker.positions = {s: Position(**p) for s, p in data.get("positions", {}).items()}
        broker.trades = [Trade(**t) for t in data.get("trades", [])]
        return broker


def _now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")
