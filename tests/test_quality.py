"""Tests for incoming API data quality checks."""

from __future__ import annotations

import pytest

from cryptoflow.quality import DataQualityError, validate_market_batch


def test_validate_market_batch_passes_valid_data(sample_market_records):
    result = validate_market_batch(
        sample_market_records,
        expected_coin_ids=["bitcoin", "ethereum"],
    )
    assert result["status"] == "passed"
    assert result["record_count"] == 2
    assert result["expected_count"] == 2


def test_validate_market_batch_rejects_empty_response():
    with pytest.raises(DataQualityError, match="empty"):
        validate_market_batch([], expected_coin_ids=["bitcoin"])


def test_validate_market_batch_rejects_negative_price(sample_market_records):
    sample_market_records[0]["current_price"] = -1.25
    with pytest.raises(DataQualityError, match="bitcoin=-1.25"):
        validate_market_batch(
            sample_market_records,
            expected_coin_ids=["bitcoin", "ethereum"],
        )


def test_validate_market_batch_rejects_zero_or_missing_price(sample_market_records):
    sample_market_records[1]["current_price"] = 0
    with pytest.raises(DataQualityError, match="ethereum=0"):
        validate_market_batch(
            sample_market_records,
            expected_coin_ids=["bitcoin", "ethereum"],
        )


def test_validate_market_batch_rejects_missing_expected_coin(sample_market_records):
    with pytest.raises(DataQualityError, match="solana"):
        validate_market_batch(
            sample_market_records,
            expected_coin_ids=["bitcoin", "ethereum", "solana"],
        )
