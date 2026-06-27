"""Tests for the backtester, email rendering, and the end-to-end pipeline."""
import numpy as np
import pandas as pd
import pytest

from algotrader.backtest.engine import Backtester, performance_metrics
from algotrader.alerts.email_notifier import EmailNotifier, build_html_report
from algotrader.config import EmailConfig
from algotrader.strategy.signals import Signal
from algotrader.strategy.momentum import StockScore


def test_performance_metrics_on_known_curve():
    curve = pd.Series([100, 110, 121])  # +10% each step
    m = performance_metrics(curve, periods_per_year=252)
    assert m["total_return_pct"] == pytest.approx(21.0, abs=1e-6)
    assert m["max_drawdown_pct"] == pytest.approx(0.0)


def test_performance_metrics_drawdown():
    curve = pd.Series([100, 120, 60])  # 50% drawdown from peak
    m = performance_metrics(curve)
    assert m["max_drawdown_pct"] == pytest.approx(-50.0)


def test_backtester_runs(universe_data):
    result = Backtester(rebalance_days=10, warmup=55).run(universe_data)
    assert result.rebalances >= 1
    assert len(result.equity_curve) > 0
    assert result.final_equity > 0
    assert "sharpe" in result.metrics


def test_backtester_raises_on_thin_data():
    tiny = {"A": pd.DataFrame({
        "Open": [1, 2], "High": [1, 2], "Low": [1, 2], "Close": [1, 2], "Volume": [1, 2]
    })}
    with pytest.raises(ValueError):
        Backtester().run(tiny)


def _score(sym, mom):
    return StockScore(sym, mom, mom, 4, 100.0, 60, 30, 0, 0, 1.5, 5, 2, True)


def test_build_html_report_contains_sections():
    summary = {"cash": 50, "positions_value": 50, "equity": 100, "realized_pnl": 0,
               "unrealized_pnl": 0, "total_return_pct": 0, "num_positions": 1}
    signals = [Signal("AAA", "BUY", "momentum 9", price=100),
               Signal("BBB", "SELL", "stop-loss", price=90)]
    screened = [_score("AAA", 9.0)]
    html = build_html_report("2026-06-27", summary, signals, screened)
    assert "AlgoTrader Daily Report" in html
    assert "AAA" in html and "BBB" in html
    assert "Buys" in html and "Sells" in html


def test_email_dry_run_writes_preview(tmp_path):
    cfg = EmailConfig(dry_run=True)
    notifier = EmailNotifier(cfg, runtime_dir=tmp_path)
    ok = notifier.send("subject", "<html>body</html>")
    assert ok is False  # dry-run never "sends"
    assert (tmp_path / "last_email.html").exists()


def test_email_unconfigured_does_not_send(tmp_path):
    cfg = EmailConfig(dry_run=False)  # no creds -> not configured
    notifier = EmailNotifier(cfg, runtime_dir=tmp_path)
    assert notifier.send("s", "<html></html>") is False


def test_full_pipeline_demo(tmp_path, monkeypatch):
    """End-to-end: orchestrator on synthetic data, dry-run email."""
    from algotrader.config import load_config
    from algotrader.orchestrator import DailyPipeline

    monkeypatch.setenv("EMAIL_DRY_RUN", "true")
    cfg = load_config()
    # redirect state + runtime into tmp
    cfg.raw.setdefault("paper", {})["state_file"] = str(tmp_path / "portfolio.json")
    result = DailyPipeline(cfg, demo=True).run()
    assert result["num_universe"] > 0
    assert result["num_scored"] > 0
    assert "summary" in result
    assert result["summary"]["equity"] > 0
