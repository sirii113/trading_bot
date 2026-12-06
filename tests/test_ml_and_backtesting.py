"""Tests for chronological ML pipeline and causal backtesting engine."""

from __future__ import annotations

from pathlib import Path

import pandas as pd

from ai_models.pipeline import MLService, build_supervised_dataset
from backtesting.engine import BacktestConfig, BacktestEngine
from database.db import Database


def test_ml_chronological_pipeline_no_leakage(
    temp_db: Database, sample_ohlcv: pd.DataFrame, tmp_path: Path
) -> None:
    X, y, r = build_supervised_dataset(sample_ohlcv, horizon=1)
    assert len(X) == len(y) == len(r)
    assert not X.isna().any().any()

    ml = MLService(db=temp_db, models_dir=tmp_path / "models")
    results = ml.compare_models(sample_ohlcv, symbol="BTCUSDT", timeframe="1h")
    assert len(results) == 3

    for res in results:
        m = res["metrics"]
        assert m["train_samples"] + m["test_samples"] == len(X)
        assert 0.0 <= m["accuracy"] <= 1.0
        assert 0.0 <= m["precision"] <= 1.0
        assert 0.0 <= m["recall"] <= 1.0
        assert 0.0 <= m["f1"] <= 1.0
        assert "NOT guaranteed probability of profit" in res["disclaimer"]
        assert res["latest_prediction"]["signal"] in ("BUY", "SELL", "HOLD")


def test_backtesting_engine_metrics_and_walk_forward(
    temp_db: Database, sample_ohlcv: pd.DataFrame
) -> None:
    engine = BacktestEngine(db=temp_db)
    cfg = BacktestConfig(
        strategy_type="ema_crossover",
        symbol="BTCUSDT",
        timeframe="1h",
        initial_capital=10000.0,
        fee_bps=4.0,
        slippage_bps=2.0,
        position_size_pct=25.0,
        stop_loss_pct=2.0,
        take_profit_pct=4.0,
    )
    res = engine.run_and_persist(sample_ohlcv, cfg)
    assert res["id"] is not None
    m = res["metrics"]
    assert m["final_capital"] > 0
    assert 0.0 <= m["win_rate_pct"] <= 100.0
    assert m["max_drawdown_pct"] >= 0.0
    assert len(res["equity_curve"]) == len(sample_ohlcv)
    assert len(res["walk_forward"]) >= 2
    assert len(res["assumptions"]) >= 3
