-- Hourly OHLC-style summary table: one row per (coin_id, hour_start).

with hourly_base as (
    select
        coin_id,
        symbol,
        date_trunc('hour', last_updated) as hour_start,
        current_price,
        total_volume,
        last_updated
    from {{ ref('fct_price_snapshot') }}
),

ranked as (
    select
        *,
        row_number() over (
            partition by coin_id, hour_start
            order by last_updated asc
        ) as rn_open,
        row_number() over (
            partition by coin_id, hour_start
            order by last_updated desc
        ) as rn_close
    from hourly_base
),

agg as (
    select
        coin_id,
        max(symbol) as symbol,
        hour_start,
        max(case when rn_open = 1 then current_price end) as open_price,
        max(case when rn_close = 1 then current_price end) as close_price,
        max(current_price) as high_price,
        min(current_price) as low_price,
        round(avg(current_price), 8) as avg_price,
        round(avg(total_volume), 2) as avg_volume,
        count(*) as snapshot_count
    from ranked
    group by coin_id, hour_start
)

select
    md5(coin_id || '|' || hour_start::text) as hourly_key,
    coin_id,
    symbol,
    hour_start,
    open_price,
    close_price,
    high_price,
    low_price,
    avg_price,
    round(close_price - open_price, 8) as price_change_usd,
    case
        when open_price > 0 then round(((close_price - open_price) / open_price) * 100.0, 4)
        else 0
    end as price_change_pct,
    avg_volume,
    snapshot_count
from agg
order by hour_start desc, coin_id asc
