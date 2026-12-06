"""Portfolio analytics, strategy comparison, return distributions, and CSV exports."""

from __future__ import annotations

import csv
import io
from collections import defaultdict
from typing import Any

from database.db import Database


class AnalyticsService:
    """Computes equity history, daily/monthly returns, strategy breakdown, and CSV reports."""

    def __init__(self, db: Database) -> None:
        self.db = db

    def get_analytics(self, account_mode: str = "paper") -> dict[str, Any]:
        trades = self.db.fetch_all(
            "SELECT * FROM trades WHERE account_mode = ? ORDER BY created_at ASC",
            (account_mode,),
        )
        snapshots = self.db.fetch_all(
            "SELECT * FROM portfolio_snapshots WHERE account_mode = ? ORDER BY created_at ASC",
            (account_mode,),
        )

        # Daily & monthly realized returns
        daily_map: dict[str, float] = defaultdict(float)
        monthly_map: dict[str, float] = defaultdict(float)
        strat_map: dict[str, dict[str, Any]] = defaultdict(
            lambda: {"strategy": "", "trades": 0, "wins": 0, "losses": 0, "pnl": 0.0}
        )

        win_pnls: list[float] = []
        loss_pnls: list[float] = []

        for t in trades:
            pnl = float(t["realized_pnl"])
            day = str(t["created_at"])[:10]
            month = str(t["created_at"])[:7]
            daily_map[day] += pnl
            monthly_map[month] += pnl

            sname = t["strategy_name"] or "manual"
            s = strat_map[sname]
            s["strategy"] = sname
            s["trades"] += 1
            s["pnl"] = round(s["pnl"] + pnl, 4)
            if pnl > 0:
                s["wins"] += 1
                win_pnls.append(pnl)
            elif pnl < 0:
                s["losses"] += 1
                loss_pnls.append(pnl)

        strategy_comparison = []
        for s in strat_map.values():
            closed = s["wins"] + s["losses"]
            s["win_rate_pct"] = round((s["wins"] / closed * 100.0) if closed > 0 else 0.0, 2)
            strategy_comparison.append(s)

        equity_history = [
            {
                "timestamp": s["created_at"],
                "total_equity": float(s["total_equity"]),
                "drawdown_pct": float(s["max_drawdown"]),
            }
            for s in snapshots
        ]

        return {
            "equity_history": equity_history,
            "daily_returns": [{"date": k, "pnl": round(v, 2)} for k, v in sorted(daily_map.items())],
            "monthly_returns": [{"month": k, "pnl": round(v, 2)} for k, v in sorted(monthly_map.items())],
            "strategy_comparison": strategy_comparison,
            "win_loss_distribution": {
                "wins_count": len(win_pnls),
                "losses_count": len(loss_pnls),
                "avg_win": round(sum(win_pnls) / len(win_pnls), 2) if win_pnls else 0.0,
                "avg_loss": round(sum(loss_pnls) / len(loss_pnls), 2) if loss_pnls else 0.0,
                "best_trade": round(max(win_pnls), 2) if win_pnls else 0.0,
                "worst_trade": round(min(loss_pnls), 2) if loss_pnls else 0.0,
            },
        }

    def export_trades_csv(self, account_mode: str = "paper") -> str:
        trades = self.db.fetch_all(
            "SELECT id, account_mode, market_type, symbol, side, quantity, entry_price, exit_price, fee, realized_pnl, strategy_name, created_at FROM trades WHERE account_mode = ? ORDER BY created_at DESC",
            (account_mode,),
        )
        buf = io.StringIO()
        writer = csv.writer(buf)
        writer.writerow(
            [
                "id",
                "account_mode",
                "market_type",
                "symbol",
                "side",
                "quantity",
                "entry_price",
                "exit_price",
                "fee",
                "realized_pnl",
                "strategy_name",
                "created_at",
            ]
        )
        for t in trades:
            writer.writerow([t.get(col) for col in [
                "id", "account_mode", "market_type", "symbol", "side", "quantity",
                "entry_price", "exit_price", "fee", "realized_pnl", "strategy_name", "created_at"
            ]])
        return buf.getvalue()

    def export_orders_csv(self, account_mode: str = "paper") -> str:
        orders = self.db.fetch_all(
            "SELECT id, client_order_id, exchange_order_id, account_mode, market_type, symbol, side, order_type, quantity, filled_quantity, price, avg_fill_price, status, strategy_name, created_at FROM orders WHERE account_mode = ? ORDER BY created_at DESC",
            (account_mode,),
        )
        buf = io.StringIO()
        writer = csv.writer(buf)
        cols = [
            "id", "client_order_id", "exchange_order_id", "account_mode", "market_type",
            "symbol", "side", "order_type", "quantity", "filled_quantity", "price",
            "avg_fill_price", "status", "strategy_name", "created_at",
        ]
        writer.writerow(cols)
        for o in orders:
            writer.writerow([o.get(c) for c in cols])
        return buf.getvalue()
