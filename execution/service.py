"""Order execution service with risk gating, idempotency, reconciliation, and position tracking."""

from __future__ import annotations

import logging
import uuid
from dataclasses import dataclass
from typing import Any

from config.settings import AccountMode, MarketType
from database.db import Database, utc_now_iso
from exchange.base import (
    ExchangeAdapter,
    ExchangeError,
    ExchangeOrderRequest,
    ExchangeOrderResponse,
)
from exchange.factory import get_exchange_adapter
from risk_management.engine import RiskEngine

logger = logging.getLogger("tradepilot.execution")


class ExecutionError(Exception):
    """Raised when an order fails risk validation or execution."""


@dataclass
class OrderIntent:
    symbol: str
    side: str
    order_type: str
    quantity: float
    account_mode: AccountMode = AccountMode.PAPER
    market_type: MarketType = MarketType.FUTURES
    price: float | None = None
    stop_price: float | None = None
    stop_loss: float | None = None
    take_profit: float | None = None
    strategy_name: str = "manual"
    idempotency_key: str | None = None
    reduce_only: bool = False
    live_confirmation: str | None = None


class ExecutionService:
    """Coordinates risk validation, exchange routing, persistence, and reconciliation."""

    def __init__(
        self,
        db: Database,
        risk_engine: RiskEngine | None = None,
        price_resolver: Any | None = None,
    ) -> None:
        self.db = db
        self.risk_engine = risk_engine or RiskEngine(db)
        self.price_resolver = price_resolver

    def _resolve_adapter(
        self,
        account_mode: AccountMode,
        market_type: MarketType,
        adapter_override: ExchangeAdapter | None = None,
        live_confirmation: str | None = None,
    ) -> ExchangeAdapter:
        if adapter_override is not None:
            return adapter_override
        return get_exchange_adapter(
            account_mode=account_mode,
            market_type=market_type,
            db=self.db,
            price_resolver=self.price_resolver,
            live_confirmation=live_confirmation,
        )

    def submit_order(
        self,
        intent: OrderIntent,
        adapter_override: ExchangeAdapter | None = None,
    ) -> dict[str, Any]:
        """Validate, deduplicate, execute, and persist an order."""
        symbol = intent.symbol.strip().upper()
        side = intent.side.strip().upper()
        order_type = intent.order_type.strip().upper()
        if side not in ("BUY", "SELL"):
            raise ExecutionError(f"Invalid order side: {side}")
        if intent.quantity <= 0:
            raise ExecutionError("Order quantity must be > 0.")

        # Duplicate order protection
        if intent.idempotency_key:
            existing = self.db.fetch_one(
                "SELECT * FROM orders WHERE idempotency_key = ?",
                (intent.idempotency_key,),
            )
            if existing:
                return {"duplicate": True, "order": existing}

        adapter = self._resolve_adapter(
            intent.account_mode,
            intent.market_type,
            adapter_override=adapter_override,
            live_confirmation=intent.live_confirmation,
        )
        account_info = adapter.get_account_info()
        account_equity = float(account_info.get("total_balance", 0.0))

        # Determine reference price for risk check
        ref_price = intent.price
        if (ref_price is None or order_type == "MARKET") and self.price_resolver is not None:
            ref_price = float(self.price_resolver(symbol))
        if ref_price is None or ref_price <= 0:
            raise ExecutionError(f"Unable to determine valid reference price for {symbol}.")

        risk_check = self.risk_engine.validate_order(
            account_mode=intent.account_mode.value,
            symbol=symbol,
            side=side,
            quantity=intent.quantity,
            price=ref_price,
            account_equity=account_equity,
            stop_loss=intent.stop_loss,
            take_profit=intent.take_profit,
            reduce_only=intent.reduce_only,
        )
        if not risk_check.approved:
            raise ExecutionError(f"Risk validation rejected order: {'; '.join(risk_check.reasons)}")

        client_order_id = f"TP-{uuid.uuid4().hex[:12].upper()}"
        now = utc_now_iso()
        req = ExchangeOrderRequest(
            symbol=symbol,
            side=side,
            order_type=order_type,
            quantity=intent.quantity,
            price=intent.price,
            stop_price=intent.stop_price,
            client_order_id=client_order_id,
            reduce_only=intent.reduce_only,
        )

        try:
            resp = adapter.place_order(req)
        except ExchangeError as exc:
            order_id = self.db.execute(
                """
                INSERT INTO orders (
                    client_order_id, exchange_order_id, account_mode, market_type, symbol,
                    side, order_type, quantity, filled_quantity, price, avg_fill_price,
                    stop_price, status, strategy_name, idempotency_key, error_message, created_at, updated_at
                ) VALUES (?, NULL, ?, ?, ?, ?, ?, ?, 0.0, ?, 0.0, ?, 'FAILED', ?, ?, ?, ?, ?)
                """,
                (
                    client_order_id,
                    intent.account_mode.value,
                    intent.market_type.value,
                    symbol,
                    side,
                    order_type,
                    intent.quantity,
                    intent.price,
                    intent.stop_price,
                    intent.strategy_name,
                    intent.idempotency_key,
                    str(exc),
                    now,
                    now,
                ),
            )
            raise ExecutionError(f"Order #{order_id} failed on exchange: {exc}") from exc

        order_row = self._persist_order_and_fill(intent, resp, now)
        return {"duplicate": False, "order": order_row, "risk": risk_check.__dict__}

    def _persist_order_and_fill(
        self, intent: OrderIntent, resp: ExchangeOrderResponse, now: str
    ) -> dict[str, Any]:
        with self.db.transaction() as conn:
            cur = conn.execute(
                """
                INSERT INTO orders (
                    client_order_id, exchange_order_id, account_mode, market_type, symbol,
                    side, order_type, quantity, filled_quantity, price, avg_fill_price,
                    stop_price, status, strategy_name, idempotency_key, error_message, created_at, updated_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, NULL, ?, ?)
                """,
                (
                    resp.client_order_id,
                    resp.exchange_order_id,
                    intent.account_mode.value,
                    intent.market_type.value,
                    resp.symbol,
                    resp.side,
                    resp.order_type,
                    resp.quantity,
                    resp.filled_quantity,
                    resp.price,
                    resp.avg_fill_price,
                    resp.stop_price,
                    resp.status,
                    intent.strategy_name,
                    intent.idempotency_key,
                    now,
                    now,
                ),
            )
            order_id = int(cur.lastrowid)

            if resp.filled_quantity > 0 and resp.avg_fill_price > 0:
                self._apply_fill_to_positions(
                    conn=conn,
                    order_id=order_id,
                    account_mode=intent.account_mode.value,
                    market_type=intent.market_type.value,
                    symbol=resp.symbol,
                    side=resp.side,
                    fill_qty=resp.filled_quantity,
                    fill_price=resp.avg_fill_price,
                    fee=resp.fee,
                    stop_loss=intent.stop_loss,
                    take_profit=intent.take_profit,
                    strategy_name=intent.strategy_name,
                    now=now,
                )

            conn.execute(
                """
                INSERT INTO notifications (level, category, title, message, is_read, created_at)
                VALUES ('INFO', 'execution', ?, ?, 0, ?)
                """,
                (
                    f"Order {resp.status}: {resp.symbol}",
                    f"{resp.side} {resp.filled_quantity or resp.quantity} {resp.symbol} ({resp.order_type}) @ {resp.avg_fill_price or resp.price or 'MKT'}",
                    now,
                ),
            )

        row = self.db.fetch_one("SELECT * FROM orders WHERE id = ?", (order_id,))
        assert row is not None
        return row

    def _apply_fill_to_positions(
        self,
        conn: Any,
        order_id: int,
        account_mode: str,
        market_type: str,
        symbol: str,
        side: str,
        fill_qty: float,
        fill_price: float,
        fee: float,
        stop_loss: float | None,
        take_profit: float | None,
        strategy_name: str,
        now: str,
    ) -> None:
        pos = conn.execute(
            """
            SELECT * FROM positions
            WHERE account_mode = ? AND symbol = ? AND status = 'OPEN'
            ORDER BY id ASC LIMIT 1
            """,
            (account_mode, symbol),
        ).fetchone()

        realized_pnl = 0.0
        pos_side_for_buy = "LONG"
        pos_side_for_sell = "SHORT"

        if pos is None:
            new_side = pos_side_for_buy if side == "BUY" else pos_side_for_sell
            conn.execute(
                """
                INSERT INTO positions (
                    account_mode, market_type, symbol, side, quantity, entry_price,
                    mark_price, stop_loss, take_profit, unrealized_pnl, strategy_name, status, opened_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, 0.0, ?, 'OPEN', ?)
                """,
                (
                    account_mode,
                    market_type,
                    symbol,
                    new_side,
                    fill_qty,
                    fill_price,
                    fill_price,
                    stop_loss,
                    take_profit,
                    strategy_name,
                    now,
                ),
            )
            if account_mode == "paper":
                conn.execute(
                    "UPDATE paper_accounts SET cash_balance = cash_balance - ?, updated_at = ? WHERE account_mode = 'paper'",
                    (fee, now),
                )
        else:
            existing_qty = float(pos["quantity"])
            existing_entry = float(pos["entry_price"])
            is_same_direction = (pos["side"] == "LONG" and side == "BUY") or (
                pos["side"] == "SHORT" and side == "SELL"
            )
            if is_same_direction:
                new_qty = existing_qty + fill_qty
                new_entry = (existing_qty * existing_entry + fill_qty * fill_price) / new_qty
                conn.execute(
                    """
                    UPDATE positions SET quantity = ?, entry_price = ?, mark_price = ?,
                    stop_loss = COALESCE(?, stop_loss), take_profit = COALESCE(?, take_profit)
                    WHERE id = ?
                    """,
                    (new_qty, new_entry, fill_price, stop_loss, take_profit, pos["id"]),
                )
                if account_mode == "paper":
                    conn.execute(
                        "UPDATE paper_accounts SET cash_balance = cash_balance - ?, updated_at = ? WHERE account_mode = 'paper'",
                        (fee, now),
                    )
            else:
                close_qty = min(existing_qty, fill_qty)
                if pos["side"] == "LONG":
                    realized_pnl = (fill_price - existing_entry) * close_qty - fee
                else:
                    realized_pnl = (existing_entry - fill_price) * close_qty - fee

                remaining_qty = existing_qty - close_qty
                if remaining_qty <= 1e-9:
                    conn.execute(
                        "UPDATE positions SET quantity = 0, mark_price = ?, unrealized_pnl = 0.0, status = 'CLOSED', closed_at = ? WHERE id = ?",
                        (fill_price, now, pos["id"]),
                    )
                else:
                    conn.execute(
                        "UPDATE positions SET quantity = ?, mark_price = ? WHERE id = ?",
                        (remaining_qty, fill_price, pos["id"]),
                    )

                if account_mode == "paper":
                    conn.execute(
                        "UPDATE paper_accounts SET cash_balance = cash_balance + ?, updated_at = ? WHERE account_mode = 'paper'",
                        (realized_pnl, now),
                    )

        cur_trade = conn.execute(
            """
            INSERT INTO trades (
                order_id, account_mode, market_type, symbol, side, quantity,
                entry_price, exit_price, fee, realized_pnl, strategy_name, created_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                order_id,
                account_mode,
                market_type,
                symbol,
                side,
                fill_qty,
                fill_price,
                fill_price if realized_pnl != 0 else None,
                fee,
                round(realized_pnl, 4),
                strategy_name,
                now,
            ),
        )
        trade_id = int(cur_trade.lastrowid)
        # Auto-create journal entry stub for traceability
        conn.execute(
            """
            INSERT INTO trade_journal (
                trade_id, symbol, side, strategy_name, entry_price, exit_price, pnl,
                entry_reason, exit_reason, notes, tags_json, created_at, updated_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, '', '', '[]', ?, ?)
            """,
            (
                trade_id,
                symbol,
                side,
                strategy_name,
                fill_price,
                fill_price if realized_pnl != 0 else None,
                round(realized_pnl, 4),
                f"{strategy_name} {side} execution",
                now,
                now,
            ),
        )

    def reconcile_order(
        self, order_id: int, adapter_override: ExchangeAdapter | None = None
    ) -> dict[str, Any]:
        """Fetch latest status from exchange adapter and update local order record."""
        order = self.db.fetch_one("SELECT * FROM orders WHERE id = ?", (order_id,))
        if not order:
            raise ExecutionError(f"Order {order_id} not found.")
        if not order["exchange_order_id"]:
            return order

        adapter = self._resolve_adapter(
            AccountMode(order["account_mode"]),
            MarketType(order["market_type"]),
            adapter_override=adapter_override,
        )
        latest = adapter.get_order_status(order["symbol"], order["exchange_order_id"])
        now = utc_now_iso()
        delta_qty = max(0.0, latest.filled_quantity - float(order["filled_quantity"]))

        with self.db.transaction() as conn:
            conn.execute(
                """
                UPDATE orders SET status = ?, filled_quantity = ?, avg_fill_price = ?, updated_at = ?
                WHERE id = ?
                """,
                (latest.status, latest.filled_quantity, latest.avg_fill_price, now, order_id),
            )
            if delta_qty > 0 and latest.avg_fill_price > 0:
                self._apply_fill_to_positions(
                    conn=conn,
                    order_id=order_id,
                    account_mode=order["account_mode"],
                    market_type=order["market_type"],
                    symbol=order["symbol"],
                    side=order["side"],
                    fill_qty=delta_qty,
                    fill_price=latest.avg_fill_price,
                    fee=latest.fee,
                    stop_loss=None,
                    take_profit=None,
                    strategy_name=order["strategy_name"] or "reconciled",
                    now=now,
                )

        updated = self.db.fetch_one("SELECT * FROM orders WHERE id = ?", (order_id,))
        assert updated is not None
        return updated

    def cancel_order(
        self, order_id: int, adapter_override: ExchangeAdapter | None = None
    ) -> dict[str, Any]:
        order = self.db.fetch_one("SELECT * FROM orders WHERE id = ?", (order_id,))
        if not order:
            raise ExecutionError(f"Order {order_id} not found.")
        if order["status"] in ("FILLED", "CANCELED", "REJECTED", "FAILED"):
            raise ExecutionError(f"Cannot cancel order in status {order['status']}.")

        adapter = self._resolve_adapter(
            AccountMode(order["account_mode"]),
            MarketType(order["market_type"]),
            adapter_override=adapter_override,
        )
        if order["exchange_order_id"]:
            adapter.cancel_order(order["symbol"], order["exchange_order_id"])

        with self.db.transaction() as conn:
            conn.execute(
                "UPDATE orders SET status = 'CANCELED', updated_at = ? WHERE id = ?",
                (utc_now_iso(), order_id),
            )
        updated = self.db.fetch_one("SELECT * FROM orders WHERE id = ?", (order_id,))
        assert updated is not None
        return updated
