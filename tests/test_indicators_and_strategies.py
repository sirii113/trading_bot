"""Tests for technical indicators and all 7 explainable strategies."""

from __future__ import annotations

import pandas as pd

from indicators.technical import (
    atr,
    bollinger_bands,
    compute_all_indicators,
    ema,
    macd,
    rsi,
    sma,
    stochastic,
)
from strategies.engine import STRATEGY_REGISTRY, evaluate_strategy


def test_all_technical_indicators(sample_ohlcv: pd.DataFrame) -> None:
    close = sample_ohlcv["close"]
    assert sma(close, 20).dropna().shape[0] > 100
    assert ema(close, 12).dropna().shape[0] > 100

    r = rsi(close, 14).dropna()
    assert (r >= 0).all() and (r <= 100).all()

    m_line, s_line, hist = macd(close)
    assert len(m_line) == len(close)
    assert (hist.dropna() == (m_line - s_line).dropna()).all()

    up, mid, low = bollinger_bands(close, 20, 2.0)
    valid = up.dropna().index
    assert (up.loc[valid] >= mid.loc[valid]).all()
    assert (mid.loc[valid] >= low.loc[valid]).all()

    a = atr(sample_ohlcv, 14).dropna()
    assert (a > 0).all()

    k, d = stochastic(sample_ohlcv, 14, 3)
    assert (k.dropna() >= 0).all() and (k.dropna() <= 100).all()
    assert d.dropna().shape[0] > 100

    enriched = compute_all_indicators(sample_ohlcv)
    for col in ("sma_20", "ema_12", "rsi_14", "macd", "bb_upper", "atr_14", "stoch_k"):
        assert col in enriched.columns


def test_all_strategies_generate_explainable_signals(sample_ohlcv: pd.DataFrame) -> None:
    assert len(STRATEGY_REGISTRY) == 7
    for strategy_id in STRATEGY_REGISTRY:
        sig = evaluate_strategy(sample_ohlcv, strategy_id)
        assert sig.signal in ("BUY", "SELL", "HOLD")
        assert 0.0 <= sig.confidence <= 1.0
        assert len(sig.reasons) >= 1
        assert sig.price > 0
