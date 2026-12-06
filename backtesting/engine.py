"""Causal historical simulation engine with fees, slippage, SL/TP, and walk-forward validation."""

from __future__ import annotations

import json
import math
from dataclasses import dataclass
from typing import Any

import numpy as np
import pandas as pd

from database.db import Database, utc_now_iso
from strategies.engine import generate_signal_series


@dataclass
class BacktestConfig:
    strategy_type: str = "ema_crossover"
    symbol: str = "BTCUSDT"
    timeframe: str = "1h"
    initial_capital: float = 10000.0
    fee_bps: float = 4.0  # 0.04% per side
    slippage_bps: float = 2.0  # 0.02% adverse fill slippage
    position_size_pct: float = 25.0  # % of current equity allocated per trade
    stop_loss_pct: float = 2.0
    take_profit_pct: float = 4.0
    params: dict[str, Any] | None = None


BACKTEST_ASSUMPTIONS = [
    "Signals generated at bar[t] close execute at bar[t+1] open to prevent look-ahead bias.",
    "Both entry and exit incur configurable taker fee (fee_bps) and adverse slippage (slippage_bps).",
    "Intra-bar stop-loss is evaluated conservatively before take-profit when both levels are touched in the same bar.",
    "Long-only spot/unleveraged position sizing unless otherwise specified; no partial fills assumed.",
]


class BacktestEngine:
    """Runs causal historical backtests and walk-forward out-of-sample evaluations."""

    def __init__(self, db: Database | None = None) -> None:
        self.db = db

    def run_slice(self, df: pd.DataFrame, cfg: BacktestConfig) -> dict[str, Any]:
        """Simulate strategy over a single OHLCV slice."""
        if len(df) < 30:
            raise ValueError("Backtest requires at least 30 OHLCV bars.")

        enriched = generate_signal_series(df, cfg.strategy_type, params=cfg.params)
        fee_rate = cfg.fee_bps / 10000.0
        slip_rate = cfg.slippage_bps / 10000.0
        alloc_frac = max(0.01, min(cfg.position_size_pct / 100.0, 1.0))

        cash = float(cfg.initial_capital)
        pos_qty = 0.0
        entry_price = 0.0
        entry_ts = 0
        entry_fee = 0.0
        sl_price = 0.0
        tp_price = 0.0

        trades: list[dict[str, Any]] = []
        equity_curve: list[dict[str, Any]] = []
        bars_in_market = 0

        for i in range(len(enriched)):
            row = enriched.iloc[i]
            ts = int(row["timestamp"])
            open_p = float(row["open"])
            high_p = float(row["high"])
            low_p = float(row["low"])
            close_p = float(row["close"])

            # 1. Execute signal from previous bar's close at current bar's open (zero look-ahead)
            prev_signal = str(enriched.iloc[i - 1]["signal"]) if i > 0 else "HOLD"
            if pos_qty == 0.0 and prev_signal == "BUY":
                exec_price = open_p * (1.0 + slip_rate)
                target_notional = cash * alloc_frac
                if target_notional > 10.0 and exec_price > 0:
                    qty = target_notional / (exec_price * (1.0 + fee_rate))
                    fee = qty * exec_price * fee_rate
                    cash -= qty * exec_price + fee
                    pos_qty = qty
                    entry_price = exec_price
                    entry_ts = ts
                    entry_fee = fee
                    sl_price = entry_price * (1.0 - cfg.stop_loss_pct / 100.0) if cfg.stop_loss_pct > 0 else 0.0
                    tp_price = entry_price * (1.0 + cfg.take_profit_pct / 100.0) if cfg.take_profit_pct > 0 else 0.0

            elif pos_qty > 0.0 and prev_signal == "SELL":
                exec_price = open_p * (1.0 - slip_rate)
                gross = pos_qty * exec_price
                exit_fee = gross * fee_rate
                cash += gross - exit_fee
                pnl = (exec_price - entry_price) * pos_qty - entry_fee - exit_fee
                trades.append(
                    {
                        "entry_timestamp": entry_ts,
                        "exit_timestamp": ts,
                        "side": "BUY",
                        "quantity": round(pos_qty, 6),
                        "entry_price": round(entry_price, 4),
                        "exit_price": round(exec_price, 4),
                        "fee": round(entry_fee + exit_fee, 4),
                        "pnl": round(pnl, 4),
                        "return_pct": round(((exec_price / entry_price) - 1.0) * 100.0, 3),
                        "exit_reason": "signal",
                    }
                )
                pos_qty = 0.0

            # 2. Check intra-bar Stop-Loss / Take-Profit if still in position
            if pos_qty > 0.0:
                bars_in_market += 1
                exit_reason = None
                raw_exit = 0.0
                if sl_price > 0.0 and low_p <= sl_price:
                    exit_reason = "stop_loss"
                    raw_exit = min(open_p, sl_price)
                elif tp_price > 0.0 and high_p >= tp_price:
                    exit_reason = "take_profit"
                    raw_exit = max(open_p, tp_price)

                if exit_reason is not None:
                    exec_price = raw_exit * (1.0 - slip_rate)
                    gross = pos_qty * exec_price
                    exit_fee = gross * fee_rate
                    cash += gross - exit_fee
                    pnl = (exec_price - entry_price) * pos_qty - entry_fee - exit_fee
                    trades.append(
                        {
                            "entry_timestamp": entry_ts,
                            "exit_timestamp": ts,
                            "side": "BUY",
                            "quantity": round(pos_qty, 6),
                            "entry_price": round(entry_price, 4),
                            "exit_price": round(exec_price, 4),
                            "fee": round(entry_fee + exit_fee, 4),
                            "pnl": round(pnl, 4),
                            "return_pct": round(((exec_price / entry_price) - 1.0) * 100.0, 3),
                            "exit_reason": exit_reason,
                        }
                    )
                    pos_qty = 0.0

            equity = cash + pos_qty * close_p
            equity_curve.append({"timestamp": ts, "equity": round(equity, 2)})

        # Close any open position at final close
        if pos_qty > 0.0:
            last_row = enriched.iloc[-1]
            exec_price = float(last_row["close"]) * (1.0 - slip_rate)
            gross = pos_qty * exec_price
            exit_fee = gross * fee_rate
            cash += gross - exit_fee
            pnl = (exec_price - entry_price) * pos_qty - entry_fee - exit_fee
            trades.append(
                {
                    "entry_timestamp": entry_ts,
                    "exit_timestamp": int(last_row["timestamp"]),
                    "side": "BUY",
                    "quantity": round(pos_qty, 6),
                    "entry_price": round(entry_price, 4),
                    "exit_price": round(exec_price, 4),
                    "fee": round(entry_fee + exit_fee, 4),
                    "pnl": round(pnl, 4),
                    "return_pct": round(((exec_price / entry_price) - 1.0) * 100.0, 3),
                    "exit_reason": "end_of_test",
                }
            )
            equity_curve[-1]["equity"] = round(cash, 2)

        # Compute drawdown & summary metrics
        eq_series = pd.Series([pt["equity"] for pt in equity_curve], dtype=float)
        running_peak = eq_series.cummax()
        dd_series = ((eq_series - running_peak) / running_peak.replace(0.0, np.nan)).fillna(0.0) * 100.0
        for idx, pt in enumerate(equity_curve):
            pt["drawdown_pct"] = round(float(dd_series.iloc[idx]), 3)

        final_capital = float(eq_series.iloc[-1])
        total_return_pct = ((final_capital / cfg.initial_capital) - 1.0) * 100.0
        max_drawdown_pct = abs(float(dd_series.min()))

        bar_rets = eq_series.pct_change().dropna()
        std_ret = float(bar_rets.std(ddof=0)) if len(bar_rets) > 1 else 0.0
        sharpe = float((bar_rets.mean() / std_ret) * math.sqrt(252)) if std_ret > 1e-12 else 0.0

        wins = [t["pnl"] for t in trades if t["pnl"] > 0]
        losses = [t["pnl"] for t in trades if t["pnl"] <= 0]
        win_rate_pct = (len(wins) / len(trades) * 100.0) if trades else 0.0
        gross_win = sum(wins)
        gross_loss = abs(sum(losses))
        profit_factor = (gross_win / gross_loss) if gross_loss > 1e-9 else (gross_win if gross_win > 0 else 0.0)
        avg_win = (gross_win / len(wins)) if wins else 0.0
        avg_loss = (sum(losses) / len(losses)) if losses else 0.0
        exposure_pct = (bars_in_market / len(enriched)) * 100.0

        metrics = {
            "total_return_pct": round(total_return_pct, 3),
            "win_rate_pct": round(win_rate_pct, 2),
            "profit_factor": round(profit_factor, 3),
            "sharpe_ratio": round(sharpe, 3),
            "max_drawdown_pct": round(max_drawdown_pct, 3),
            "avg_win": round(avg_win, 2),
            "avg_loss": round(avg_loss, 2),
            "total_trades": len(trades),
            "exposure_pct": round(exposure_pct, 2),
            "final_capital": round(final_capital, 2),
        }

        return {
            "metrics": metrics,
            "equity_curve": equity_curve,
            "trades": trades,
            "assumptions": BACKTEST_ASSUMPTIONS,
        }

    def walk_forward(
        self, df: pd.DataFrame, cfg: BacktestConfig, n_folds: int = 3
    ) -> list[dict[str, Any]]:
        """Evaluate strategy across chronological out-of-sample folds."""
        if len(df) < n_folds * 35:
            n_folds = max(2, len(df) // 35)
        if len(df) < 60:
            return []

        fold_size = len(df) // n_folds
        folds: list[dict[str, Any]] = []
        for f in range(n_folds):
            start = f * fold_size
            end = len(df) if f == n_folds - 1 else (f + 1) * fold_size
            slice_df = df.iloc[start:end].reset_index(drop=True)
            if len(slice_df) < 30:
                continue
            res = self.run_slice(slice_df, cfg)
            folds.append(
                {
                    "fold": f + 1,
                    "bars": len(slice_df),
                    "start_timestamp": int(slice_df.iloc[0]["timestamp"]),
                    "end_timestamp": int(slice_df.iloc[-1]["timestamp"]),
                    **res["metrics"],
                }
            )
        return folds

    def run_and_persist(self, df: pd.DataFrame, cfg: BacktestConfig) -> dict[str, Any]:
        """Run full backtest + walk-forward validation and save to SQLite if configured."""
        result = self.run_slice(df, cfg)
        wf = self.walk_forward(df, cfg)
        start_ts = str(int(df.iloc[0]["timestamp"]))
        end_ts = str(int(df.iloc[-1]["timestamp"]))
        final_cap = result["metrics"]["final_capital"]

        backtest_id = None
        if self.db is not None:
            backtest_id = self.db.execute(
                """
                INSERT INTO backtests (
                    strategy_name, symbol, timeframe, start_date, end_date,
                    initial_capital, final_capital, metrics_json, equity_curve_json,
                    trades_json, walk_forward_json, created_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    cfg.strategy_type,
                    cfg.symbol.upper(),
                    cfg.timeframe,
                    start_ts,
                    end_ts,
                    cfg.initial_capital,
                    final_cap,
                    json.dumps(result["metrics"]),
                    json.dumps(result["equity_curve"]),
                    json.dumps(result["trades"]),
                    json.dumps(wf),
                    utc_now_iso(),
                ),
            )

        return {
            "id": backtest_id,
            "strategy_name": cfg.strategy_type,
            "symbol": cfg.symbol.upper(),
            "timeframe": cfg.timeframe,
            "initial_capital": cfg.initial_capital,
            "final_capital": final_cap,
            "walk_forward": wf,
            **result,
        }
