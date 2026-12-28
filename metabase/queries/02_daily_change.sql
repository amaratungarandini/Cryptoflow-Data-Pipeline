-- Chart 2: Daily Change Over Time (Line Chart or Bar Chart)
-- Shows daily price change percent for each coin across the last 30 days.
-- Tip: In Metabase, filter by symbol = 'BTC' or group series by symbol.
SELECT
    price_date,
    symbol,
    open_price,
    close_price,
    price_change_usd,
    price_change_pct,
    snapshot_count
FROM marts.fct_daily_summary
WHERE price_date >= (CURRENT_DATE - INTERVAL '30 days')
ORDER BY price_date ASC, symbol ASC;
