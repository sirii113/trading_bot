"""Pure Pandas/NumPy technical indicator calculations with zero look-ahead bias."""

from __future__ import annotations

import numpy as np
import pandas as pd


def sma(series: pd.Series, period: int = 20) -> pd.Series:
    """Simple Moving Average."""
    if period <= 0:
        raise ValueError("period must be positive")
    return series.astype(float).rolling(window=period, min_periods=period).mean()


def ema(series: pd.Series, period: int = 20) -> pd.Series:
    """Exponential Moving Average."""
    if period <= 0:
        raise ValueError("period must be positive")
    return series.astype(float).ewm(span=period, adjust=False, min_periods=period).mean()


def rsi(series: pd.Series, period: int = 14) -> pd.Series:
    """Wilder's Relative Strength Index (0-100)."""
    if period <= 0:
        raise ValueError("period must be positive")
    close = series.astype(float)
    delta = close.diff()
    gain = delta.clip(lower=0.0)
    loss = (-delta).clip(lower=0.0)

    avg_gain = gain.ewm(alpha=1.0 / period, adjust=False, min_periods=period).mean()
    avg_loss = loss.ewm(alpha=1.0 / period, adjust=False, min_periods=period).mean()

    rs = avg_gain / avg_loss.replace(0.0, np.nan)
    result = 100.0 - (100.0 / (1.0 + rs))
    # When avg_loss is 0 and avg_gain > 0, RSI is 100; when both 0, 50
    result = result.where(avg_loss != 0.0, np.where(avg_gain > 0.0, 100.0, 50.0))
    return result.where(close.index >= close.index[min(period - 1, len(close) - 1)])


def macd(
    series: pd.Series, fast: int = 12, slow: int = 26, signal: int = 9
) -> tuple[pd.Series, pd.Series, pd.Series]:
    """Moving Average Convergence Divergence: returns (macd_line, signal_line, histogram)."""
    if fast <= 0 or slow <= 0 or signal <= 0 or fast >= slow:
        raise ValueError("Invalid MACD periods: require 0 < fast < slow and signal > 0")
    close = series.astype(float)
    fast_ema = close.ewm(span=fast, adjust=False, min_periods=fast).mean()
    slow_ema = close.ewm(span=slow, adjust=False, min_periods=slow).mean()
    macd_line = fast_ema - slow_ema
    signal_line = macd_line.ewm(span=signal, adjust=False, min_periods=signal).mean()
    histogram = macd_line - signal_line
    return macd_line, signal_line, histogram


def bollinger_bands(
    series: pd.Series, period: int = 20, std_dev: float = 2.0
) -> tuple[pd.Series, pd.Series, pd.Series]:
    """Bollinger Bands: returns (upper_band, middle_band, lower_band)."""
    if period <= 1 or std_dev <= 0:
        raise ValueError("Bollinger period must be > 1 and std_dev > 0")
    close = series.astype(float)
    middle = sma(close, period=period)
    std = close.rolling(window=period, min_periods=period).std(ddof=0)
    upper = middle + std_dev * std
    lower = middle - std_dev * std
    return upper, middle, lower


def atr(df: pd.DataFrame, period: int = 14) -> pd.Series:
    """Average True Range."""
    if period <= 0:
        raise ValueError("period must be positive")
    high = df["high"].astype(float)
    low = df["low"].astype(float)
    prev_close = df["close"].astype(float).shift(1)
    tr = pd.concat(
        [
            high - low,
            (high - prev_close).abs(),
            (low - prev_close).abs(),
        ],
        axis=1,
    ).max(axis=1)
    return tr.ewm(alpha=1.0 / period, adjust=False, min_periods=period).mean()


def stochastic(
    df: pd.DataFrame, k_period: int = 14, d_period: int = 3
) -> tuple[pd.Series, pd.Series]:
    """Stochastic Oscillator: returns (%K, %D)."""
    if k_period <= 0 or d_period <= 0:
        raise ValueError("k_period and d_period must be positive")
    low_min = df["low"].astype(float).rolling(window=k_period, min_periods=k_period).min()
    high_max = df["high"].astype(float).rolling(window=k_period, min_periods=k_period).max()
    denom = (high_max - low_min).replace(0.0, np.nan)
    k = 100.0 * ((df["close"].astype(float) - low_min) / denom)
    k = k.fillna(50.0).where(low_min.notna())
    d = k.rolling(window=d_period, min_periods=d_period).mean()
    return k, d


def compute_all_indicators(df: pd.DataFrame) -> pd.DataFrame:
    """Return a copy of OHLCV DataFrame enriched with standard technical indicators."""
    out = df.copy()
    close = out["close"].astype(float)
    out["sma_20"] = sma(close, 20)
    out["sma_50"] = sma(close, 50)
    out["ema_12"] = ema(close, 12)
    out["ema_26"] = ema(close, 26)
    out["ema_50"] = ema(close, 50)
    out["rsi_14"] = rsi(close, 14)
    macd_line, macd_sig, macd_hist = macd(close, 12, 26, 9)
    out["macd"] = macd_line
    out["macd_signal"] = macd_sig
    out["macd_hist"] = macd_hist
    bb_up, bb_mid, bb_low = bollinger_bands(close, 20, 2.0)
    out["bb_upper"] = bb_up
    out["bb_middle"] = bb_mid
    out["bb_lower"] = bb_low
    out["atr_14"] = atr(out, 14)
    stoch_k, stoch_d = stochastic(out, 14, 3)
    out["stoch_k"] = stoch_k
    out["stoch_d"] = stoch_d
    return out
