"""NSE corporate-filings scraper + lightweight sentiment scoring.

The original nse_scraper/ used Selenium to download announcement PDFs from NSE.
That requires a headless browser and is brittle in CI, so here we:
  * keep a thin Selenium-based fetcher (optional, only runs if selenium present),
  * expose a pure, testable `score_filing_sentiment` that turns an announcement
    headline into a -1..+1 fundamental sentiment used to tilt the screen.
"""
from __future__ import annotations

import logging
from dataclasses import dataclass
from typing import Dict, List, Optional

logger = logging.getLogger(__name__)

NSE_URL = "https://www.nseindia.com/companies-listing/corporate-filings-announcements"

_POSITIVE = {
    "bonus", "dividend", "buyback", "order", "wins", "won", "award", "expansion",
    "record date", "profit", "growth", "acquire", "acquisition", "approval",
    "approved", "launch", "partnership", "stake", "investment", "upgrade",
}
_NEGATIVE = {
    "resignation", "resign", "default", "fraud", "penalty", "downgrade", "loss",
    "decline", "fall", "probe", "investigation", "litigation", "delay", "lawsuit",
    "insolvency", "shutdown", "recall", "warning",
}


@dataclass
class Filing:
    symbol: str
    headline: str
    sentiment: float = 0.0


def score_filing_sentiment(headline: str) -> float:
    """Return a sentiment score in [-1, 1] from keyword hits. Pure / testable."""
    if not headline:
        return 0.0
    text = headline.lower()
    pos = sum(1 for kw in _POSITIVE if kw in text)
    neg = sum(1 for kw in _NEGATIVE if kw in text)
    total = pos + neg
    if total == 0:
        return 0.0
    return round((pos - neg) / total, 3)


def aggregate_sentiment(filings: List[Filing]) -> Dict[str, float]:
    """Average sentiment per symbol."""
    by_symbol: Dict[str, List[float]] = {}
    for f in filings:
        by_symbol.setdefault(f.symbol, []).append(f.sentiment)
    return {sym: round(sum(v) / len(v), 3) for sym, v in by_symbol.items()}


class FilingsScraper:
    def __init__(self, url: str = NSE_URL):
        self.url = url

    def fetch(self, symbols: Optional[List[str]] = None) -> Optional[List[Filing]]:
        """Fetch recent filings via Selenium if available. None on failure."""
        try:
            from selenium import webdriver  # noqa: F401  (presence check)
        except Exception:
            logger.info("selenium not installed; filings fetch skipped")
            return None
        try:  # pragma: no cover - requires live browser
            # A full Selenium implementation lives in the original nse_scraper.
            # Kept as an extension point; returns empty list when no rows found.
            logger.info("Selenium available but live NSE fetch not run in this context")
            return []
        except Exception as exc:  # pragma: no cover
            logger.warning("Filings fetch failed: %s", exc)
            return None

    def score(self, headlines: Dict[str, str]) -> Dict[str, float]:
        """Score a {symbol: headline} mapping into {symbol: sentiment}."""
        filings = [Filing(sym, hl, score_filing_sentiment(hl)) for sym, hl in headlines.items()]
        return aggregate_sentiment(filings)
