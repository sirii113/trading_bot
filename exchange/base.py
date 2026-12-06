"""Base classes and data models for exchange adapters."""

from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from typing import Any

from config.settings import AccountMode, MarketType


class ExchangeError(Exception):
    """Base error for exchange communication failures."""


class ExchangeConfigError(ExchangeError):
    """Raised when exchange credentials, mode, or market routing are invalid."""


class ExchangeTimeoutError(ExchangeError):
    """Raised when an exchange request times out."""


@dataclass
class ExchangeOrderRequest:
    """Normalized order request passed to an exchange adapter."""

    symbol: str
    side: str  # BUY | SELL
    order_type: str  # MARKET | LIMIT | STOP_MARKET | STOP_LOSS_LIMIT | TAKE_PROFIT_MARKET
    quantity: float
    price: float | None = None
    stop_price: float | None = None
    time_in_force: str = "GTC"
    client_order_id: str | None = None
    reduce_only: bool = False


@dataclass
class ExchangeOrderResponse:
    """Normalized order response returned by an exchange adapter."""

    exchange_order_id: str
    client_order_id: str
    symbol: str
    side: str
    order_type: str
    status: str  # NEW | PARTIALLY_FILLED | FILLED | CANCELED | REJECTED | EXPIRED
    quantity: float
    filled_quantity: float
    avg_fill_price: float
    price: float | None = None
    stop_price: float | None = None
    fee: float = 0.0
    raw: dict[str, Any] = field(default_factory=dict)


class ExchangeAdapter(ABC):
    """Abstract interface implemented by Spot, USD-M Futures, and Paper adapters."""

    account_mode: AccountMode
    market_type: MarketType
    base_url: str

    @abstractmethod
    def ping(self) -> bool:
        """Verify connectivity to the configured endpoint."""

    @abstractmethod
    def get_account_info(self) -> dict[str, Any]:
        """Return normalized account summary including balances."""

    @abstractmethod
    def get_positions(self) -> list[dict[str, Any]]:
        """Return open exchange positions."""

    @abstractmethod
    def place_order(self, request: ExchangeOrderRequest) -> ExchangeOrderResponse:
        """Submit an order to the exchange."""

    @abstractmethod
    def get_order_status(self, symbol: str, exchange_order_id: str) -> ExchangeOrderResponse:
        """Fetch latest order status for reconciliation."""

    @abstractmethod
    def cancel_order(self, symbol: str, exchange_order_id: str) -> dict[str, Any]:
        """Cancel an open order on the exchange."""
