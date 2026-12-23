"""Data cleaning and data quality checks for CryptoFlow."""

from __future__ import annotations

import logging
from datetime import datetime, timezone
from decimal import Decimal, InvalidOperation
from typing import Any

logger = logging.getLogger(__name__)


class DataQualityError(ValueError):
    """Raised when an incoming API batch fails quality checks."""


def _to_float_or_none(value: Any) -> float | None:
    """Safely convert a numeric value to float, returning None if invalid."""
    if value is None or isinstance(value, bool):
        return None
    try:
        num = Decimal(str(value))
    except (InvalidOperation, ValueError, TypeError):
        return None
    if num.is_nan() or num.is_infinite():
        return None
    return float(num)


def _parse_utc_timestamp(value: Any) -> datetime | None:
    """Parse an ISO 8601 timestamp string into a timezone-aware UTC datetime."""
    if not value:
        return None
    if isinstance(value, datetime):
        return value if value.tzinfo else value.replace(tzinfo=timezone.utc)
    if not isinstance(value, str):
        return None
    text = value.strip()
    if text.endswith("Z"):
        text = text[:-1] + "+00:00"
    try:
        parsed = datetime.fromisoformat(text)
    except ValueError:
        return None
    return parsed.astimezone(timezone.utc) if parsed.tzinfo else parsed.replace(tzinfo=timezone.utc)


def clean_market_record(record: dict[str, Any]) -> dict[str, Any] | None:
    """Clean a single CoinGecko market record.

    Returns None when a row is missing required fields (coin_id, last_updated)
    or has an unusable price (None or <= 0).
    """
    if not isinstance(record, dict):
        return None

    coin_id = str(record.get("id") or "").strip().lower()
    symbol = str(record.get("symbol") or "").strip().upper()
    name = str(record.get("name") or "").strip()
    current_price = _to_float_or_none(record.get("current_price"))
    last_updated = _parse_utc_timestamp(record.get("last_updated"))

    if not coin_id or last_updated is None:
        return None
    if current_price is None or current_price <= 0:
        return None

    return {
        "coin_id": coin_id,
        "symbol": symbol or coin_id.upper()[:10],
        "name": name or coin_id.replace("-", " ").title(),
        "current_price": current_price,
        "market_cap": _to_float_or_none(record.get("market_cap")),
        "total_volume": _to_float_or_none(record.get("total_volume")),
        "high_24h": _to_float_or_none(record.get("high_24h")),
        "low_24h": _to_float_or_none(record.get("low_24h")),
        "price_change_percentage_24h": _to_float_or_none(
            record.get("price_change_percentage_24h")
        ),
        "last_updated": last_updated,
        "raw_payload": record,
    }


def clean_market_batch(records: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Clean a list of API records, removing bad rows and duplicates.

    Duplicates are matched on (coin_id, last_updated). The first valid row wins.
    """
    cleaned: list[dict[str, Any]] = []
    seen_keys: set[tuple[str, datetime]] = set()
    dropped = 0

    for record in records:
        row = clean_market_record(record)
        if row is None:
            dropped += 1
            continue
        key = (row["coin_id"], row["last_updated"])
        if key in seen_keys:
            dropped += 1
            continue
        seen_keys.add(key)
        cleaned.append(row)

    if dropped:
        logger.info("Cleaning dropped %d invalid or duplicate rows.", dropped)
    return cleaned


def validate_market_batch(
    records: list[dict[str, Any]],
    expected_coin_ids: list[str],
) -> dict[str, Any]:
    """Run data quality checks on a raw CoinGecko /coins/markets batch.

    Checks:
      1. Response is not empty.
      2. No coin has a missing, zero, or negative price.
      3. All expected coins from config/coins.yml are present.

    Raises DataQualityError if any check fails.
    """
    if not records:
        raise DataQualityError("API response is empty (0 coin records received).")

    invalid_prices: list[str] = []
    seen_coins: set[str] = set()

    for record in records:
        coin_id = str(record.get("id") or "<missing>").strip().lower()
        seen_coins.add(coin_id)
        price = _to_float_or_none(record.get("current_price"))
        if price is None or price <= 0:
            invalid_prices.append(f"{coin_id}={record.get('current_price')}")

    if invalid_prices:
        raise DataQualityError(
            f"Found missing, zero, or negative prices: {', '.join(invalid_prices)}"
        )

    expected_set = {coin.strip().lower() for coin in expected_coin_ids}
    missing_coins = sorted(expected_set - seen_coins)
    if missing_coins:
        raise DataQualityError(
            f"Missing expected coins from API response: {', '.join(missing_coins)}"
        )

    summary = {
        "record_count": len(records),
        "expected_count": len(expected_set),
        "status": "passed",
    }
    logger.info("Data quality checks passed: %s", summary)
    return summary
