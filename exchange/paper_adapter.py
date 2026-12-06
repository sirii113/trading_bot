"""Deterministic local Paper Trading exchange adapter."""

from __future__ import annotations

import uuid
from typing import Any, Callable

from config.settings import AccountMode, MarketType
from database.db import Database, utc_now_iso
from exchange.base import (
    ExchangeAdapter,
    ExchangeError,
    ExchangeOrderRequest,
    ExchangeOrderResponse,
)


class PaperExchangeAdapter(ExchangeAdapter):
    """Simulated paper-trading exchange adapter backed by SQLite."""

    account_mode = AccountMode.PAPER
    base_url = "paper://local-simulator"

    def __init__(
        self,
        db: Database,
        market_type: MarketType = MarketType.FUTURES,
        price_resolver: Callable[[str], float] | None = None,
        fee_rate: float = 0.0004,
    ) -> None:
        self.db = db
        self.market_type = market_type
        self.price_resolver = price_resolver
        self.fee_rate = fee_rate

    def ping(self) -> bool:
        return True

    def get_account_info(self) -> dict[str, Any]:
        row = self.db.fetch_one(
            "SELECT initial_balance, cash_balance FROM paper_accounts WHERE account_mode = 'paper'"
        )
        cash = float(row["cash_balance"]) if row else 100000.0
        initial = float(row["initial_balance"]) if row else 100000.0
        open_positions = self.get_positions()
        unrealized = sum(float(p.get("unrealized_pnl", 0.0)) for p in open_positions)
        locked_margin = sum(float(p["quantity"]) * float(p["entry_price"]) for p in open_positions)
        total_equity = cash + unrealized
        return {
            "account_mode": self.account_mode.value,
            "market_type": self.market_type.value,
            "endpoint": self.base_url,
            "account_type": f"PAPER ({self.market_type.value.upper()})",
            "can_trade": True,
            "initial_balance": initial,
            "available_balance": max(0.0, cash - locked_margin * 0.1 if self.market_type == MarketType.FUTURES else cash),
            "total_balance": total_equity,
            "cash_balance": cash,
            "unrealized_pnl": unrealized,
            "balances": [{"asset": "USDT", "free": cash, "locked": 0.0}],
        }

    def get_positions(self) -> list[dict[str, Any]]:
        return self.db.fetch_all(
            """
            SELECT id, symbol, side, quantity, entry_price, mark_price, stop_loss, take_profit, unrealized_pnl, strategy_name, market_type
            FROM positions
            WHERE account_mode = 'paper' AND status = 'OPEN'
            ORDER BY opened_at DESC
            """
        )

    def place_order(self, request: ExchangeOrderRequest) -> ExchangeOrderResponse:
        symbol = request.symbol.upper()
        side = request.side.upper()
        order_type = request.order_type.upper()

        mark_price = request.price
        if mark_price is None or order_type == "MARKET":
            if self.price_resolver is None:
                raise ExchangeError(f"No live market price available for paper order on {symbol}.")
            mark_price = float(self.price_resolver(symbol))

        if mark_price <= 0:
            raise ExchangeError(f"Invalid mark price {mark_price} for {symbol}.")

        account = self.get_account_info()
        notional = request.quantity * mark_price
        fee = round(notional * self.fee_rate, 6)

        if order_type == "MARKET":
            if side == "BUY" and notional + fee > account["cash_balance"] * 10:
                raise ExchangeError("Insufficient paper margin/balance for order.")
            status = "FILLED"
            filled_qty = request.quantity
            avg_fill = mark_price
        else:
            status = "NEW"
            filled_qty = 0.0
            avg_fill = 0.0
            fee = 0.0

        exchange_order_id = f"PAPER-{uuid.uuid4().hex[:12].upper()}"
        client_order_id = request.client_order_id or f"TP-{uuid.uuid4().hex[:10].upper()}"

        return ExchangeOrderResponse(
            exchange_order_id=exchange_order_id,
            client_order_id=client_order_id,
            symbol=symbol,
            side=side,
            order_type=order_type,
            status=status,
            quantity=request.quantity,
            filled_quantity=filled_qty,
            avg_fill_price=avg_fill,
            price=request.price or mark_price,
            stop_price=request.stop_price,
            fee=fee,
            raw={"simulated": True, "timestamp": utc_now_iso()},
        )

    def get_order_status(self, symbol: str, exchange_order_id: str) -> ExchangeOrderResponse:
        row = self.db.fetch_one(
            "SELECT * FROM orders WHERE exchange_order_id = ? AND symbol = ?",
            (exchange_order_id, symbol.upper()),
        )
        if not row:
            raise ExchangeError(f"Paper order {exchange_order_id} not found.")
        return ExchangeOrderResponse(
            exchange_order_id=row["exchange_order_id"],
            client_order_id=row["client_order_id"],
            symbol=row["symbol"],
            side=row["side"],
            order_type=row["order_type"],
            status=row["status"],
            quantity=float(row["quantity"]),
            filled_quantity=float(row["filled_quantity"]),
            avg_fill_price=float(row["avg_fill_price"] or 0.0),
            price=row["price"],
            stop_price=row["stop_price"],
        )

    def cancel_order(self, symbol: str, exchange_order_id: str) -> dict[str, Any]:
        with self.db.transaction() as conn:
            conn.execute(
                "UPDATE orders SET status = 'CANCELED', updated_at = ? WHERE exchange_order_id = ? AND symbol = ?",
                (utc_now_iso(), exchange_order_id, symbol.upper()),
            )
        return {"orderId": exchange_order_id, "symbol": symbol.upper(), "status": "CANCELED"}
