"""Order placement helpers routed through ExecutionService and RiskEngine."""

from __future__ import annotations

from typing import Any

from config.settings import AccountMode, MarketType
from database.db import get_db
from execution.service import ExecutionService, OrderIntent
from market_data.service import get_market_data_service


def _get_execution_service() -> ExecutionService:
    market = get_market_data_service()
    return ExecutionService(
        db=get_db(),
        price_resolver=lambda sym: market.get_ticker_price(sym),
    )


def place_market_order(
    side: str,
    quantity: float,
    symbol: str = "BTCUSDT",
    account_mode: AccountMode = AccountMode.PAPER,
    market_type: MarketType = MarketType.FUTURES,
) -> dict[str, Any]:
    service = _get_execution_service()
    return service.submit_order(
        OrderIntent(
            symbol=symbol,
            side=side,
            order_type="MARKET",
            quantity=quantity,
            account_mode=account_mode,
            market_type=market_type,
        )
    )


def place_limit_order(
    side: str,
    quantity: float,
    price: float,
    symbol: str = "BTCUSDT",
    account_mode: AccountMode = AccountMode.PAPER,
    market_type: MarketType = MarketType.FUTURES,
) -> dict[str, Any]:
    service = _get_execution_service()
    return service.submit_order(
        OrderIntent(
            symbol=symbol,
            side=side,
            order_type="LIMIT",
            quantity=quantity,
            price=price,
            account_mode=account_mode,
            market_type=market_type,
        )
    )
