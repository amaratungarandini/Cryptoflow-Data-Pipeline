"""Central configuration loader for CryptoFlow.

Reads settings from environment variables and the coin list from
config/coins.yml. Secrets are never hard-coded or printed.
"""

from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path

import yaml


def _default_coins_path() -> Path:
    """Return the default path to config/coins.yml."""
    env_path = os.getenv("CRYPTOFLOW_COINS_CONFIG")
    if env_path:
        return Path(env_path)
    # Works both locally (repo_root/src/cryptoflow/settings.py) and in Docker.
    return Path(__file__).resolve().parents[2] / "config" / "coins.yml"


def load_coin_ids(path: Path | None = None) -> list[str]:
    """Read and return the list of CoinGecko coin IDs from coins.yml."""
    coins_path = path or _default_coins_path()
    with coins_path.open("r", encoding="utf-8") as handle:
        data = yaml.safe_load(handle) or {}

    coins = data.get("coins", [])
    if not isinstance(coins, list) or not coins:
        raise ValueError(f"No coins found in config file: {coins_path}")

    # Clean whitespace and remove accidental duplicates while keeping order.
    seen: set[str] = set()
    cleaned: list[str] = []
    for coin in coins:
        coin_id = str(coin).strip().lower()
        if coin_id and coin_id not in seen:
            seen.add(coin_id)
            cleaned.append(coin_id)
    return cleaned


@dataclass(frozen=True)
class Settings:
    """Application settings loaded from environment variables."""

    coingecko_api_key: str
    coingecko_base_url: str
    coingecko_vs_currency: str
    postgres_host: str
    postgres_port: int
    postgres_user: str
    postgres_password: str
    postgres_db: str
    alert_threshold_pct: float
    alert_cooldown_minutes: int
    telegram_bot_token: str
    telegram_chat_id: str
    coins_config_path: Path

    @classmethod
    def from_env(cls) -> "Settings":
        """Build a Settings object from the current environment."""
        return cls(
            coingecko_api_key=os.getenv("COINGECKO_API_KEY", "").strip(),
            coingecko_base_url=os.getenv(
                "COINGECKO_BASE_URL", "https://api.coingecko.com/api/v3"
            ).rstrip("/"),
            coingecko_vs_currency=os.getenv("COINGECKO_VS_CURRENCY", "usd").strip().lower(),
            postgres_host=os.getenv("POSTGRES_HOST", "localhost").strip(),
            postgres_port=int(os.getenv("POSTGRES_PORT", "5432")),
            postgres_user=os.getenv("POSTGRES_USER", "").strip(),
            postgres_password=os.getenv("POSTGRES_PASSWORD", ""),
            postgres_db=os.getenv("POSTGRES_DB", "warehouse").strip(),
            alert_threshold_pct=float(os.getenv("ALERT_THRESHOLD_PCT", "3.0")),
            alert_cooldown_minutes=int(os.getenv("ALERT_COOLDOWN_MINUTES", "60")),
            telegram_bot_token=os.getenv("TELEGRAM_BOT_TOKEN", "").strip(),
            telegram_chat_id=os.getenv("TELEGRAM_CHAT_ID", "").strip(),
            coins_config_path=_default_coins_path(),
        )

    def get_coin_ids(self) -> list[str]:
        """Return the configured list of CoinGecko coin IDs."""
        return load_coin_ids(self.coins_config_path)

    def require_coingecko_key(self) -> str:
        """Validate that a real CoinGecko API key is set (never prints it)."""
        key = self.coingecko_api_key
        if not key or key.startswith("CHANGE_ME"):
            raise ValueError(
                "COINGECKO_API_KEY is missing or still a placeholder. "
                "Please add your CoinGecko Demo API key to the .env file."
            )
        return key
