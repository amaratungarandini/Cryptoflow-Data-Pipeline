-- Chart 5: Alert History (Table)
-- Shows the latest 100 big price-move alerts saved by the pipeline.
SELECT
    detected_at,
    symbol,
    name,
    direction,
    previous_price,
    current_price,
    price_change_pct,
    threshold_pct,
    notified_telegram,
    message
FROM analytics.alerts
ORDER BY detected_at DESC
LIMIT 100;
