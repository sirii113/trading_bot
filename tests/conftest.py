"""Shared pytest fixtures for TradePilot AI."""

from __future__ import annotations

import math
from pathlib import Path
from unittest.mock import MagicMock

import pandas as pd
import pytest

from database.db import Database


@pytest.fixture()
def temp_db(tmp_path: Path) -> Database:
    """Provide an isolated SQLite database per test."""
    return Database(db_path=tmp_path / "test_tradepilot.db")


@pytest.fixture()
def sample_ohlcv() -> pd.DataFrame:
    """Generate deterministic 240-bar OHLCV DataFrame for indicator/strategy/ML unit tests."""
    rows = []
    base_ts = 1_700_000_000_000
    price = 50000.0
    for i in range(240):
        wave = math.sin(i / 8.0) * 650.0 + math.cos(i / 19.0) * 350.0
        open_p = price
        close_p = 50000.0 + i * 18.0 + wave
        high_p = max(open_p, close_p) + 180.0
        low_p = min(open_p, close_p) - 160.0
        rows.append(
            {
                "timestamp": base_ts + i * 3_600_000,
                "open": round(open_p, 2),
                "high": round(high_p, 2),
                "low": round(low_p, 2),
                "close": round(close_p, 2),
                "volume": 1200.0 + (i % 15) * 85.0,
            }
        )
        price = close_p
    return pd.DataFrame(rows)


@pytest.fixture()
def mock_market_service(sample_ohlcv: pd.DataFrame) -> MagicMock:
    """Mocked MarketDataService returning deterministic OHLCV and ticker prices."""
    svc = MagicMock()
    svc.get_klines.return_value = sample_ohlcv.copy()
    svc.get_ticker_price.return_value = float(sample_ohlcv.iloc[-1]["close"])
    svc.get_24h_tickers.return_value = [
        {
            "symbol": "BTCUSDT",
            "last_price": float(sample_ohlcv.iloc[-1]["close"]),
            "price_change_pct": 2.15,
            "high_24h": 55200.0,
            "low_24h": 52100.0,
            "volume_24h": 18500.0,
            "quote_volume_24h": 980_000_000.0,
        }
    ]
    return svc
