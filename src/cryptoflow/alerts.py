"""Price-move alert detection and optional Telegram notification."""

from __future__ import annotations

import logging
from datetime import datetime, timedelta, timezone
from typing import Any

import requests

from cryptoflow.settings import Settings

logger = logging.getLogger(__name__)


def evaluate_price_move(
    *,
    coin_id: str,
    symbol: str,
    name: str,
    current_price: float,
    current_at: datetime,
    previous_price: float | None,
    previous_at: datetime | None,
    threshold_pct: float,
    last_alert_at: datetime | None = None,
    cooldown_minutes: int = 60,
    now: datetime | None = None,
) -> dict[str, Any] | None:
    """Decide whether a coin moved enough to trigger an alert.

    Returns an alert dictionary if:
      - A previous price (> 0) exists.
      - The absolute percentage change is >= threshold_pct.
      - No alert was already sent for this coin within cooldown_minutes.
    Otherwise returns None.
    """
    if previous_price is None or previous_price <= 0 or previous_at is None:
        return None
    if current_price <= 0:
        return None

    detected_at = now or datetime.now(timezone.utc)

    # Check per-coin cooldown so we do not spam alerts for the same coin.
    if last_alert_at is not None:
        if last_alert_at.tzinfo is None:
            last_alert_at = last_alert_at.replace(tzinfo=timezone.utc)
        if detected_at - last_alert_at < timedelta(minutes=cooldown_minutes):
            return None

    change_pct = ((current_price - previous_price) / previous_price) * 100.0
    if abs(change_pct) < threshold_pct:
        return None

    direction = "UP" if change_pct > 0 else "DOWN"
    sign = "+" if change_pct > 0 else ""
    message = (
        f"CryptoFlow Alert: {name} ({symbol}) moved {direction} "
        f"{sign}{change_pct:.2f}% in ~1h "
        f"(${previous_price:,.4f} -> ${current_price:,.4f})"
    )

    return {
        "coin_id": coin_id,
        "symbol": symbol,
        "name": name,
        "previous_price": round(float(previous_price), 8),
        "current_price": round(float(current_price), 8),
        "price_change_pct": round(float(change_pct), 4),
        "threshold_pct": float(threshold_pct),
        "direction": direction,
        "previous_at": previous_at,
        "detected_at": detected_at,
        "message": message,
    }


def send_telegram_message(
    bot_token: str,
    chat_id: str,
    text: str,
    timeout_seconds: int = 10,
    session: requests.Session | None = None,
) -> bool:
    """Send an optional Telegram alert message.

    If TELEGRAM_BOT_TOKEN or TELEGRAM_CHAT_ID is empty, safely skips sending
    and returns False without raising an error. Never logs the bot token.
    """
    if not bot_token or not chat_id:
        logger.debug("Telegram settings empty; skipping Telegram notification.")
        return False

    http = session or requests.Session()
    url = f"https://api.telegram.org/bot{bot_token}/sendMessage"
    try:
        response = http.post(
            url,
            json={"chat_id": chat_id, "text": text},
            timeout=timeout_seconds,
        )
        if response.status_code == 200:
            logger.info("Sent Telegram alert notification.")
            return True
        logger.warning("Telegram notification returned HTTP %d.", response.status_code)
        return False
    except requests.RequestException as exc:
        logger.warning("Telegram notification failed: %s", type(exc).__name__)
        return False


def check_and_record_alerts(
    conn,
    settings: Settings,
    now: datetime | None = None,
) -> list[dict[str, Any]]:
    """Compare each coin's latest price to its price ~1 hour ago.

    Looks for the previous snapshot closest to 60 minutes before the latest
    snapshot (within a 45 to 120 minute window). Saves triggered alerts to
    analytics.alerts and optionally sends Telegram notifications.
    """
    from cryptoflow.loader import save_alert

    detected_at = now or datetime.now(timezone.utc)

    query = """
        WITH latest AS (
            SELECT DISTINCT ON (coin_id)
                coin_id,
                symbol,
                name,
                current_price,
                last_updated
            FROM raw.crypto_prices
            WHERE current_price > 0
            ORDER BY coin_id, last_updated DESC
        ),
        one_hour_ago AS (
            SELECT DISTINCT ON (l.coin_id)
                l.coin_id,
                r.current_price AS previous_price,
                r.last_updated AS previous_at
            FROM latest l
            JOIN raw.crypto_prices r
              ON r.coin_id = l.coin_id
             AND r.current_price > 0
             AND r.last_updated BETWEEN (l.last_updated - INTERVAL '120 minutes')
                                    AND (l.last_updated - INTERVAL '45 minutes')
            ORDER BY
                l.coin_id,
                ABS(EXTRACT(EPOCH FROM ((l.last_updated - INTERVAL '60 minutes') - r.last_updated))) ASC
        ),
        last_alert AS (
            SELECT coin_id, MAX(detected_at) AS last_alert_at
            FROM analytics.alerts
            GROUP BY coin_id
        )
        SELECT
            l.coin_id,
            l.symbol,
            l.name,
            l.current_price,
            l.last_updated,
            o.previous_price,
            o.previous_at,
            a.last_alert_at
        FROM latest l
        LEFT JOIN one_hour_ago o ON o.coin_id = l.coin_id
        LEFT JOIN last_alert a ON a.coin_id = l.coin_id
        ORDER BY l.coin_id
    """

    with conn.cursor() as cur:
        cur.execute(query)
        rows = cur.fetchall()

    triggered: list[dict[str, Any]] = []
    for (
        coin_id,
        symbol,
        name,
        current_price,
        current_at,
        previous_price,
        previous_at,
        last_alert_at,
    ) in rows:
        alert = evaluate_price_move(
            coin_id=coin_id,
            symbol=symbol,
            name=name,
            current_price=float(current_price),
            current_at=current_at,
            previous_price=float(previous_price) if previous_price is not None else None,
            previous_at=previous_at,
            threshold_pct=settings.alert_threshold_pct,
            last_alert_at=last_alert_at,
            cooldown_minutes=settings.alert_cooldown_minutes,
            now=detected_at,
        )
        if alert is None:
            continue

        notified = send_telegram_message(
            bot_token=settings.telegram_bot_token,
            chat_id=settings.telegram_chat_id,
            text=alert["message"],
        )
        alert_id = save_alert(conn, alert, notified_telegram=notified)
        alert["id"] = alert_id
        alert["notified_telegram"] = notified
        triggered.append(alert)
        logger.info("Alert #%d recorded: %s", alert_id, alert["message"])

    logger.info("Alert check complete. %d new alert(s) triggered.", len(triggered))
    return triggered
