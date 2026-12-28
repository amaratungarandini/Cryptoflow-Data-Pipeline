-- Fact table at the snapshot grain: one row per clean (coin_id, last_updated).

select
    snapshot_id,
    coin_id,
    symbol,
    current_price,
    market_cap,
    total_volume,
    high_24h,
    low_24h,
    price_change_pct_24h,
    last_updated,
    date_trunc('hour', last_updated) as snapshot_hour,
    (last_updated at time zone 'UTC')::date as snapshot_date,
    ingested_at,
    batch_id
from {{ ref('stg_crypto_prices') }}
