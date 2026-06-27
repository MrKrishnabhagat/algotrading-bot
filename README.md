# AlgoTrader — Low-Frequency Equity Momentum Bot

A modular algorithmic trading system for **low-frequency (daily) equity trading** on the
NIFTY 50 universe. It scrapes alternative + fundamental data, screens stocks on a composite
**technical momentum** model, sizes positions under an explicit **capital-allocation / risk**
framework, **paper-trades** the resulting signals, and emails a daily **HTML report**.

> ⚠️ **Paper trading only.** No real orders are ever placed. This is a research / portfolio
> project, not investment advice.

---

## Why this project

It consolidates four previously fragmented scripts (a momentum screener, an institutional
13F scraper, an NSE corporate-filings scraper, and a data collector) into one cohesive,
**tested**, documented Python package with a clean architecture, a CLI, a backtester, and
CI.

## Pipeline

```
                         ┌──────────────────────────────────────────────────┐
                         │                  DailyPipeline                    │
                         └──────────────────────────────────────────────────┘
   ┌────────────┐   ┌──────────────┐   ┌───────────────┐   ┌──────────────┐
   │  Universe  │──▶│ Market data  │──▶│   Momentum    │──▶│  Fundamental │
   │  (CSV)     │   │ yfinance /   │   │   scoring     │   │  tilt (13F + │
   │            │   │ synthetic    │   │ RSI ADX CCI   │   │  NSE filings)│
   └────────────┘   └──────────────┘   │ MACD ROC vol  │   └──────┬───────┘
                                        └───────────────┘          │
                                                                   ▼
   ┌────────────┐   ┌──────────────┐   ┌───────────────┐   ┌──────────────┐
   │   Email    │◀──│  HTML report │◀──│  Paper broker │◀──│   Signals +  │
   │  (SMTP /   │   │              │   │  P&L + state  │   │  risk sizing │
   │  dry-run)  │   │              │   │  (JSON)       │   │              │
   └────────────┘   └──────────────┘   └───────────────┘   └──────────────┘
```

## Features

- **Composite momentum model** — weighted blend of ROC (10/20/50), RSI, ADX, CCI, MACD
  histogram and relative volume, normalised to a 0–10 score plus a 0–4 quality score.
- **Risk-managed sizing** — total → momentum sleeve → deployable vs. reserve capital, with a
  per-name cap and rank-weighted allocation.
- **Signals + exits** — entries from the top screen; exits on stop-loss, take-profit, weak
  trend (ADX), overbought RSI, or dropping out of the screen.
- **Paper broker** — averaged entries, partial sells, realised/unrealised P&L, equity curve,
  and JSON state that persists between runs.
- **Backtester** — walk-forward rebalancing with Sharpe, CAGR, max drawdown and volatility.
- **Data scrapers** — Renaissance 13F holdings + NSE corporate filings, with pure,
  unit-tested parsing logic.
- **Email alerts** — styled HTML daily report over SMTP, with a **dry-run** mode that needs
  no credentials (writes a preview file instead).
- **Offline demo mode** — a deterministic synthetic data generator means the entire pipeline
  (and the test suite) runs with **zero network access**.

## Quickstart

```bash
pip install -e ".[dev]"          # install package + test deps

# run the whole pipeline offline with synthetic data, no email sent:
python -m algotrader.cli run --demo --dry-run

# just the momentum screen:
python -m algotrader.cli screen --demo

# a backtest:
python -m algotrader.cli backtest --demo --period 1y

# the test suite:
pytest -q
```

### Going live (real data + email)

```bash
pip install -e ".[live]"         # adds yfinance
cp .env.example .env             # then fill in SMTP creds; set EMAIL_DRY_RUN=false
python -m algotrader.cli run     # uses yfinance + sends the report
```

`.env` keys:

| Key | Purpose |
|-----|---------|
| `SMTP_HOST` / `SMTP_PORT` | SMTP server (e.g. `smtp.gmail.com` / `587`) |
| `SMTP_USER` / `SMTP_PASSWORD` | login (use a Gmail **App Password**, not your account password) |
| `ALERT_FROM` / `ALERT_TO` | sender / comma-separated recipients |
| `EMAIL_DRY_RUN` | `true` = print/save instead of send |

## Configuration

Strategy parameters live in [`config/config.yaml`](config/config.yaml): capital sleeves,
indicator weights, risk thresholds, the universe CSV, and data source. Secrets come only
from `.env`.

## Project layout

```
algotrader/
├── config.py            # YAML + .env loading
├── cli.py               # `run` / `screen` / `backtest`
├── orchestrator.py      # the daily pipeline
├── data/                # universe loader + market data (yfinance | synthetic)
├── indicators/          # pure technical-indicator functions
├── strategy/            # momentum scoring + signal generation
├── portfolio/           # risk sizing + paper broker
├── backtest/            # walk-forward engine + metrics
├── scrapers/            # institutional 13F + NSE filings
└── alerts/              # SMTP email + HTML report
tests/                   # pytest suite (53 tests, runs offline)
config/                  # config.yaml + bundled NIFTY 50 universe
scripts/run_daily.py     # entry point for cron / scheduler
```

## Scheduling

Run daily after the close (e.g. 3:45 pm IST) via cron:

```cron
45 15 * * 1-5  cd /path/to/algotrading-bot && /usr/bin/python scripts/run_daily.py
```

## Testing

`pytest -q` runs 53 tests covering indicator math (against known values), momentum scoring,
allocation, signal logic, the paper broker (incl. persistence), scraper parsing, the
backtester, email rendering, and a full end-to-end pipeline run — all offline.

## License

MIT — see [LICENSE](LICENSE).
