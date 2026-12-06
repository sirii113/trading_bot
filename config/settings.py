"""Application settings and environment configuration for TradePilot AI."""

from __future__ import annotations

import os
import secrets
from dataclasses import dataclass, field
from enum import Enum
from functools import lru_cache
from pathlib import Path

from dotenv import load_dotenv

_REPO_ENV = Path(__file__).resolve().parent.parent / ".env"
if _REPO_ENV.exists():
    load_dotenv(dotenv_path=_REPO_ENV)


class AccountMode(str, Enum):
    PAPER = "paper"
    SPOT_TESTNET = "spot_testnet"
    FUTURES_TESTNET = "futures_testnet"
    LIVE = "live"


class MarketType(str, Enum):
    SPOT = "spot"
    FUTURES = "futures"


SPOT_TESTNET_REST_URL = "https://testnet.binance.vision/api"
SPOT_LIVE_REST_URL = "https://api.binance.com/api"
FUTURES_TESTNET_REST_URL = "https://testnet.binancefuture.com"
FUTURES_LIVE_REST_URL = "https://fapi.binance.com"

PUBLIC_MARKET_REST_URL = "https://api.binance.com/api/v3"
PUBLIC_FUTURES_MARKET_REST_URL = "https://fapi.binance.com/fapi/v1"


@dataclass
class Settings:
    """Typed runtime settings loaded from environment variables."""

    app_name: str = "TradePilot AI"
    app_version: str = "2.0.0"
    default_symbol: str = field(default_factory=lambda: os.getenv("DEFAULT_SYMBOL", "BTCUSDT"))
    default_account_mode: AccountMode = field(
        default_factory=lambda: AccountMode(os.getenv("TRADING_MODE", "paper"))
    )
    live_trading_enabled: bool = field(
        default_factory=lambda: os.getenv("LIVE_TRADING_ENABLED", "false").lower() == "true"
    )
    live_confirmation_phrase: str = field(
        default_factory=lambda: os.getenv("LIVE_CONFIRMATION_PHRASE", "ENABLE LIVE TRADING")
    )

    # Separate Spot and USD-M Futures Testnet credentials (with legacy fallback)
    spot_testnet_api_key: str = field(
        default_factory=lambda: os.getenv("BINANCE_SPOT_TESTNET_API_KEY") or os.getenv("API_KEY", "")
    )
    spot_testnet_api_secret: str = field(
        default_factory=lambda: os.getenv("BINANCE_SPOT_TESTNET_API_SECRET") or os.getenv("API_SECRET", "")
    )
    futures_testnet_api_key: str = field(
        default_factory=lambda: os.getenv("BINANCE_FUTURES_TESTNET_API_KEY") or os.getenv("API_KEY", "")
    )
    futures_testnet_api_secret: str = field(
        default_factory=lambda: os.getenv("BINANCE_FUTURES_TESTNET_API_SECRET") or os.getenv("API_SECRET", "")
    )

    # Separate Live credentials (never populated from testnet fallback)
    spot_live_api_key: str = field(default_factory=lambda: os.getenv("BINANCE_SPOT_LIVE_API_KEY", ""))
    spot_live_api_secret: str = field(default_factory=lambda: os.getenv("BINANCE_SPOT_LIVE_API_SECRET", ""))
    futures_live_api_key: str = field(default_factory=lambda: os.getenv("BINANCE_FUTURES_LIVE_API_KEY", ""))
    futures_live_api_secret: str = field(default_factory=lambda: os.getenv("BINANCE_FUTURES_LIVE_API_SECRET", ""))

    # Database & artifacts
    db_path: Path = field(default_factory=lambda: Path(os.getenv("TRADEPILOT_DB_PATH", "data/tradepilot.db")))
    models_dir: Path = field(default_factory=lambda: Path(os.getenv("TRADEPILOT_MODELS_DIR", "data/models")))
    log_level: str = field(default_factory=lambda: os.getenv("LOG_LEVEL", "INFO"))

    # Security / Auth
    jwt_secret: str = field(
        default_factory=lambda: os.getenv("JWT_SECRET") or secrets.token_urlsafe(48)
    )
    jwt_expire_minutes: int = field(
        default_factory=lambda: int(os.getenv("JWT_EXPIRE_MINUTES", "720"))
    )
    rate_limit_per_minute: int = field(
        default_factory=lambda: int(os.getenv("RATE_LIMIT_PER_MINUTE", "180"))
    )
    paper_initial_balance: float = field(
        default_factory=lambda: float(os.getenv("PAPER_INITIAL_BALANCE", "100000.0"))
    )
    cors_origins: list[str] = field(
        default_factory=lambda: [
            o.strip()
            for o in os.getenv("CORS_ORIGINS", "http://localhost:5173,http://127.0.0.1:5173").split(",")
            if o.strip()
        ]
    )

    def get_credentials(self, mode: AccountMode, market_type: MarketType) -> tuple[str, str]:
        """Return (api_key, api_secret) strictly scoped to the requested mode and market."""
        if mode == AccountMode.PAPER:
            return ("", "")
        if mode == AccountMode.SPOT_TESTNET:
            return (self.spot_testnet_api_key, self.spot_testnet_api_secret)
        if mode == AccountMode.FUTURES_TESTNET:
            return (self.futures_testnet_api_key, self.futures_testnet_api_secret)
        if mode == AccountMode.LIVE:
            if not self.live_trading_enabled:
                return ("", "")
            if market_type == MarketType.SPOT:
                return (self.spot_live_api_key, self.spot_live_api_secret)
            return (self.futures_live_api_key, self.futures_live_api_secret)
        return ("", "")


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    """Return cached singleton Settings instance."""
    return Settings()
