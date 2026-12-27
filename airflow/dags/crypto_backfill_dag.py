"""DAG 3: Manual backfill of the last 30 days of historical crypto prices.

API call cost (important for the 10,000 calls/month free Demo plan):
  - Uses /coins/{id}/market_chart?vs_currency=usd&days=30 (1 call per coin).
  - For 20 coins, a single backfill uses 20 API calls total (about 0.2% of
    the monthly quota).
  - If symbol/name metadata is missing from raw.crypto_prices, it makes 1
    extra call to /coins/markets to fetch clean names and symbols (21 calls max).
  - CoinGecko returns hourly points automatically when days=30 (~720 rows/coin,
    so ~14,400 historical rows total).
  - Waits 2.5 seconds between coin calls to stay safely below the Demo API's
    per-minute rate limit (~30 calls/min).
  - Safe to re-run: raw.crypto_prices uses ON CONFLICT (coin_id, last_updated)
    DO NOTHING, so duplicates are skipped automatically.
"""

from __future__ import annotations

import logging
import time
from datetime import datetime, timedelta, timezone

from airflow.providers.standard.operators.python import PythonOperator
from airflow.sdk import DAG

from cryptoflow.coingecko_client import CoinGeckoClient, market_chart_to_records
from cryptoflow.loader import get_db_connection, load_market_records
from cryptoflow.settings import Settings

logger = logging.getLogger(__name__)

BACKFILL_DAYS = 30
REQUEST_PAUSE_SECONDS = 2.5


def _lookup_coin_metadata(conn, client: CoinGeckoClient, settings: Settings, coin_ids: list[str]) -> dict[str, tuple[str, str]]:
    """Fetch symbol and name from raw.crypto_prices, falling back to 1 API call."""
    metadata: dict[str, tuple[str, str]] = {}
    with conn.cursor() as cur:
        cur.execute(
            """
            SELECT DISTINCT ON (coin_id) coin_id, symbol, name
            FROM raw.crypto_prices
            ORDER BY coin_id, last_updated DESC
            """
        )
        for coin_id, symbol, name in cur.fetchall():
            metadata[coin_id] = (symbol, name)

    missing = [cid for cid in coin_ids if cid not in metadata]
    if missing:
        logger.info("Fetching symbol/name metadata for %d missing coin(s) in 1 call.", len(missing))
        markets = client.fetch_markets(
            coin_ids=missing,
            vs_currency=settings.coingecko_vs_currency,
        )
        for item in markets:
            cid = str(item.get("id", "")).strip().lower()
            symbol = str(item.get("symbol", "")).strip().upper()
            name = str(item.get("name", "")).strip()
            if cid:
                metadata[cid] = (symbol, name)
        time.sleep(REQUEST_PAUSE_SECONDS)

    return metadata


def backfill_30_days(**context) -> int:
    """Download and load 30 days of historical data for every tracked coin."""
    settings = Settings.from_env()
    api_key = settings.require_coingecko_key()
    coin_ids = settings.get_coin_ids()
    dag_run = context["dag_run"]
    batch_id = f"backfill_{dag_run.run_id}"

    client = CoinGeckoClient(
        api_key=api_key,
        base_url=settings.coingecko_base_url,
    )

    total_inserted = 0
    conn = get_db_connection(settings)
    try:
        metadata = _lookup_coin_metadata(conn, client, settings, coin_ids)

        for index, coin_id in enumerate(coin_ids, start=1):
            symbol, name = metadata.get(coin_id, (coin_id.upper()[:6], coin_id.replace("-", " ").title()))
            logger.info("Backfill %d/%d: %s (%s)", index, len(coin_ids), name, coin_id)

            chart_payload = client.fetch_market_chart(
                coin_id=coin_id,
                days=BACKFILL_DAYS,
                vs_currency=settings.coingecko_vs_currency,
            )
            records = market_chart_to_records(
                coin_id=coin_id,
                symbol=symbol,
                name=name,
                chart_payload=chart_payload,
            )
            inserted = load_market_records(conn=conn, records=records, batch_id=batch_id)
            total_inserted += inserted

            if index < len(coin_ids):
                time.sleep(REQUEST_PAUSE_SECONDS)
    finally:
        conn.close()

    logger.info("Backfill finished. Inserted %d new historical rows.", total_inserted)
    return total_inserted


default_args = {
    "owner": "cryptoflow",
    "retries": 1,
    "retry_delay": timedelta(minutes=2),
}

with DAG(
    dag_id="crypto_backfill_dag",
    description="Manual 30-day historical backfill using /coins/{id}/market_chart (20 API calls).",
    schedule=None,
    start_date=datetime(2026, 1, 1, tzinfo=timezone.utc),
    catchup=False,
    max_active_runs=1,
    default_args=default_args,
    tags=["cryptoflow", "backfill", "manual"],
) as dag:
    backfill_task = PythonOperator(
        task_id="backfill_30_days",
        python_callable=backfill_30_days,
    )
