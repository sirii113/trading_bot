"""Tests for Spot vs USD-M Futures separation, Testnet routing, and Live guards."""

from __future__ import annotations

from unittest.mock import MagicMock

import pytest

from config.settings import (
    FUTURES_TESTNET_REST_URL,
    SPOT_TESTNET_REST_URL,
    AccountMode,
    MarketType,
    Settings,
)
from exchange.base import ExchangeConfigError, ExchangeOrderRequest, ExchangeTimeoutError
from exchange.factory import get_exchange_adapter
from exchange.futures_adapter import BinanceFuturesAdapter
from exchange.spot_adapter import BinanceSpotAdapter


def test_spot_and_futures_endpoints_are_isolated() -> None:
    fake_spot_client = MagicMock()
    fake_futures_client = MagicMock()

    spot = BinanceSpotAdapter(
        api_key="test_spot_key_1234",
        api_secret="test_spot_sec_1234",
        account_mode=AccountMode.SPOT_TESTNET,
        client_factory=lambda *a, **kw: fake_spot_client,
    )
    futures = BinanceFuturesAdapter(
        api_key="test_fut_key_1234",
        api_secret="test_fut_sec_1234",
        account_mode=AccountMode.FUTURES_TESTNET,
        client_factory=lambda *a, **kw: fake_futures_client,
    )

    assert spot.base_url == SPOT_TESTNET_REST_URL
    assert futures.base_url == FUTURES_TESTNET_REST_URL
    assert spot.base_url != futures.base_url
    assert spot.market_type == MarketType.SPOT
    assert futures.market_type == MarketType.FUTURES


def test_spot_adapter_rejects_futures_mode() -> None:
    with pytest.raises(ExchangeConfigError):
        BinanceSpotAdapter(
            api_key="key123456",
            api_secret="sec123456",
            account_mode=AccountMode.FUTURES_TESTNET,
            client_factory=lambda *a, **kw: MagicMock(),
        )


def test_futures_adapter_rejects_spot_mode() -> None:
    with pytest.raises(ExchangeConfigError):
        BinanceFuturesAdapter(
            api_key="key123456",
            api_secret="sec123456",
            account_mode=AccountMode.SPOT_TESTNET,
            client_factory=lambda *a, **kw: MagicMock(),
        )


def test_spot_vs_futures_order_methods() -> None:
    spot_client = MagicMock()
    spot_client.create_order.return_value = {
        "orderId": 101,
        "clientOrderId": "c1",
        "symbol": "BTCUSDT",
        "side": "BUY",
        "type": "MARKET",
        "status": "FILLED",
        "origQty": "0.01",
        "executedQty": "0.01",
        "cummulativeQuoteQty": "500.0",
    }
    fut_client = MagicMock()
    fut_client.futures_create_order.return_value = {
        "orderId": 202,
        "clientOrderId": "c2",
        "symbol": "BTCUSDT",
        "side": "BUY",
        "type": "MARKET",
        "status": "FILLED",
        "origQty": "0.01",
        "executedQty": "0.01",
        "avgPrice": "50000.0",
    }

    spot = BinanceSpotAdapter("k12345678", "s12345678", AccountMode.SPOT_TESTNET, lambda *a, **k: spot_client)
    fut = BinanceFuturesAdapter("k12345678", "s12345678", AccountMode.FUTURES_TESTNET, lambda *a, **k: fut_client)

    req = ExchangeOrderRequest(symbol="BTCUSDT", side="BUY", order_type="MARKET", quantity=0.01)
    spot_resp = spot.place_order(req)
    fut_resp = fut.place_order(req)

    spot_client.create_order.assert_called_once()
    spot_client.futures_create_order.assert_not_called()
    fut_client.futures_create_order.assert_called_once()
    fut_client.create_order.assert_not_called()
    assert spot_resp.exchange_order_id == "101"
    assert fut_resp.exchange_order_id == "202"


def test_live_trading_blocked_by_default(temp_db) -> None:
    cfg = Settings(live_trading_enabled=False, spot_live_api_key="livek", spot_live_api_secret="lives")
    with pytest.raises(ExchangeConfigError, match="Live trading is disabled"):
        get_exchange_adapter(AccountMode.LIVE, MarketType.SPOT, temp_db, settings=cfg)


def test_timeout_raises_exchange_timeout_error() -> None:
    fut_client = MagicMock()
    fut_client.futures_create_order.side_effect = TimeoutError("read timed out")
    fut = BinanceFuturesAdapter("k12345678", "s12345678", AccountMode.FUTURES_TESTNET, lambda *a, **k: fut_client)
    with pytest.raises(ExchangeTimeoutError):
        fut.place_order(ExchangeOrderRequest(symbol="BTCUSDT", side="BUY", order_type="MARKET", quantity=0.01))
