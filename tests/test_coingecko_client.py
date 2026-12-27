"""Tests for the mocked CoinGecko Demo API client."""

from __future__ import annotations

from unittest.mock import MagicMock, patch

import pytest
import requests

from cryptoflow.coingecko_client import CoinGeckoAPIError, CoinGeckoClient


def _make_response(status_code: int, payload=None, headers=None) -> MagicMock:
    resp = MagicMock()
    resp.status_code = status_code
    resp.headers = headers or {}
    resp.json.return_value = payload if payload is not None else []
    return resp


def test_client_rejects_placeholder_api_key():
    with pytest.raises(ValueError, match="placeholder"):
        CoinGeckoClient(api_key="CHANGE_ME_YOUR_COINGECKO_DEMO_API_KEY")


def test_fetch_markets_sends_single_request_with_demo_header(sample_market_records):
    session = MagicMock()
    session.get.return_value = _make_response(200, sample_market_records)

    client = CoinGeckoClient(api_key="demo-test-key-123", session=session)
    data = client.fetch_markets(["bitcoin", "ethereum"], vs_currency="usd")

    assert data == sample_market_records
    assert session.get.call_count == 1
    _, kwargs = session.get.call_args
    assert kwargs["headers"]["x-cg-demo-api-key"] == "demo-test-key-123"
    assert kwargs["params"]["vs_currency"] == "usd"
    assert kwargs["params"]["ids"] == "bitcoin,ethereum"
    assert kwargs["timeout"] == 15


def test_fetch_markets_retries_on_429_then_succeeds(sample_market_records):
    session = MagicMock()
    session.get.side_effect = [
        _make_response(429, headers={"Retry-After": "1"}),
        _make_response(200, sample_market_records),
    ]

    client = CoinGeckoClient(api_key="demo-test-key-123", session=session, max_retries=3)
    with patch("cryptoflow.coingecko_client.time.sleep") as mock_sleep:
        data = client.fetch_markets(["bitcoin", "ethereum"])

    assert data == sample_market_records
    assert session.get.call_count == 2
    mock_sleep.assert_called_once_with(1.0)


def test_fetch_markets_retries_on_network_error_and_hides_key():
    session = MagicMock()
    session.get.side_effect = requests.ConnectionError("connection reset")

    secret = "super-secret-demo-key"
    client = CoinGeckoClient(
        api_key=secret,
        session=session,
        max_retries=2,
        backoff_seconds=0.1,
    )
    with patch("cryptoflow.coingecko_client.time.sleep"):
        with pytest.raises(CoinGeckoAPIError) as exc_info:
            client.fetch_markets(["bitcoin"])

    assert secret not in str(exc_info.value)
    assert session.get.call_count == 2


def test_fetch_markets_does_not_retry_on_401():
    session = MagicMock()
    session.get.return_value = _make_response(401)

    client = CoinGeckoClient(api_key="demo-test-key-123", session=session, max_retries=4)
    with pytest.raises(CoinGeckoAPIError, match="HTTP 401"):
        client.fetch_markets(["bitcoin"])

    assert session.get.call_count == 1
