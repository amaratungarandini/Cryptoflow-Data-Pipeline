-- Chart 1: Latest Prices (Table)
-- Shows the most recent USD price, market cap, volume, and 24h change
-- for all 20 tracked cryptocurrencies.
SELECT
    symbol,
    name,
    current_price AS price_usd,
    price_change_pct_24h AS change_24h_pct,
    market_cap AS market_cap_usd,
    total_volume AS volume_24h_usd,
    high_24h,
    low_24h,
    last_updated,
    age_minutes
FROM marts.v_latest_prices
ORDER BY market_cap DESC NULLS LAST, coin_id ASC;
