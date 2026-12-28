-- Clean staging view over raw.crypto_prices.
-- Fixes data types, removes bad rows (missing/non-positive prices), and
-- removes duplicate (coin_id, last_updated) rows keeping the latest ingest.

with source_rows as (
    select
        id,
        lower(trim(coin_id)) as coin_id,
        upper(trim(symbol)) as symbol,
        trim(name) as name,
        cast(current_price as numeric(20, 8)) as current_price,
        cast(market_cap as numeric(28, 2)) as market_cap,
        cast(total_volume as numeric(28, 2)) as total_volume,
        cast(high_24h as numeric(20, 8)) as high_24h,
        cast(low_24h as numeric(20, 8)) as low_24h,
        cast(price_change_percentage_24h as numeric(12, 6)) as price_change_pct_24h,
        cast(last_updated as timestamptz) as last_updated,
        cast(ingested_at as timestamptz) as ingested_at,
        trim(batch_id) as batch_id,
        raw_payload
    from {{ source('raw', 'crypto_prices') }}
    where coin_id is not null
      and trim(coin_id) <> ''
      and last_updated is not null
      and current_price is not null
      and current_price > 0
),

deduplicated as (
    select
        *,
        row_number() over (
            partition by coin_id, last_updated
            order by ingested_at desc, id desc
        ) as row_num
    from source_rows
)

select
    md5(coin_id || '|' || last_updated::text) as snapshot_id,
    coin_id,
    symbol,
    name,
    current_price,
    market_cap,
    total_volume,
    high_24h,
    low_24h,
    price_change_pct_24h,
    last_updated,
    ingested_at,
    batch_id,
    raw_payload
from deduplicated
where row_num = 1
