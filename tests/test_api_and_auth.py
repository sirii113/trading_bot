"""Integration tests for FastAPI endpoints, JWT auth, password reset, journal, and secret redaction."""

from __future__ import annotations

import logging

from fastapi.testclient import TestClient

from api.app import create_app
from config.logging_config import SecretRedactingFilter, redact_secret


def test_secret_redaction() -> None:
    assert redact_secret("my_super_secret_api_key_12345") == "my_s...2345"
    flt = SecretRedactingFilter(extra_secrets=["my_super_secret_api_key_12345"])
    record = logging.LogRecord(
        name="test",
        level=logging.INFO,
        pathname=__file__,
        lineno=1,
        msg="Using key my_super_secret_api_key_12345",
        args=(),
        exc_info=None,
    )
    flt.filter(record)
    assert "my_super_secret_api_key_12345" not in record.msg


def test_full_api_and_auth_flow(temp_db, mock_market_service) -> None:
    app = create_app(db=temp_db, market_service=mock_market_service)
    client = TestClient(app)

    # Health check
    h = client.get("/api/health")
    assert h.status_code == 200
    assert h.json()["default_mode"] == "paper"

    # Protected route requires auth
    assert client.get("/api/dashboard/overview").status_code == 401

    # Register & Login
    reg = client.post(
        "/api/auth/register",
        json={"email": "trader@tradepilot.ai", "full_name": "Test Trader", "password": "Password123!"},
    )
    assert reg.status_code == 200
    token = reg.json()["access_token"]
    headers = {"Authorization": f"Bearer {token}"}

    # Password reset flow
    fg = client.post("/api/auth/forgot-password", json={"email": "trader@tradepilot.ai"})
    assert fg.status_code == 200
    reset_tok = fg.json()["reset_token"]
    assert reset_tok
    rst = client.post(
        "/api/auth/reset-password",
        json={"email": "trader@tradepilot.ai", "reset_token": reset_tok, "new_password": "NewPassword123!"},
    )
    assert rst.status_code == 200
    assert client.post("/api/auth/login", json={"email": "trader@tradepilot.ai", "password": "NewPassword123!"}).status_code == 200

    # Dashboard overview
    ov = client.get("/api/dashboard/overview?account_mode=paper", headers=headers)
    assert ov.status_code == 200
    assert ov.json()["portfolio"]["account_balance"] == 100000.0

    # Submit paper order
    order_res = client.post(
        "/api/orders",
        headers=headers,
        json={"symbol": "BTCUSDT", "side": "BUY", "order_type": "MARKET", "quantity": 0.01},
    )
    assert order_res.status_code == 200
    assert order_res.json()["order"]["status"] == "FILLED"

    # Backtest
    bt = client.post(
        "/api/backtests/run",
        headers=headers,
        json={"strategy_type": "ema_crossover", "symbol": "BTCUSDT", "timeframe": "1h"},
    )
    assert bt.status_code == 200
    assert "sharpe_ratio" in bt.json()["metrics"]

    # Journal create & search
    j = client.post(
        "/api/journal",
        headers=headers,
        json={
            "symbol": "BTCUSDT",
            "side": "BUY",
            "strategy_name": "ema_crossover",
            "entry_price": 52000.0,
            "entry_reason": "EMA bullish cross",
            "tags": ["breakout"],
        },
    )
    assert j.status_code == 200
    assert len(client.get("/api/journal?search=breakout", headers=headers).json()["entries"]) >= 1

    # CSV export
    csv_res = client.get("/api/analytics/export/trades.csv?account_mode=paper", headers=headers)
    assert csv_res.status_code == 200
    assert "symbol" in csv_res.text
