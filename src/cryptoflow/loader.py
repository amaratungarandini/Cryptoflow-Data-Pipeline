"""PostgreSQL loader for CryptoFlow warehouse tables."""

from __future__ import annotations

import logging
from typing import Any

import psycopg2
from psycopg2.extras import Json, execute_values

from cryptoflow.quality import clean_market_batch
from cryptoflow.settings import Settings

logger = logging.getLogger(__name__)


def get_db_connection(settings: Settings):
    """Open and return a PostgreSQL connection to the warehouse database."""
    return psycopg2.connect(
        host=settings.postgres_host,
        port=settings.postgres_port,
        user=settings.postgres_user,
        password=settings.postgres_password,
        dbname=settings.postgres_db,
        connect_timeout=10,
    )


def load_market_records(
    conn,
    records: list[dict[str, Any]],
    batch_id: str,
) -> int:
    """Insert cleaned coin records into raw.crypto_prices safely.

    Uses ON CONFLICT (coin_id, last_updated) DO NOTHING so re-running
    a batch or a backfill never creates duplicate rows.

    Returns the number of new rows inserted.
    """
    cleaned = clean_market_batch(records)
    if not cleaned:
        logger.warning("No valid records to load for batch_id=%s.", batch_id)
        return 0

    rows = [
        (
            row["coin_id"],
            row["symbol"],
            row["name"],
            row["current_price"],
            row["market_cap"],
            row["total_volume"],
            row["high_24h"],
            row["low_24h"],
            row["price_change_percentage_24h"],
            row["last_updated"],
            batch_id,
            Json(row["raw_payload"]),
        )
        for row in cleaned
    ]

    insert_sql = """
        INSERT INTO raw.crypto_prices (
            coin_id,
            symbol,
            name,
            current_price,
            market_cap,
            total_volume,
            high_24h,
            low_24h,
            price_change_percentage_24h,
            last_updated,
            batch_id,
            raw_payload
        )
        VALUES %s
        ON CONFLICT (coin_id, last_updated) DO NOTHING
    """

    with conn:
        with conn.cursor() as cur:
            execute_values(cur, insert_sql, rows)
            inserted = cur.rowcount

    logger.info(
        "Batch %s: processed %d clean rows, inserted %d new rows into raw.crypto_prices.",
        batch_id,
        len(rows),
        inserted,
    )
    return inserted


def save_alert(conn, alert: dict[str, Any], notified_telegram: bool) -> int:
    """Save a triggered price-move alert row into analytics.alerts."""
    sql = """
        INSERT INTO analytics.alerts (
            coin_id,
            symbol,
            name,
            previous_price,
            current_price,
            price_change_pct,
            threshold_pct,
            direction,
            previous_at,
            detected_at,
            notified_telegram,
            message
        )
        VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
        RETURNING id
    """
    with conn:
        with conn.cursor() as cur:
            cur.execute(
                sql,
                (
                    alert["coin_id"],
                    alert["symbol"],
                    alert["name"],
                    alert["previous_price"],
                    alert["current_price"],
                    alert["price_change_pct"],
                    alert["threshold_pct"],
                    alert["direction"],
                    alert["previous_at"],
                    alert["detected_at"],
                    notified_telegram,
                    alert["message"],
                ),
            )
            return int(cur.fetchone()[0])
