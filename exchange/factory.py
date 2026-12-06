"""Factory for creating strictly isolated exchange adapters."""

from __future__ import annotations

from typing import Callable

from config.settings import AccountMode, MarketType, Settings, get_settings
from database.db import Database
from exchange.base import ExchangeAdapter, ExchangeConfigError
from exchange.futures_adapter import BinanceFuturesAdapter
from exchange.paper_adapter import PaperExchangeAdapter
from exchange.spot_adapter import BinanceSpotAdapter


def get_exchange_adapter(
    account_mode: AccountMode,
    market_type: MarketType,
    db: Database,
    price_resolver: Callable[[str], float] | None = None,
    settings: Settings | None = None,
    live_confirmation: str | None = None,
) -> ExchangeAdapter:
    """Return the appropriate adapter while enforcing Spot/Futures and Live-trading guards."""
    cfg = settings or get_settings()

    if account_mode == AccountMode.PAPER:
        return PaperExchangeAdapter(db=db, market_type=market_type, price_resolver=price_resolver)

    if account_mode == AccountMode.SPOT_TESTNET:
        if market_type != MarketType.SPOT:
            raise ExchangeConfigError("SPOT_TESTNET mode requires market_type='spot'.")
        key, secret = cfg.get_credentials(AccountMode.SPOT_TESTNET, MarketType.SPOT)
        return BinanceSpotAdapter(api_key=key, api_secret=secret, account_mode=AccountMode.SPOT_TESTNET)

    if account_mode == AccountMode.FUTURES_TESTNET:
        if market_type != MarketType.FUTURES:
            raise ExchangeConfigError("FUTURES_TESTNET mode requires market_type='futures'.")
        key, secret = cfg.get_credentials(AccountMode.FUTURES_TESTNET, MarketType.FUTURES)
        return BinanceFuturesAdapter(api_key=key, api_secret=secret, account_mode=AccountMode.FUTURES_TESTNET)

    if account_mode == AccountMode.LIVE:
        if not cfg.live_trading_enabled:
            raise ExchangeConfigError(
                "Live trading is disabled by default. Set LIVE_TRADING_ENABLED=true and confirm explicitly."
            )
        if live_confirmation != cfg.live_confirmation_phrase:
            raise ExchangeConfigError(
                "Live trading requires exact confirmation phrase before routing orders."
            )
        key, secret = cfg.get_credentials(AccountMode.LIVE, market_type)
        if market_type == MarketType.SPOT:
            return BinanceSpotAdapter(api_key=key, api_secret=secret, account_mode=AccountMode.LIVE)
        return BinanceFuturesAdapter(api_key=key, api_secret=secret, account_mode=AccountMode.LIVE)

    raise ExchangeConfigError(f"Unsupported account mode: {account_mode}")
