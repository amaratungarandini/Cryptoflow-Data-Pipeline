"""Shared pytest fixtures for CryptoFlow tests."""

from __future__ import annotations

import pytest


@pytest.fixture
def sample_market_records() -> list[dict]:
    """Return a small, valid sample mimicking CoinGecko /coins/markets."""
    return [
        {
            "id": "bitcoin",
            "symbol": "btc",
            "name": "Bitcoin",
            "current_price": 95000.5,
            "market_cap": 1_880_000_000_000,
            "total_volume": 45_000_000_000,
            "high_24h": 96200.0,
            "low_24h": 93800.0,
            "price_change_percentage_24h": 1.45,
            "last_updated": "2026-12-20T12:00:00.000Z",
        },
        {
            "id": "ethereum",
            "symbol": "eth",
            "name": "Ethereum",
            "current_price": 3400.25,
            "market_cap": 410_000_000_000,
            "total_volume": 18_500_000_000,
            "high_24h": 3450.0,
            "low_24h": 3320.0,
            "price_change_percentage_24h": -0.82,
            "last_updated": "2026-12-20T12:00:00.000Z",
        },
    ]
