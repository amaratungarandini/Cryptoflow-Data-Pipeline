-- Convenience view showing the single latest snapshot for every tracked coin.
{{ config(materialized='view') }}

with ranked as (
    select
        f.coin_id,
        d.symbol,
        d.name,
        f.current_price,
        f.market_cap,
        f.total_volume,
        f.high_24h,
        f.low_24h,
        f.price_change_pct_24h,
        f.last_updated,
        f.ingested_at,
        row_number() over (
            partition by f.coin_id
            order by f.last_updated desc, f.ingested_at desc
        ) as rn
    from {{ ref('fct_price_snapshot') }} f
    join {{ ref('dim_coin') }} d on d.coin_id = f.coin_id
)

select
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
    round(extract(epoch from (now() - last_updated)) / 60.0, 1) as age_minutes
from ranked
where rn = 1
order by market_cap desc nulls last, coin_id asc
