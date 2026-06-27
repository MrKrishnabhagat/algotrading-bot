"""Tests for scraper parsing logic (offline, no network)."""
from algotrader.scrapers.institutional import parse_holdings_text, Holding
from algotrader.scrapers.filings import score_filing_sentiment, aggregate_sentiment, Filing


def test_parse_holdings_extracts_rows():
    text = "AAPL 1,000,000 +50,000 $250,000 MSFT 800,000 -10,000 $180,000"
    holdings = parse_holdings_text(text)
    syms = {h.entity for h in holdings}
    assert "AAPL" in syms and "MSFT" in syms
    aapl = next(h for h in holdings if h.entity == "AAPL")
    assert aapl.amount == 1_000_000
    assert aapl.change == 50_000
    assert aapl.is_new_or_increased


def test_parse_holdings_skips_zero_amount():
    text = "ZERO 0 +0 $0 GOOD 500 +100 $50"
    holdings = parse_holdings_text(text)
    assert all(h.entity != "ZERO" for h in holdings)


def test_parse_holdings_dedupes():
    text = "AAPL 100 +5 $10 AAPL 100 +5 $10"
    holdings = parse_holdings_text(text)
    assert len([h for h in holdings if h.entity == "AAPL"]) == 1


def test_holding_increased_flag():
    assert Holding("X", 10, 5, 1).is_new_or_increased is True
    assert Holding("X", 10, -5, 1).is_new_or_increased is False


def test_filing_sentiment_positive():
    assert score_filing_sentiment("Company announces bonus and dividend") > 0


def test_filing_sentiment_negative():
    assert score_filing_sentiment("Director resignation amid fraud probe") < 0


def test_filing_sentiment_neutral():
    assert score_filing_sentiment("Board meeting intimation") == 0.0
    assert score_filing_sentiment("") == 0.0


def test_aggregate_sentiment_averages():
    filings = [Filing("A", "x", 1.0), Filing("A", "y", -1.0), Filing("B", "z", 0.5)]
    agg = aggregate_sentiment(filings)
    assert agg["A"] == 0.0
    assert agg["B"] == 0.5
