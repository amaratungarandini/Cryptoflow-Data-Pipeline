-- Chart 3: Highest and Lowest Price This Week (Table or Grouped Bar Chart)
-- Compares each coin's weekly low, average, high, and price spread percent.
SELECT
    d.symbol,
    d.name,
    MIN(f.low_price) AS weekly_low_usd,
    ROUND(AVG(f.avg_price), 6) AS weekly_avg_usd,
    MAX(f.high_price) AS weekly_high_usd,
    ROUND(
        CASE
            WHEN MIN(f.low_price) > 0
            THEN ((MAX(f.high_price) - MIN(f.low_price)) / MIN(f.low_price)) * 100.0
            ELSE 0
        END,
        2
    ) AS weekly_range_pct,
    SUM(f.snapshot_count) AS total_snapshots
FROM marts.fct_daily_summary f
JOIN marts.dim_coin d ON d.coin_id = f.coin_id
WHERE f.price_date >= (CURRENT_DATE - INTERVAL '7 days')
GROUP BY d.symbol, d.name
ORDER BY weekly_range_pct DESC;
