"""Tests for alert evaluation logic, cooldowns, and optional Telegram sending."""

from __future__ import annotations

from datetime import datetime, timedelta, timezone
from unittest.mock import MagicMock

from cryptoflow.alerts import evaluate_price_move, send_telegram_message


def test_alert_triggers_on_large_up_move():
    now = datetime(2026, 12, 20, 12, 0, tzinfo=timezone.utc)
    alert = evaluate_price_move(
        coin_id="bitcoin",
        symbol="BTC",
        name="Bitcoin",
        current_price=104.0,
        current_at=now,
        previous_price=100.0,
        previous_at=now - timedelta(hours=1),
        threshold_pct=3.0,
        now=now,
    )
    assert alert is not None
    assert alert["direction"] == "UP"
    assert alert["price_change_pct"] == 4.0
    assert "+4.00%" in alert["message"]


def test_alert_triggers_on_large_down_move():
    now = datetime(2026, 12, 20, 12, 0, tzinfo=timezone.utc)
    alert = evaluate_price_move(
        coin_id="ethereum",
        symbol="ETH",
        name="Ethereum",
        current_price=95.0,
        current_at=now,
        previous_price=100.0,
        previous_at=now - timedelta(hours=1),
        threshold_pct=3.0,
        now=now,
    )
    assert alert is not None
    assert alert["direction"] == "DOWN"
    assert alert["price_change_pct"] == -5.0
    assert "-5.00%" in alert["message"]


def test_alert_skipped_when_move_below_threshold():
    now = datetime(2026, 12, 20, 12, 0, tzinfo=timezone.utc)
    alert = evaluate_price_move(
        coin_id="solana",
        symbol="SOL",
        name="Solana",
        current_price=102.5,
        current_at=now,
        previous_price=100.0,
        previous_at=now - timedelta(hours=1),
        threshold_pct=3.0,
        now=now,
    )
    assert alert is None


def test_alert_respects_one_hour_cooldown():
    now = datetime(2026, 12, 20, 12, 0, tzinfo=timezone.utc)
    # Last alert was 30 minutes ago -> must skip
    alert_during_cooldown = evaluate_price_move(
        coin_id="bitcoin",
        symbol="BTC",
        name="Bitcoin",
        current_price=110.0,
        current_at=now,
        previous_price=100.0,
        previous_at=now - timedelta(hours=1),
        threshold_pct=3.0,
        last_alert_at=now - timedelta(minutes=30),
        cooldown_minutes=60,
        now=now,
    )
    assert alert_during_cooldown is None

    # Last alert was 61 minutes ago -> allowed again
    alert_after_cooldown = evaluate_price_move(
        coin_id="bitcoin",
        symbol="BTC",
        name="Bitcoin",
        current_price=110.0,
        current_at=now,
        previous_price=100.0,
        previous_at=now - timedelta(hours=1),
        threshold_pct=3.0,
        last_alert_at=now - timedelta(minutes=61),
        cooldown_minutes=60,
        now=now,
    )
    assert alert_after_cooldown is not None


def test_alert_skipped_when_previous_price_missing():
    now = datetime(2026, 12, 20, 12, 0, tzinfo=timezone.utc)
    alert = evaluate_price_move(
        coin_id="cardano",
        symbol="ADA",
        name="Cardano",
        current_price=1.0,
        current_at=now,
        previous_price=None,
        previous_at=None,
        threshold_pct=3.0,
        now=now,
    )
    assert alert is None


def test_send_telegram_skips_safely_when_empty():
    assert send_telegram_message("", "", "hello") is False
    assert send_telegram_message("token", "", "hello") is False
    assert send_telegram_message("", "12345", "hello") is False


def test_send_telegram_posts_message_when_configured():
    session = MagicMock()
    response = MagicMock()
    response.status_code = 200
    session.post.return_value = response

    ok = send_telegram_message("bot-token", "chat-123", "Test alert", session=session)
    assert ok is True
    assert session.post.call_count == 1
    args, kwargs = session.post.call_args
    assert "sendMessage" in args[0]
    assert kwargs["json"] == {"chat_id": "chat-123", "text": "Test alert"}
