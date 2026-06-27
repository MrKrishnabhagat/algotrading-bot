"""Institutional 13F holdings scraper (e.g. Renaissance Technologies).

Refactored from scrapers/scraper.py. The parsing logic is split into a pure
function `parse_holdings_text` so it can be unit-tested without network access.
The fetched signal is a set of tickers with notably increased positions, used as
a light fundamental tilt on top of the momentum screen.
"""
from __future__ import annotations

import logging
import re
from dataclasses import dataclass
from typing import List, Optional

logger = logging.getLogger(__name__)

DEFAULT_URL = (
    "https://www.holdingschannel.com/all/"
    "stocks-held-by-renaissance-technologies-llc/"
)

_HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
        "(KHTML, like Gecko) Chrome/120.0 Safari/537.36"
    ),
    "Accept-Language": "en-US,en;q=0.9",
}

# Entity  Amount  Change  PositionSize($000s)
_HOLDINGS_RE = re.compile(
    r"([A-Z][A-Z\s&.\-]{1,40}?(?:INC|CORP|LLC|LTD|CO|SA|PLC)?)\s+"
    r"(\d{1,3}(?:,\d{3})*)\s+"
    r"([+\-]?\d{1,3}(?:,\d{3})*)\s+"
    r"\$(\d{1,3}(?:,\d{3})*)"
)


@dataclass
class Holding:
    entity: str
    amount: int
    change: int
    position_size: int

    @property
    def is_new_or_increased(self) -> bool:
        return self.change > 0


def _to_int(text: str) -> int:
    try:
        return int(text.replace(",", "").replace("+", ""))
    except ValueError:
        return 0


def parse_holdings_text(text: str) -> List[Holding]:
    """Extract holdings from the page's text content. Pure / offline-testable."""
    holdings: List[Holding] = []
    seen: set[str] = set()
    for entity, amount, change, position in _HOLDINGS_RE.findall(text):
        name = entity.strip()
        amt = _to_int(amount)
        if not name or len(name) < 2 or amt == 0 or name in seen:
            continue
        seen.add(name)
        holdings.append(
            Holding(entity=name, amount=amt, change=_to_int(change), position_size=_to_int(position))
        )
    return holdings


class InstitutionalScraper:
    def __init__(self, url: str = DEFAULT_URL, timeout: int = 30):
        self.url = url
        self.timeout = timeout

    def fetch(self) -> Optional[List[Holding]]:
        """Fetch + parse live holdings. Returns None on failure (never raises)."""
        try:
            import requests
            from bs4 import BeautifulSoup

            resp = requests.get(self.url, headers=_HEADERS, timeout=self.timeout)
            resp.raise_for_status()
            text = BeautifulSoup(resp.text, "html.parser").get_text()
            holdings = parse_holdings_text(text)
            logger.info("Institutional scrape: %d holdings parsed", len(holdings))
            return holdings
        except Exception as exc:  # pragma: no cover - network path
            logger.warning("Institutional scrape failed: %s", exc)
            return None

    def increased_tickers(self, holdings: Optional[List[Holding]] = None) -> set[str]:
        """Set of short (ticker-like) entities with increased positions."""
        holdings = holdings if holdings is not None else (self.fetch() or [])
        return {
            h.entity for h in holdings
            if h.is_new_or_increased and len(h.entity) <= 5 and h.entity.isupper()
        }
