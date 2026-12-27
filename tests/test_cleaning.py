"""Tests for data cleaning and market_chart record conversion."""

from __future__ import annotations

from datetime import timezone

from cryptoflow.coingecko_client import market_chart_to_records
from cryptoflow.quality import clean_market_batch, clean_market_record


def test_clean_market_record_normalizes_fields():
    raw = {
        "id": "  Bitcoin ",
        "symbol": " btc ",
        "name": " Bitcoin ",
        "current_price": "95123.45",
        "market_cap": 1000000,
        "total_volume": 50000,
        "high_24h": 96000,
        "low_24h": 94000,
        "price_change_percentage_24h": "2.5",
        "last_updated": "2026-12-20T12:00:00Z",
    }

    cleaned = clean_market_record(raw)
    assert cleaned is not None
    assert cleaned["coin_id"] == "bitcoin"
    assert cleaned["symbol"] == "BTC"
    assert cleaned["name"] == "Bitcoin"
    assert cleaned["current_price"] == 95123.45
    assert cleaned["price_change_percentage_24h"] == 2.5
    assert cleaned["last_updated"].tzinfo == timezone.utc
    assert cleaned["raw_payload"] == raw


def test_clean_market_record_drops_bad_rows():
    assert clean_market_record({"id": "bitcoin", "current_price": -10, "last_updated": "2026-12-20T12:00:00Z"}) is None
    assert clean_market_record({"id": "bitcoin", "current_price": 0, "last_updated": "2026-12-20T12:00:00Z"}) is None
    assert clean_market_record({"id": "bitcoin", "current_price": None, "last_updated": "2026-12-20T12:00:00Z"}) is None
    assert clean_market_record({"id": "", "current_price": 100, "last_updated": "2026-12-20T12:00:00Z"}) is None
    assert clean_market_record({"id": "bitcoin", "current_price": 100, "last_updated": "not-a-date"}) is None
    assert clean_market_record({"id": "bitcoin", "current_price": float("nan"), "last_updated": "2026-12-20T12:00:00Z"}) is None


def test_clean_market_batch_removes_duplicates(sample_market_records):
    duplicate = dict(sample_market_records[0])
    duplicate["current_price"] = 99999.0  # same (coin_id, last_updated)
    bad = {"id": "solana", "current_price": -5, "last_updated": "2026-12-20T12:00:00Z"}

    cleaned = clean_market_batch([sample_market_records[0], duplicate, bad, sample_market_records[1]])
    assert len(cleaned) == 2
    assert cleaned[0]["coin_id"] == "bitcoin"
    assert cleaned[0]["current_price"] == 95000.5
    assert cleaned[1]["coin_id"] == "ethereum"


def test_market_chart_to_records_converts_payload():
    payload = {
        "prices": [[1766232000000, 95000.0], [1766235600000, 95250.0]],
        "market_caps": [[1766232000000, 1.8e12], [1766235600000, 1.81e12]],
        "total_volumes": [[1766232000000, 4.0e10], [1766235600000, 4.1e10]],
    }

    records = market_chart_to_records("bitcoin", "BTC", "Bitcoin", payload)
    assert len(records) == 2
    assert records[0]["id"] == "bitcoin"
    assert records[0]["symbol"] == "BTC"
    assert records[0]["current_price"] == 95000.0
    assert records[0]["market_cap"] == 1.8e12
    assert records[0]["total_volume"] == 4.0e10
    assert records[0]["source"] == "market_chart_backfill"
    assert records[0]["last_updated"].endswith("+00:00")
