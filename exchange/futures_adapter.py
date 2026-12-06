"""Binance USD-M Futures exchange adapter (Futures Testnet and Live strictly isolated)."""

from __future__ import annotations

import logging
from typing import Any, Callable

from binance.client import Client
from binance.exceptions import BinanceAPIException, BinanceRequestException

from config.settings import (
    FUTURES_LIVE_REST_URL,
    FUTURES_TESTNET_REST_URL,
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

logger = logging.getLogger("tradepilot.exchange.futures")


class BinanceFuturesAdapter(ExchangeAdapter):
    """Adapter exclusively for Binance USD-M Futures API (Futures Testnet or Futures Live)."""

    market_type = MarketType.FUTURES

    def __init__(
        self,
        api_key: str,
        api_secret: str,
        account_mode: AccountMode = AccountMode.FUTURES_TESTNET,
        client_factory: Callable[..., Any] | None = None,
        timeout: int = 10,
    ) -> None:
        if account_mode not in (AccountMode.FUTURES_TESTNET, AccountMode.LIVE):
            raise ExchangeConfigError(
                f"BinanceFuturesAdapter only supports FUTURES_TESTNET or LIVE, got {account_mode.value}"
            )
        if not api_key or not api_secret:
            raise ExchangeConfigError("Futures API_KEY and API_SECRET are required.")

        self.account_mode = account_mode
        self.base_url = (
            FUTURES_TESTNET_REST_URL
            if account_mode == AccountMode.FUTURES_TESTNET
            else FUTURES_LIVE_REST_URL
        )
        factory = client_factory or Client
        self.client = factory(
            api_key,
            api_secret,
            testnet=(account_mode == AccountMode.FUTURES_TESTNET),
            requests_params={"timeout": timeout},
        )
        # Ensure explicit USD-M Futures REST URL (never Spot URL)
        self.client.FUTURES_URL = f"{self.base_url}/fapi"

    def _wrap_call(self, fn: Callable[[], Any]) -> Any:
        try:
            return fn()
        except TimeoutError as exc:
            raise ExchangeTimeoutError(f"Futures exchange request timed out: {exc}") from exc
        except BinanceRequestException as exc:
            raise ExchangeError(f"Futures request error: {exc}") from exc
        except BinanceAPIException as exc:
            raise ExchangeError(f"Futures API error ({exc.code}): {exc.message}") from exc
        except Exception as exc:
            if "timed out" in str(exc).lower() or "timeout" in str(exc).lower():
                raise ExchangeTimeoutError(f"Futures exchange request timed out: {exc}") from exc
            raise ExchangeError(f"Futures exchange failure: {exc}") from exc

    def ping(self) -> bool:
        self._wrap_call(self.client.futures_ping)
        return True

    def get_account_info(self) -> dict[str, Any]:
        raw = self._wrap_call(self.client.futures_account)
        balances = self._wrap_call(self.client.futures_account_balance)
        usdt = next((b for b in balances if b.get("asset") == "USDT"), {})
        available = float(usdt.get("availableBalance", raw.get("availableBalance", 0.0)))
        total = float(usdt.get("balance", raw.get("totalWalletBalance", 0.0)))
        return {
            "account_mode": self.account_mode.value,
            "market_type": self.market_type.value,
            "endpoint": self.base_url,
            "account_type": "USD-M FUTURES",
            "can_trade": bool(raw.get("canTrade", True)),
            "available_balance": available,
            "total_balance": total,
            "unrealized_pnl": float(raw.get("totalUnrealizedProfit", 0.0)),
            "balances": [
                {
                    "asset": b.get("asset"),
                    "free": float(b.get("availableBalance", 0.0)),
                    "locked": max(0.0, float(b.get("balance", 0.0)) - float(b.get("availableBalance", 0.0))),
                }
                for b in balances
                if float(b.get("balance", 0.0)) > 0
            ],
        }

    def get_positions(self) -> list[dict[str, Any]]:
        raw = self._wrap_call(self.client.futures_position_information)
        positions: list[dict[str, Any]] = []
        for p in raw:
            amt = float(p.get("positionAmt", 0.0))
            if amt == 0:
                continue
            positions.append(
                {
                    "symbol": p["symbol"],
                    "side": "LONG" if amt > 0 else "SHORT",
                    "quantity": abs(amt),
                    "entry_price": float(p.get("entryPrice", 0.0)),
                    "mark_price": float(p.get("markPrice", 0.0)),
                    "unrealized_pnl": float(p.get("unRealizedProfit", 0.0)),
                    "leverage": int(float(p.get("leverage", 1))),
                    "market_type": self.market_type.value,
                }
            )
        return positions

    def place_order(self, request: ExchangeOrderRequest) -> ExchangeOrderResponse:
        params: dict[str, Any] = {
            "symbol": request.symbol.upper(),
            "side": request.side.upper(),
            "type": request.order_type.upper(),
            "quantity": request.quantity,
        }
        if request.client_order_id:
            params["newClientOrderId"] = request.client_order_id
        if request.reduce_only:
            params["reduceOnly"] = True
        if request.order_type.upper() == "LIMIT":
            if request.price is None or request.price <= 0:
                raise ExchangeConfigError("Futures LIMIT order requires a positive price.")
            params["price"] = request.price
            params["timeInForce"] = request.time_in_force
        elif request.order_type.upper() in ("STOP_MARKET", "TAKE_PROFIT_MARKET"):
            if request.stop_price is None or request.stop_price <= 0:
                raise ExchangeConfigError(f"Futures {request.order_type} requires stop_price.")
            params["stopPrice"] = request.stop_price
        elif request.order_type.upper() in ("STOP", "TAKE_PROFIT"):
            if request.price is None or request.stop_price is None:
                raise ExchangeConfigError(f"Futures {request.order_type} requires price and stop_price.")
            params["price"] = request.price
            params["stopPrice"] = request.stop_price
            params["timeInForce"] = request.time_in_force

        raw = self._wrap_call(lambda: self.client.futures_create_order(**params))
        return self._normalize_order(raw, request)

    def get_order_status(self, symbol: str, exchange_order_id: str) -> ExchangeOrderResponse:
        raw = self._wrap_call(
            lambda: self.client.futures_get_order(symbol=symbol.upper(), orderId=int(exchange_order_id))
        )
        return self._normalize_order(raw)

    def cancel_order(self, symbol: str, exchange_order_id: str) -> dict[str, Any]:
        return self._wrap_call(
            lambda: self.client.futures_cancel_order(symbol=symbol.upper(), orderId=int(exchange_order_id))
        )

    @staticmethod
    def _normalize_order(
        raw: dict[str, Any], request: ExchangeOrderRequest | None = None
    ) -> ExchangeOrderResponse:
        executed_qty = float(raw.get("executedQty", 0.0))
        avg_price = float(raw.get("avgPrice", 0.0))
        price = float(raw["price"]) if raw.get("price") not in (None, "", "0", "0.00000000") else (request.price if request else None)
        if avg_price == 0.0 and executed_qty > 0 and price:
            avg_price = price
        return ExchangeOrderResponse(
            exchange_order_id=str(raw.get("orderId", "")),
            client_order_id=str(raw.get("clientOrderId") or (request.client_order_id if request else "")),
            symbol=str(raw.get("symbol") or (request.symbol if request else "")),
            side=str(raw.get("side") or (request.side if request else "")),
            order_type=str(raw.get("type") or (request.order_type if request else "")),
            status=str(raw.get("status", "NEW")),
            quantity=float(raw.get("origQty", request.quantity if request else 0.0)),
            filled_quantity=executed_qty,
            avg_fill_price=avg_price,
            price=price,
            stop_price=float(raw["stopPrice"]) if raw.get("stopPrice") else (request.stop_price if request else None),
            raw=raw,
        )
