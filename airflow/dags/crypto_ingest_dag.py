"""DAG 1: Collect live crypto prices every 10 minutes.

API call cost:
  - Uses ONE call to /coins/markets for all 20 coins per run.
  - 6 runs/hour * 24 hours * 30 days = 4,320 calls/month.
  - CoinGecko Demo plan limit = 10,000 calls/month.

Task flow:
  fetch_prices -> check_quality -> load_to_raw -> check_alerts
"""

from __future__ import annotations

from datetime import datetime, timedelta, timezone

from airflow.providers.standard.operators.python import PythonOperator
from airflow.sdk import DAG

from cryptoflow.alerts import check_and_record_alerts
from cryptoflow.coingecko_client import CoinGeckoClient
from cryptoflow.loader import get_db_connection, load_market_records
from cryptoflow.quality import validate_market_batch
from cryptoflow.settings import Settings


def fetch_prices(**context) -> list[dict]:
    """Fetch current prices for all configured coins in a single API call."""
    settings = Settings.from_env()
    api_key = settings.require_coingecko_key()
    coin_ids = settings.get_coin_ids()

    client = CoinGeckoClient(
        api_key=api_key,
        base_url=settings.coingecko_base_url,
    )
    records = client.fetch_markets(
        coin_ids=coin_ids,
        vs_currency=settings.coingecko_vs_currency,
    )
    return records


def check_quality(**context) -> dict:
    """Validate that the API batch is complete and has sensible prices."""
    ti = context["ti"]
    records = ti.xcom_pull(task_ids="fetch_prices") or []
    settings = Settings.from_env()
    expected_coins = settings.get_coin_ids()
    return validate_market_batch(records=records, expected_coin_ids=expected_coins)


def load_to_raw(**context) -> int:
    """Load validated records into raw.crypto_prices (safe to repeat)."""
    ti = context["ti"]
    records = ti.xcom_pull(task_ids="fetch_prices") or []
    dag_run = context["dag_run"]
    batch_id = f"live_{dag_run.run_id}"

    settings = Settings.from_env()
    conn = get_db_connection(settings)
    try:
        inserted = load_market_records(conn=conn, records=records, batch_id=batch_id)
    finally:
        conn.close()
    return inserted


def check_alerts(**context) -> int:
    """Compare latest prices with ~1 hour ago and save any big moves."""
    settings = Settings.from_env()
    conn = get_db_connection(settings)
    try:
        alerts = check_and_record_alerts(conn=conn, settings=settings)
    finally:
        conn.close()
    return len(alerts)


default_args = {
    "owner": "cryptoflow",
    "retries": 1,
    "retry_delay": timedelta(minutes=2),
}

with DAG(
    dag_id="crypto_ingest_dag",
    description="Fetch 20 crypto prices every 10 minutes, validate, load, and alert.",
    schedule="*/10 * * * *",
    start_date=datetime(2026, 1, 1, tzinfo=timezone.utc),
    catchup=False,
    max_active_runs=1,
    default_args=default_args,
    tags=["cryptoflow", "ingestion"],
) as dag:
    fetch_task = PythonOperator(
        task_id="fetch_prices",
        python_callable=fetch_prices,
    )

    quality_task = PythonOperator(
        task_id="check_quality",
        python_callable=check_quality,
    )

    load_task = PythonOperator(
        task_id="load_to_raw",
        python_callable=load_to_raw,
    )

    alert_task = PythonOperator(
        task_id="check_alerts",
        python_callable=check_alerts,
    )

    fetch_task >> quality_task >> load_task >> alert_task
