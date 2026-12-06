"""Tests for RiskEngine, ExecutionService, partial fills, idempotency, and Paper trading."""

from __future__ import annotations

from unittest.mock import MagicMock

import pytest

from config.settings import AccountMode, MarketType
from database.db import Database
from exchange.base import ExchangeOrderResponse
from execution.service import ExecutionError, ExecutionService, OrderIntent
from risk_management.engine import RiskEngine, calculate_position_size, calculate_risk_reward


def test_risk_calculations_and_kill_switch(temp_db: Database) -> None:
    rr = calculate_risk_reward(entry_price=100.0, stop_loss=95.0, take_profit=115.0, side="BUY")
    assert rr == 3.0

    qty = calculate_position_size(account_equity=100000.0, entry_price=50000.0, stop_loss=49000.0, risk_per_trade_pct=1.0)
    assert qty == 1.0  # $1000 risk / $1000 stop = 1.0 BTC

    risk = RiskEngine(temp_db)
    risk.set_kill_switch(True, "test")

    exec_svc = ExecutionService(temp_db, risk_engine=risk, price_resolver=lambda s: 50000.0)
    with pytest.raises(ExecutionError, match="kill switch is ACTIVE"):
        exec_svc.submit_order(
            OrderIntent(symbol="BTCUSDT", side="BUY", order_type="MARKET", quantity=0.01)
        )


def test_paper_order_idempotency_and_partial_fill_reconciliation(temp_db: Database) -> None:
    exec_svc = ExecutionService(temp_db, price_resolver=lambda s: 50000.0)

    first = exec_svc.submit_order(
        OrderIntent(
            symbol="BTCUSDT",
            side="BUY",
            order_type="MARKET",
            quantity=0.1,
            stop_loss=48000.0,
            take_profit=54000.0,
            idempotency_key="idem-key-001",
        )
    )
    assert first["duplicate"] is False
    assert first["order"]["status"] == "FILLED"

    # Duplicate key returns existing order without placing a second one
    dup = exec_svc.submit_order(
        OrderIntent(
            symbol="BTCUSDT",
            side="BUY",
            order_type="MARKET",
            quantity=0.1,
            idempotency_key="idem-key-001",
        )
    )
    assert dup["duplicate"] is True
    assert dup["order"]["id"] == first["order"]["id"]

    # Partial fill -> reconciliation
    mock_adapter = MagicMock()
    mock_adapter.get_account_info.return_value = {"total_balance": 100000.0}
    mock_adapter.place_order.return_value = ExchangeOrderResponse(
        exchange_order_id="EX-999",
        client_order_id="CL-999",
        symbol="ETHUSDT",
        side="BUY",
        order_type="LIMIT",
        status="PARTIALLY_FILLED",
        quantity=1.0,
        filled_quantity=0.4,
        avg_fill_price=3000.0,
        price=3000.0,
        fee=0.48,
    )
    partial = exec_svc.submit_order(
        OrderIntent(
            symbol="ETHUSDT",
            side="BUY",
            order_type="LIMIT",
            quantity=1.0,
            price=3000.0,
            account_mode=AccountMode.FUTURES_TESTNET,
            market_type=MarketType.FUTURES,
        ),
        adapter_override=mock_adapter,
    )
    assert partial["order"]["status"] == "PARTIALLY_FILLED"
    assert partial["order"]["filled_quantity"] == 0.4

    mock_adapter.get_order_status.return_value = ExchangeOrderResponse(
        exchange_order_id="EX-999",
        client_order_id="CL-999",
        symbol="ETHUSDT",
        side="BUY",
        order_type="LIMIT",
        status="FILLED",
        quantity=1.0,
        filled_quantity=1.0,
        avg_fill_price=3000.0,
        price=3000.0,
        fee=0.72,
    )
    reconciled = exec_svc.reconcile_order(partial["order"]["id"], adapter_override=mock_adapter)
    assert reconciled["status"] == "FILLED"
    assert reconciled["filled_quantity"] == 1.0
