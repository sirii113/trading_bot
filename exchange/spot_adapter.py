"""Binance Spot exchange adapter (Spot Testnet and Spot Live strictly isolated)."""

from __future__ import annotations

import logging
from typing import Any, Callable

from binance.client import Client
from binance.exceptions import BinanceAPIException, BinanceRequestException

from config.settings import (
    SPOT_LIVE_REST_URL,
    SPOT_TESTNET_REST_URL,
    AccountMode,
    MarketType,
)
from exchange.base import (
    ExchangeAdapter,
    ExchangeConfigError,
    ExchangeError,
    ExchangeOrderRequest,
    ExchangeOrderResponse,
    ExchangeTimeoutError,
)

logger = logging.getLogger("tradepilot.exchange.spot")


class BinanceSpotAdapter(ExchangeAdapter):
    """Adapter exclusively for Binance Spot API (Spot Testnet or Spot Live)."""

    market_type = MarketType.SPOT

    def __init__(
        self,
        api_key: str,
        api_secret: str,
        account_mode: AccountMode = AccountMode.SPOT_TESTNET,
        client_factory: Callable[..., Any] | None = None,
        timeout: int = 10,
    ) -> None:
        if account_mode not in (AccountMode.SPOT_TESTNET, AccountMode.LIVE):
            raise ExchangeConfigError(
                f"BinanceSpotAdapter only supports SPOT_TESTNET or LIVE, got {account_mode.value}"
            )
        if not api_key or not api_secret:
            raise ExchangeConfigError("Spot API_KEY and API_SECRET are required.")

        self.account_mode = account_mode
        self.base_url = (
            SPOT_TESTNET_REST_URL if account_mode == AccountMode.SPOT_TESTNET else SPOT_LIVE_REST_URL
        )
        factory = client_factory or Client
        self.client = factory(
            api_key,
            api_secret,
            testnet=(account_mode == AccountMode.SPOT_TESTNET),
            requests_params={"timeout": timeout},
        )
        # Ensure explicit Spot REST URL
        self.client.API_URL = self.base_url

    def _wrap_call(self, fn: Callable[[], Any]) -> Any:
        try:
            return fn()
        except TimeoutError as exc:
            raise ExchangeTimeoutError(f"Spot exchange request timed out: {exc}") from exc
        except BinanceRequestException as exc:
            raise ExchangeError(f"Spot request error: {exc}") from exc
        except BinanceAPIException as exc:
            raise ExchangeError(f"Spot API error ({exc.code}): {exc.message}") from exc
        except Exception as exc:
            if "timed out" in str(exc).lower() or "timeout" in str(exc).lower():
                raise ExchangeTimeoutError(f"Spot exchange request timed out: {exc}") from exc
            raise ExchangeError(f"Spot exchange failure: {exc}") from exc

    def ping(self) -> bool:
        self._wrap_call(self.client.ping)
        return True

    def get_account_info(self) -> dict[str, Any]:
        raw = self._wrap_call(self.client.get_account)
        balances = [
            {
                "asset": b["asset"],
                "free": float(b.get("free", 0.0)),
                "locked": float(b.get("locked", 0.0)),
            }
            for b in raw.get("balances", [])
            if float(b.get("free", 0.0)) > 0 or float(b.get("locked", 0.0)) > 0
        ]
        usdt = next((b for b in balances if b["asset"] == "USDT"), {"free": 0.0, "locked": 0.0})
        return {
            "account_mode": self.account_mode.value,
            "market_type": self.market_type.value,
            "endpoint": self.base_url,
            "account_type": raw.get("accountType", "SPOT"),
            "can_trade": bool(raw.get("canTrade", True)),
            "available_balance": usdt["free"],
            "total_balance": usdt["free"] + usdt["locked"],
            "balances": balances,
        }

    def get_positions(self) -> list[dict[str, Any]]:
        # Spot accounts hold asset balances rather than leveraged positions
        info = self.get_account_info()
        return [
            {
                "symbol": f"{b['asset']}USDT",
                "asset": b["asset"],
                "side": "LONG",
                "quantity": b["free"] + b["locked"],
                "market_type": self.market_type.value,
            }
            for b in info["balances"]
            if b["asset"] != "USDT"
        ]

    def place_order(self, request: ExchangeOrderRequest) -> ExchangeOrderResponse:
        params: dict[str, Any] = {
            "symbol": request.symbol.upper(),
            "side": request.side.upper(),
            "type": request.order_type.upper(),
            "quantity": request.quantity,
        }
        if request.client_order_id:
            params["newClientOrderId"] = request.client_order_id
        if request.order_type.upper() == "LIMIT":
            if request.price is None or request.price <= 0:
                raise ExchangeConfigError("Spot LIMIT order requires a positive price.")
            params["price"] = request.price
            params["timeInForce"] = request.time_in_force
        elif request.order_type.upper() in ("STOP_LOSS_LIMIT", "TAKE_PROFIT_LIMIT"):
            if request.price is None or request.stop_price is None:
                raise ExchangeConfigError(f"Spot {request.order_type} requires price and stop_price.")
            params["price"] = request.price
            params["stopPrice"] = request.stop_price
            params["timeInForce"] = request.time_in_force

        raw = self._wrap_call(lambda: self.client.create_order(**params))
        return self._normalize_order(raw, request)

    def get_order_status(self, symbol: str, exchange_order_id: str) -> ExchangeOrderResponse:
        raw = self._wrap_call(
            lambda: self.client.get_order(symbol=symbol.upper(), orderId=int(exchange_order_id))
        )
        return self._normalize_order(raw)

    def cancel_order(self, symbol: str, exchange_order_id: str) -> dict[str, Any]:
        return self._wrap_call(
            lambda: self.client.cancel_order(symbol=symbol.upper(), orderId=int(exchange_order_id))
        )

    @staticmethod
    def _normalize_order(
        raw: dict[str, Any], request: ExchangeOrderRequest | None = None
    ) -> ExchangeOrderResponse:
        executed_qty = float(raw.get("executedQty", 0.0))
        cummulative_quote = float(raw.get("cummulativeQuoteQty", 0.0))
        price = float(raw["price"]) if raw.get("price") not in (None, "", "0", "0.00000000") else (request.price if request else None)
        avg_fill = (
            cummulative_quote / executed_qty
            if executed_qty > 0 and cummulative_quote > 0
            else (price or 0.0)
        )
        return ExchangeOrderResponse(
            exchange_order_id=str(raw.get("orderId", "")),
            client_order_id=str(raw.get("clientOrderId") or (request.client_order_id if request else "")),
            symbol=str(raw.get("symbol") or (request.symbol if request else "")),
            side=str(raw.get("side") or (request.side if request else "")),
            order_type=str(raw.get("type") or (request.order_type if request else "")),
            status=str(raw.get("status", "NEW")),
            quantity=float(raw.get("origQty", request.quantity if request else 0.0)),
            filled_quantity=executed_qty,
            avg_fill_price=avg_fill,
            price=price,
            stop_price=float(raw["stopPrice"]) if raw.get("stopPrice") else (request.stop_price if request else None),
            raw=raw,
        )
