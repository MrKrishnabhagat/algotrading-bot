"""Command-line interface for AlgoTrader.

Examples:
    python -m algotrader.cli run --demo --dry-run
    python -m algotrader.cli backtest --demo
    python -m algotrader.cli screen --demo
"""
from __future__ import annotations

import argparse
import logging
import os
import sys

from .config import load_config
from .data.market_data import get_price_data
from .data.universe import load_universe, symbols as universe_symbols


def _setup_logging(verbose: bool) -> None:
    logging.basicConfig(
        level=logging.DEBUG if verbose else logging.INFO,
        format="%(asctime)s %(levelname)-7s %(name)s: %(message)s",
        datefmt="%H:%M:%S",
    )


def _load(cfg_path):
    return load_config(cfg_path)


def cmd_run(args) -> int:
    from .orchestrator import DailyPipeline

    if args.dry_run:
        os.environ["EMAIL_DRY_RUN"] = "true"
    cfg = _load(args.config)
    result = DailyPipeline(cfg, demo=args.demo).run()
    s = result["summary"]
    print("\n=== AlgoTrader daily run ===")
    print(f"Universe: {result['num_universe']} | scored: {result['num_scored']}")
    print(f"Equity {s['equity']:.2f} | cash {s['cash']:.2f} | positions {s['num_positions']} "
          f"| return {s['total_return_pct']:+.2f}%")
    buys = [x for x in result["signals"] if x.action == "BUY"]
    sells = [x for x in result["signals"] if x.action == "SELL"]
    print(f"Signals: {len(buys)} BUY, {len(sells)} SELL")
    for x in buys[:10]:
        print(f"  BUY  {x.symbol:<12} {x.reason}")
    for x in sells[:10]:
        print(f"  SELL {x.symbol:<12} {x.reason}")
    print(f"Email sent: {result['email_sent']} (dry-run writes preview to data/runtime/last_email.html)")
    return 0


def cmd_screen(args) -> int:
    from .strategy.momentum import MomentumStrategy

    cfg = _load(args.config)
    uni = load_universe(cfg.path(cfg.section("universe", "csv", default="config/nifty50.csv")))
    syms = universe_symbols(uni)
    source = "synthetic" if args.demo else cfg.section("data", "source", default="yfinance")
    data = get_price_data(syms, period=cfg.section("data", "period", default="6mo"), source=source)
    scores = MomentumStrategy().rank_universe(data)
    print(f"\n{'#':<3}{'Symbol':<14}{'Score':<8}{'Quality':<9}{'RSI':<7}{'ADX':<7}{'Price':<10}")
    print("-" * 60)
    for i, s in enumerate(scores[:20]):
        print(f"{i+1:<3}{s.symbol:<14}{s.momentum_score:<8.1f}{str(s.quality_score)+'/4':<9}"
              f"{s.rsi:<7.0f}{s.adx:<7.0f}{s.price:<10.2f}")
    return 0


def cmd_backtest(args) -> int:
    from .backtest.engine import Backtester
    from .portfolio.risk import CapitalPlan

    cfg = _load(args.config)
    uni = load_universe(cfg.path(cfg.section("universe", "csv", default="config/nifty50.csv")))
    syms = universe_symbols(uni)
    source = "synthetic" if args.demo else cfg.section("data", "source", default="yfinance")
    data = get_price_data(syms, period=args.period, source=source)
    plan = CapitalPlan.from_config(total=cfg.section("capital", "total", default=100.0))
    result = Backtester(plan=plan, rebalance_days=args.rebalance).run(data)
    print("\n=== Backtest ===")
    print(f"Rebalances: {result.rebalances} | final equity: {result.final_equity:.2f}")
    for k, v in result.metrics.items():
        print(f"  {k:<20} {v}")
    return 0


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(prog="algotrader", description="Low-frequency momentum + fundamentals trading bot")
    p.add_argument("--config", default=None, help="path to config.yaml")
    p.add_argument("--verbose", action="store_true")
    sub = p.add_subparsers(dest="command", required=True)

    r = sub.add_parser("run", help="run the full daily pipeline")
    r.add_argument("--demo", action="store_true", help="use synthetic offline data")
    r.add_argument("--dry-run", action="store_true", help="don't send email; save preview")
    r.set_defaults(func=cmd_run)

    sc = sub.add_parser("screen", help="print momentum screen only")
    sc.add_argument("--demo", action="store_true")
    sc.set_defaults(func=cmd_screen)

    b = sub.add_parser("backtest", help="run a historical backtest")
    b.add_argument("--demo", action="store_true")
    b.add_argument("--period", default="1y")
    b.add_argument("--rebalance", type=int, default=10, help="rebalance interval in trading days")
    b.set_defaults(func=cmd_backtest)
    return p


def main(argv=None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    _setup_logging(getattr(args, "verbose", False))
    return args.func(args)


if __name__ == "__main__":
    sys.exit(main())
