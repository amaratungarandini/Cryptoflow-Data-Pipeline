-- Chart 4: Biggest Movers in the Last 24 Hours (Row / Bar Chart)
-- Ranks coins by the absolute size of their 24h percentage move.
SELECT
    symbol,
    name,
    current_price AS price_usd,
    price_change_pct_24h AS change_24h_pct,
    CASE
        WHEN price_change_pct_24h >= 0 THEN 'Gainer'
        ELSE 'Loser'
    END AS move_type,
    last_updated
FROM marts.v_latest_prices
WHERE price_change_pct_24h IS NOT NULL
ORDER BY ABS(price_change_pct_24h) DESC
LIMIT 10;
