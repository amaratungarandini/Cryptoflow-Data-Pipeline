-- Coin dimension table: one row per tracked cryptocurrency.

with latest_names as (
    select
        coin_id,
        symbol,
        name,
        row_number() over (
            partition by coin_id
            order by last_updated desc, ingested_at desc
        ) as rn
    from {{ ref('stg_crypto_prices') }}
),

coverage as (
    select
        coin_id,
        min(last_updated) as first_seen_at,
        max(last_updated) as last_seen_at,
        count(*) as total_snapshots
    from {{ ref('stg_crypto_prices') }}
    group by coin_id
)

select
    n.coin_id,
    n.symbol,
    n.name,
    c.first_seen_at,
    c.last_seen_at,
    c.total_snapshots
from latest_names n
join coverage c on c.coin_id = n.coin_id
where n.rn = 1
order by n.coin_id
