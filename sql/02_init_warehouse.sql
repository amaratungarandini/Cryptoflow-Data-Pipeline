-- ============================================================
-- CryptoFlow Data Warehouse initialization script
-- Runs inside the `warehouse` database on first Postgres startup.
-- ============================================================

-- Create the four warehouse layers (schemas)
CREATE SCHEMA IF NOT EXISTS raw;
CREATE SCHEMA IF NOT EXISTS staging;
CREATE SCHEMA IF NOT EXISTS marts;
CREATE SCHEMA IF NOT EXISTS analytics;

-- ------------------------------------------------------------
-- raw.crypto_prices: one row per coin per fetch (safe to repeat)
-- ------------------------------------------------------------
CREATE TABLE IF NOT EXISTS raw.crypto_prices (
    id                          BIGSERIAL PRIMARY KEY,
    coin_id                     TEXT NOT NULL,
    symbol                      TEXT NOT NULL,
    name                        TEXT NOT NULL,
    current_price               NUMERIC(20, 8),
    market_cap                  NUMERIC(28, 2),
    total_volume                NUMERIC(28, 2),
    high_24h                    NUMERIC(20, 8),
    low_24h                     NUMERIC(20, 8),
    price_change_percentage_24h NUMERIC(12, 6),
    last_updated                TIMESTAMPTZ NOT NULL,
    ingested_at                 TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    batch_id                    TEXT NOT NULL,
    raw_payload                 JSONB NOT NULL,
    CONSTRAINT uq_crypto_prices_coin_updated UNIQUE (coin_id, last_updated)
);

CREATE INDEX IF NOT EXISTS idx_raw_crypto_prices_coin_updated
    ON raw.crypto_prices (coin_id, last_updated DESC);

CREATE INDEX IF NOT EXISTS idx_raw_crypto_prices_ingested_at
    ON raw.crypto_prices (ingested_at DESC);

-- ------------------------------------------------------------
-- analytics.alerts: stores every big price-move alert
-- ------------------------------------------------------------
CREATE TABLE IF NOT EXISTS analytics.alerts (
    id              BIGSERIAL PRIMARY KEY,
    coin_id         TEXT NOT NULL,
    symbol          TEXT NOT NULL,
    name            TEXT NOT NULL,
    previous_price  NUMERIC(20, 8) NOT NULL,
    current_price   NUMERIC(20, 8) NOT NULL,
    price_change_pct NUMERIC(12, 6) NOT NULL,
    threshold_pct   NUMERIC(12, 6) NOT NULL,
    direction       TEXT NOT NULL CHECK (direction IN ('UP', 'DOWN')),
    previous_at     TIMESTAMPTZ NOT NULL,
    detected_at     TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    notified_telegram BOOLEAN NOT NULL DEFAULT FALSE,
    message         TEXT NOT NULL
);

CREATE INDEX IF NOT EXISTS idx_analytics_alerts_coin_detected
    ON analytics.alerts (coin_id, detected_at DESC);
