"""Exchange adapter layer with strict Spot vs USD-M Futures separation."""

from exchange.base import (
    ExchangeAdapter,
    ExchangeConfigError,
    ExchangeError,
    ExchangeOrderRequest,
    ExchangeOrderResponse,
    ExchangeTimeoutError,
)
from exchange.factory import get_exchange_adapter
from exchange.futures_adapter import BinanceFuturesAdapter
from exchange.paper_adapter import PaperExchangeAdapter
from exchange.spot_adapter import BinanceSpotAdapter

__all__ = [
    "BinanceFuturesAdapter",
    "BinanceSpotAdapter",
    "ExchangeAdapter",
    "ExchangeConfigError",
    "ExchangeError",
    "ExchangeOrderRequest",
    "ExchangeOrderResponse",
    "ExchangeTimeoutError",
    "PaperExchangeAdapter",
    "get_exchange_adapter",
]
