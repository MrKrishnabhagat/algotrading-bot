# Resume notes — AlgoTrader

Drop-in bullets and talking points for your CV / interviews. Edit the numbers to taste.

## One-line description

> Built a modular, test-driven algorithmic trading system (Python) that screens NIFTY-50
> equities on a composite technical-momentum model, sizes positions under a risk framework,
> paper-trades the signals, backtests them, and emails a daily HTML report.

## Resume bullets

- Designed and built a **low-frequency algorithmic trading bot** in Python that ingests
  market + alternative data, ranks a 50-stock universe on a composite momentum model
  (RSI, ADX, CCI, MACD, ROC, relative volume) and generates daily buy/sell signals.
- Implemented an explicit **capital-allocation and risk-management** layer (capital sleeves,
  per-name caps, rank-weighted sizing, stop-loss / take-profit / trend-decay exits).
- Wrote a **paper-trading engine** with averaged entries, partial exits, realised/unrealised
  P&L tracking, and JSON state persistence across runs.
- Built a **walk-forward backtester** reporting Sharpe ratio, CAGR, maximum drawdown and
  annualised volatility.
- Integrated **web scrapers** (institutional 13F holdings + NSE corporate filings) as a
  fundamental tilt, with pure, unit-tested parsing logic.
- Added **automated email reporting** (styled HTML over SMTP) with a credential-free
  dry-run mode.
- Achieved a **53-test pytest suite** with a deterministic synthetic-data mode so the entire
  pipeline and CI run **fully offline**; wired up **GitHub Actions** across Python 3.9–3.12.

## Architecture talking points

- **Separation of concerns**: indicators (pure functions) → strategy → portfolio/risk →
  execution (paper broker) → alerts, each independently testable.
- **Graceful degradation**: live data via `yfinance` with automatic fallback to a synthetic
  generator, so a missing network or API never breaks a run.
- **Config vs. secrets**: strategy params in `config.yaml`, secrets only in `.env`.
- **Testability as a design driver**: scraper *parsing* split from *fetching*; email *render*
  split from *send*; data source pluggable — so 100% of logic is testable without I/O.

## Likely interview questions & answers

- *"Is this real money?"* — No, it's a paper-trading research project; execution is simulated
  against real/observed prices. Going live would mean swapping the paper broker for a broker
  API adapter (the interface is already isolated).
- *"How is the momentum score computed?"* — A weighted sum of normalised indicators mapped to
  a 0–10 scale, plus a 0–4 quality gate (strong ADX, bullish MACD, positive ROC, healthy
  volume). Weights are configurable.
- *"How would you avoid overfitting?"* — Parameters are few and economically motivated; the
  backtester supports walk-forward rebalancing for out-of-sample evaluation; next step would
  be parameter-stability and transaction-cost / slippage modelling.

## Suggested next steps (good to mention as "future work")

- Transaction costs, slippage and market-impact modelling in the backtester.
- Benchmark-relative metrics (alpha/beta vs. NIFTY) and a sector-neutral variant.
- A broker-API execution adapter behind the existing interface.
- Walk-forward parameter optimisation with stability checks.
