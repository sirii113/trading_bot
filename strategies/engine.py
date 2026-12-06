"""Explainable algorithmic trading strategies with zero look-ahead bias."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

import numpy as np
import pandas as pd

from indicators.technical import atr, bollinger_bands, ema, macd, rsi


@dataclass
class StrategySignal:
    """Explainable trading signal produced by a strategy."""

    strategy: str
    signal: str  # BUY | SELL | HOLD
    confidence: float  # 0.0 to 1.0
    price: float
    reasons: list[str] = field(default_factory=list)
    metrics: dict[str, float] = field(default_factory=dict)


STRATEGY_REGISTRY: dict[str, dict[str, Any]] = {
    "ema_crossover": {
        "name": "EMA Crossover",
        "description": "Generates BUY when fast EMA crosses above slow EMA and SELL on bearish crossover.",
        "default_params": {"fast_period": 12, "slow_period": 26},
    },
    "rsi": {
        "name": "RSI Mean Reversion",
        "description": "Buys oversold recoveries (RSI crossing up from oversold) and sells overbought reversals.",
        "default_params": {"period": 14, "oversold": 30.0, "overbought": 70.0},
    },
    "macd": {
        "name": "MACD Momentum",
        "description": "Tracks MACD line vs signal line crossovers and histogram momentum.",
        "default_params": {"fast": 12, "slow": 26, "signal": 9},
    },
    "bollinger": {
        "name": "Bollinger Bands",
        "description": "Mean-reversion / band-touch strategy using upper and lower Bollinger Bands.",
        "default_params": {"period": 20, "std_dev": 2.0},
    },
    "breakout": {
        "name": "Donchian Breakout",
        "description": "Enters BUY on N-bar high breakout and SELL on N-bar low breakdown.",
        "default_params": {"lookback": 20},
    },
    "trend_following": {
        "name": "Trend Following (EMA + ATR)",
        "description": "Follows sustained trend above/below medium EMA filtered by ATR expansion.",
        "default_params": {"ema_period": 50, "atr_period": 14},
    },
    "combined": {
        "name": "Combined Multi-Indicator",
        "description": "Weighted confluence of EMA trend, RSI regime, MACD momentum, and Bollinger position.",
        "default_params": {"ema_fast": 12, "ema_slow": 26, "rsi_period": 14},
    },
}


def list_strategies() -> list[dict[str, Any]]:
    """Return metadata for all available strategies."""
    return [{"id": k, **v} for k, v in STRATEGY_REGISTRY.items()]


def generate_signal_series(
    df: pd.DataFrame, strategy_type: str, params: dict[str, Any] | None = None
) -> pd.DataFrame:
    """Compute vectorised historical signals ('BUY', 'SELL', 'HOLD') and reasons without look-ahead."""
    if strategy_type not in STRATEGY_REGISTRY:
        raise ValueError(f"Unknown strategy '{strategy_type}'. Available: {list(STRATEGY_REGISTRY)}")

    merged_params = {**STRATEGY_REGISTRY[strategy_type]["default_params"], **(params or {})}
    out = df.copy().reset_index(drop=True)
    close = out["close"].astype(float)
    signals = pd.Series("HOLD", index=out.index)
    confidences = pd.Series(0.0, index=out.index)

    if strategy_type == "ema_crossover":
        fast_p = int(merged_params["fast_period"])
        slow_p = int(merged_params["slow_period"])
        f_ema = ema(close, fast_p)
        s_ema = ema(close, slow_p)
        out["ema_fast"] = f_ema
        out["ema_slow"] = s_ema
        cross_up = (f_ema > s_ema) & (f_ema.shift(1) <= s_ema.shift(1))
        cross_dn = (f_ema < s_ema) & (f_ema.shift(1) >= s_ema.shift(1))
        signals = np.where(cross_up, "BUY", np.where(cross_dn, "SELL", "HOLD"))
        spread = ((f_ema - s_ema).abs() / close.replace(0, np.nan)).fillna(0.0)
        confidences = np.where(signals != "HOLD", np.clip(0.55 + spread * 20, 0.55, 0.92), 0.35)

    elif strategy_type == "rsi":
        period = int(merged_params["period"])
        oversold = float(merged_params["oversold"])
        overbought = float(merged_params["overbought"])
        r = rsi(close, period)
        out["rsi"] = r
        buy_cond = (r > oversold) & (r.shift(1) <= oversold)
        sell_cond = (r < overbought) & (r.shift(1) >= overbought)
        signals = np.where(buy_cond, "BUY", np.where(sell_cond, "SELL", "HOLD"))
        confidences = np.where(signals != "HOLD", 0.72, 0.30)

    elif strategy_type == "macd":
        m_line, s_line, hist = macd(
            close,
            int(merged_params["fast"]),
            int(merged_params["slow"]),
            int(merged_params["signal"]),
        )
        out["macd"] = m_line
        out["macd_signal"] = s_line
        out["macd_hist"] = hist
        buy_cond = (m_line > s_line) & (m_line.shift(1) <= s_line.shift(1))
        sell_cond = (m_line < s_line) & (m_line.shift(1) >= s_line.shift(1))
        signals = np.where(buy_cond, "BUY", np.where(sell_cond, "SELL", "HOLD"))
        confidences = np.where(signals != "HOLD", 0.70, 0.35)

    elif strategy_type == "bollinger":
        up, mid, low = bollinger_bands(
            close, int(merged_params["period"]), float(merged_params["std_dev"])
        )
        out["bb_upper"] = up
        out["bb_middle"] = mid
        out["bb_lower"] = low
        buy_cond = (close <= low) & (close.shift(1) > low.shift(1))
        sell_cond = (close >= up) & (close.shift(1) < up.shift(1))
        signals = np.where(buy_cond, "BUY", np.where(sell_cond, "SELL", "HOLD"))
        confidences = np.where(signals != "HOLD", 0.68, 0.30)

    elif strategy_type == "breakout":
        lb = int(merged_params["lookback"])
        prev_high = out["high"].astype(float).shift(1).rolling(lb, min_periods=lb).max()
        prev_low = out["low"].astype(float).shift(1).rolling(lb, min_periods=lb).min()
        out["donchian_high"] = prev_high
        out["donchian_low"] = prev_low
        buy_cond = close > prev_high
        sell_cond = close < prev_low
        signals = np.where(buy_cond, "BUY", np.where(sell_cond, "SELL", "HOLD"))
        confidences = np.where(signals != "HOLD", 0.74, 0.30)

    elif strategy_type == "trend_following":
        ema_p = int(merged_params["ema_period"])
        atr_p = int(merged_params["atr_period"])
        trend_ema = ema(close, ema_p)
        atr_val = atr(out, atr_p)
        out["trend_ema"] = trend_ema
        out["atr"] = atr_val
        buy_cond = (close > trend_ema + 0.25 * atr_val) & (close.shift(1) <= trend_ema.shift(1) + 0.25 * atr_val.shift(1))
        sell_cond = (close < trend_ema - 0.25 * atr_val) & (close.shift(1) >= trend_ema.shift(1) - 0.25 * atr_val.shift(1))
        signals = np.where(buy_cond, "BUY", np.where(sell_cond, "SELL", "HOLD"))
        confidences = np.where(signals != "HOLD", 0.71, 0.35)

    elif strategy_type == "combined":
        f_ema = ema(close, int(merged_params["ema_fast"]))
        s_ema = ema(close, int(merged_params["ema_slow"]))
        r = rsi(close, int(merged_params["rsi_period"]))
        m_line, s_line, _ = macd(close, 12, 26, 9)
        up, mid, low = bollinger_bands(close, 20, 2.0)
        out["ema_fast"] = f_ema
        out["ema_slow"] = s_ema
        out["rsi"] = r
        out["macd"] = m_line
        out["macd_signal"] = s_line
        out["bb_upper"] = up
        out["bb_lower"] = low

        score = (
            np.where(f_ema > s_ema, 1, -1)
            + np.where(m_line > s_line, 1, -1)
            + np.where(r < 45, 1, np.where(r > 65, -1, 0))
            + np.where(close < mid, 1, -1)
        )
        out["confluence_score"] = score
        signals = np.where(score >= 3, "BUY", np.where(score <= -3, "SELL", "HOLD"))
        confidences = np.clip(0.45 + np.abs(score) * 0.12, 0.25, 0.90)

    out["signal"] = signals
    out["confidence"] = np.round(confidences, 4)
    return out


def evaluate_strategy(
    df: pd.DataFrame, strategy_type: str, params: dict[str, Any] | None = None
) -> StrategySignal:
    """Evaluate the latest bar for a strategy and return an explainable StrategySignal."""
    enriched = generate_signal_series(df, strategy_type, params=params)
    last = enriched.iloc[-1]
    sig = str(last["signal"])
    conf = float(last["confidence"])
    price = float(last["close"])
    reasons: list[str] = []
    metrics: dict[str, float] = {"close": round(price, 4)}

    if strategy_type == "ema_crossover":
        ef = float(last.get("ema_fast", price))
        es = float(last.get("ema_slow", price))
        metrics.update({"ema_fast": round(ef, 4), "ema_slow": round(es, 4)})
        if sig == "BUY":
            reasons.append(f"Fast EMA ({ef:.2f}) crossed above Slow EMA ({es:.2f}).")
        elif sig == "SELL":
            reasons.append(f"Fast EMA ({ef:.2f}) crossed below Slow EMA ({es:.2f}).")
        else:
            reasons.append(f"No fresh EMA crossover (Fast={ef:.2f}, Slow={es:.2f}).")

    elif strategy_type == "rsi":
        rv = float(last.get("rsi", 50.0))
        metrics["rsi"] = round(rv, 2)
        if sig == "BUY":
            reasons.append(f"RSI ({rv:.2f}) recovered upward out of oversold zone.")
        elif sig == "SELL":
            reasons.append(f"RSI ({rv:.2f}) reversed downward from overbought zone.")
        else:
            reasons.append(f"RSI ({rv:.2f}) is neutral without boundary cross.")

    elif strategy_type == "macd":
        ml = float(last.get("macd", 0.0))
        sl = float(last.get("macd_signal", 0.0))
        metrics.update({"macd": round(ml, 4), "macd_signal": round(sl, 4)})
        if sig == "BUY":
            reasons.append(f"MACD ({ml:.4f}) crossed above signal line ({sl:.4f}).")
        elif sig == "SELL":
            reasons.append(f"MACD ({ml:.4f}) crossed below signal line ({sl:.4f}).")
        else:
            reasons.append(f"MACD ({ml:.4f}) vs Signal ({sl:.4f}) has no fresh crossover.")

    elif strategy_type == "bollinger":
        up = float(last.get("bb_upper", price))
        low = float(last.get("bb_lower", price))
        metrics.update({"bb_upper": round(up, 4), "bb_lower": round(low, 4)})
        if sig == "BUY":
            reasons.append(f"Close ({price:.2f}) touched/crossed lower Bollinger Band ({low:.2f}).")
        elif sig == "SELL":
            reasons.append(f"Close ({price:.2f}) touched/crossed upper Bollinger Band ({up:.2f}).")
        else:
            reasons.append(f"Price ({price:.2f}) remains inside Bollinger Bands ({low:.2f} - {up:.2f}).")

    elif strategy_type == "breakout":
        dh = float(last.get("donchian_high", price))
        dl = float(last.get("donchian_low", price))
        metrics.update({"donchian_high": round(dh, 4), "donchian_low": round(dl, 4)})
        if sig == "BUY":
            reasons.append(f"Close ({price:.2f}) broke above N-bar high ({dh:.2f}).")
        elif sig == "SELL":
            reasons.append(f"Close ({price:.2f}) broke below N-bar low ({dl:.2f}).")
        else:
            reasons.append(f"Price ({price:.2f}) is within channel ({dl:.2f} - {dh:.2f}).")

    elif strategy_type == "trend_following":
        te = float(last.get("trend_ema", price))
        av = float(last.get("atr", 0.0))
        metrics.update({"trend_ema": round(te, 4), "atr": round(av, 4)})
        if sig == "BUY":
            reasons.append(f"Price ({price:.2f}) broke above Trend EMA + 0.25*ATR ({te + 0.25 * av:.2f}).")
        elif sig == "SELL":
            reasons.append(f"Price ({price:.2f}) broke below Trend EMA - 0.25*ATR ({te - 0.25 * av:.2f}).")
        else:
            reasons.append(f"Price ({price:.2f}) is consolidating near Trend EMA ({te:.2f}).")

    elif strategy_type == "combined":
        sc = float(last.get("confluence_score", 0.0))
        rv = float(last.get("rsi", 50.0))
        metrics.update({"confluence_score": sc, "rsi": round(rv, 2)})
        reasons.append(f"Multi-indicator confluence score={sc:+.0f} (RSI={rv:.1f}).")
        if sig == "BUY":
            reasons.append("Bullish alignment across EMA trend, MACD, RSI, and Bollinger mean.")
        elif sig == "SELL":
            reasons.append("Bearish alignment across EMA trend, MACD, RSI, and Bollinger mean.")
        else:
            reasons.append("Mixed indicator readings; waiting for >= +3 or <= -3 confluence.")

    return StrategySignal(
        strategy=strategy_type,
        signal=sig,
        confidence=conf,
        price=price,
        reasons=reasons,
        metrics=metrics,
    )
