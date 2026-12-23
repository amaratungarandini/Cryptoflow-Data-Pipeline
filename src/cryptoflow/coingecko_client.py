"""Client for the CoinGecko Demo API.

Uses the /coins/markets endpoint so all 20 coins are fetched in ONE API call.
Includes request timeouts and retry with waiting time for HTTP 429 and
temporary network errors. API keys are never written to logs.
"""

from __future__ import annotations

import logging
import time
from datetime import datetime, timezone
from typing import Any

import requests

logger = logging.getLogger(__name__)


class CoinGeckoAPIError(RuntimeError):
    """Raised when the CoinGecko API request fails after retries."""


class CoinGeckoClient:
    """Simple, beginner-friendly client for CoinGecko API v3 (Demo plan)."""

    def __init__(
        self,
        api_key: str,
        base_url: str = "https://api.coingecko.com/api/v3",
        timeout_seconds: int = 15,
        max_retries: int = 4,
        backoff_seconds: float = 2.0,
        session: requests.Session | None = None,
    ) -> None:
        if not api_key or api_key.startswith("CHANGE_ME"):
            raise ValueError(
                "COINGECKO_API_KEY is missing or still a placeholder. "
                "Set a valid Demo API key in your .env file."
            )
        self.base_url = base_url.rstrip("/")
        self.timeout_seconds = timeout_seconds
        self.max_retries = max_retries
        self.backoff_seconds = backoff_seconds
        self.session = session or requests.Session()
        # Send the Demo API key in the official header; never log headers.
        self._headers = {
            "x-cg-demo-api-key": api_key,
            "Accept": "application/json",
        }

    def _get(self, path: str, params: dict[str, Any]) -> Any:
        """Perform a GET request with retry and waiting time."""
        url = f"{self.base_url}/{path.lstrip('/')}"
        last_error: str = "Unknown error"

        for attempt in range(1, self.max_retries + 1):
            try:
                response = self.session.get(
                    url,
                    params=params,
                    headers=self._headers,
                    timeout=self.timeout_seconds,
                )
            except requests.RequestException as exc:
                last_error = f"Network error: {type(exc).__name__}"
                if attempt < self.max_retries:
                    wait_time = self.backoff_seconds * (2 ** (attempt - 1))
                    logger.warning(
                        "CoinGecko request failed (%s) on attempt %d/%d. Waiting %.1fs.",
                        last_error,
                        attempt,
                        self.max_retries,
                        wait_time,
                    )
                    time.sleep(wait_time)
                    continue
                raise CoinGeckoAPIError(
                    f"CoinGecko request to {path} failed after {self.max_retries} attempts: {last_error}"
                ) from exc

            if response.status_code == 200:
                return response.json()

            # Retry on HTTP 429 (rate limit) and temporary 5xx server errors
            if response.status_code == 429 or 500 <= response.status_code < 600:
                last_error = f"HTTP {response.status_code}"
                retry_after = response.headers.get("Retry-After")
                if retry_after and retry_after.isdigit():
                    wait_time = float(retry_after)
                else:
                    wait_time = self.backoff_seconds * (2 ** (attempt - 1))

                if attempt < self.max_retries:
                    logger.warning(
                        "CoinGecko returned %s on attempt %d/%d for %s. Waiting %.1fs.",
                        last_error,
                        attempt,
                        self.max_retries,
                        path,
                        wait_time,
                    )
                    time.sleep(wait_time)
                    continue

                raise CoinGeckoAPIError(
                    f"CoinGecko request to {path} failed after {self.max_retries} attempts: {last_error}"
                )

            # For client errors like 401/403/404, do not retry endlessly.
            raise CoinGeckoAPIError(
                f"CoinGecko request to {path} failed with HTTP {response.status_code}."
            )

        raise CoinGeckoAPIError(
            f"CoinGecko request to {path} failed after {self.max_retries} attempts: {last_error}"
        )

    def fetch_markets(
        self,
        coin_ids: list[str],
        vs_currency: str = "usd",
    ) -> list[dict[str, Any]]:
        """Fetch current market data for ALL coins in ONE API call.

        API cost: 1 call total regardless of how many coin IDs (up to 250).
        """
        if not coin_ids:
            raise ValueError("coin_ids cannot be empty")

        params = {
            "vs_currency": vs_currency,
            "ids": ",".join(coin_ids),
            "order": "market_cap_desc",
            "per_page": min(len(coin_ids), 250),
            "page": 1,
            "sparkline": "false",
        }
        logger.info("Fetching /coins/markets for %d coins in 1 API call.", len(coin_ids))
        data = self._get("coins/markets", params=params)
        if not isinstance(data, list):
            raise CoinGeckoAPIError("Unexpected response format from /coins/markets (expected list).")
        logger.info("Received %d coin records from CoinGecko.", len(data))
        return data

    def fetch_market_chart(
        self,
        coin_id: str,
        days: int = 30,
        vs_currency: str = "usd",
    ) -> dict[str, Any]:
        """Fetch historical prices for one coin using /coins/{id}/market_chart.

        API cost: 1 call per coin. For 20 coins, a full backfill uses 20 calls.
        Demo API supports up to 365 days and auto-selects hourly data for 2-90 days.
        """
        params = {
            "vs_currency": vs_currency,
            "days": str(days),
        }
        logger.info("Fetching /coins/%s/market_chart (days=%d).", coin_id, days)
        data = self._get(f"coins/{coin_id}/market_chart", params=params)
        if not isinstance(data, dict):
            raise CoinGeckoAPIError(
                f"Unexpected response format from /coins/{coin_id}/market_chart."
            )
        return data


def market_chart_to_records(
    coin_id: str,
    symbol: str,
    name: str,
    chart_payload: dict[str, Any],
) -> list[dict[str, Any]]:
    """Convert /coins/{id}/market_chart output into /coins/markets-style dicts.

    This allows backfill data to go through the exact same cleaner and loader
    as live 10-minute snapshots.
    """
    prices = chart_payload.get("prices") or []
    market_caps = {int(ts): val for ts, val in (chart_payload.get("market_caps") or [])}
    volumes = {int(ts): val for ts, val in (chart_payload.get("total_volumes") or [])}

    records: list[dict[str, Any]] = []
    for entry in prices:
        if not isinstance(entry, (list, tuple)) or len(entry) != 2:
            continue
        ts_ms, price = entry
        ts_int = int(ts_ms)
        last_updated = datetime.fromtimestamp(ts_int / 1000.0, tz=timezone.utc).isoformat()
        records.append(
            {
                "id": coin_id,
                "symbol": symbol or coin_id[:5],
                "name": name or coin_id.replace("-", " ").title(),
                "current_price": price,
                "market_cap": market_caps.get(ts_int),
                "total_volume": volumes.get(ts_int),
                "high_24h": None,
                "low_24h": None,
                "price_change_percentage_24h": None,
                "last_updated": last_updated,
                "source": "market_chart_backfill",
            }
        )
    return records
