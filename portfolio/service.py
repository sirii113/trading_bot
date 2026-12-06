"""Portfolio valuation, open position mark-to-market, and allocation analytics."""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Any, Callable

from database.db import Database, utc_now_iso


class PortfolioService:
    """Computes live portfolio balances, P&L, drawdown, and asset allocation from SQLite."""

    def __init__(
        self,
        db: Database,
        price_resolver: Callable[[str], float] | None = None,
    ) -> None:
        self.db = db
        self.price_resolver = price_resolver

    def get_summary(self, account_mode: str = "paper") -> dict[str, Any]:
        paper = self.db.fetch_one(
            "SELECT initial_balance, cash_balance FROM paper_accounts WHERE account_mode = 'paper'"
        )
        initial_balance = float(paper["initial_balance"]) if paper else 100000.0
        cash_balance = float(paper["cash_balance"]) if paper else initial_balance

        open_positions = self.db.fetch_all(
            "SELECT * FROM positions WHERE account_mode = ? AND status = 'OPEN' ORDER BY opened_at DESC",
            (account_mode,),
        )

        unrealized_total = 0.0
        exposure_total = 0.0
        allocations: list[dict[str, Any]] = []

        for pos in open_positions:
            qty = float(pos["quantity"])
            entry = float(pos["entry_price"])
            mark = float(pos["mark_price"] or entry)
            if self.price_resolver is not None:
                try:
                    mark = float(self.price_resolver(pos["symbol"]))
                except Exception:
                    pass
            pnl = (mark - entry) * qty if pos["side"] == "LONG" else (entry - mark) * qty
            pos["mark_price"] = round(mark, 4)
            pos["unrealized_pnl"] = round(pnl, 4)
            notional = qty * mark
            pos["notional_value"] = round(notional, 2)
            unrealized_total += pnl
            exposure_total += notional
            allocations.append({"asset": pos["symbol"], "value": round(notional, 2)})

            with self.db.transaction() as conn:
                conn.execute(
                    "UPDATE positions SET mark_price = ?, unrealized_pnl = ? WHERE id = ?",
                    (pos["mark_price"], pos["unrealized_pnl"], pos["id"]),
                )

        trades = self.db.fetch_all(
            "SELECT realized_pnl, created_at FROM trades WHERE account_mode = ? ORDER BY created_at ASC",
            (account_mode,),
        )
        realized_total = sum(float(t["realized_pnl"]) for t in trades)
        today_prefix = datetime.now(timezone.utc).strftime("%Y-%m-%d")
        daily_realized = sum(
            float(t["realized_pnl"]) for t in trades if str(t["created_at"]).startswith(today_prefix)
        )
        closed_trades = [t for t in trades if float(t["realized_pnl"]) != 0.0]
        wins = [t for t in closed_trades if float(t["realized_pnl"]) > 0]
        win_rate = (len(wins) / len(closed_trades) * 100.0) if closed_trades else 0.0

        total_equity = cash_balance + unrealized_total
        available_balance = max(0.0, cash_balance - exposure_total * 0.1)
        daily_pnl = daily_realized + unrealized_total
        total_pnl = realized_total + unrealized_total

        snapshots = self.db.fetch_all(
            "SELECT * FROM portfolio_snapshots WHERE account_mode = ? ORDER BY created_at ASC",
            (account_mode,),
        )
        peak = max([initial_balance] + [float(s["total_equity"]) for s in snapshots] + [total_equity])
        current_dd = ((peak - total_equity) / peak * 100.0) if peak > 0 else 0.0
        max_dd = max([current_dd] + [float(s["max_drawdown"]) for s in snapshots])

        allocations.append({"asset": "USDT (Cash)", "value": round(max(0.0, cash_balance), 2)})
        total_alloc = sum(a["value"] for a in allocations) or 1.0
        for a in allocations:
            a["pct"] = round(a["value"] / total_alloc * 100.0, 2)

        return {
            "account_mode": account_mode,
            "initial_balance": round(initial_balance, 2),
            "account_balance": round(total_equity, 2),
            "available_balance": round(available_balance, 2),
            "cash_balance": round(cash_balance, 2),
            "daily_pnl": round(daily_pnl, 2),
            "total_pnl": round(total_pnl, 2),
            "realized_pnl": round(realized_total, 2),
            "unrealized_pnl": round(unrealized_total, 2),
            "open_positions_count": len(open_positions),
            "open_positions": open_positions,
            "total_trades": len(trades),
            "closed_trades": len(closed_trades),
            "win_rate_pct": round(win_rate, 2),
            "max_drawdown_pct": round(max_dd, 3),
            "exposure_value": round(exposure_total, 2),
            "exposure_pct": round((exposure_total / total_equity * 100.0) if total_equity > 0 else 0.0, 2),
            "allocations": allocations,
        }

    def record_snapshot(self, account_mode: str = "paper") -> dict[str, Any]:
        summary = self.get_summary(account_mode)
        now = utc_now_iso()
        self.db.execute(
            """
            INSERT INTO portfolio_snapshots (
                account_mode, total_equity, available_balance, unrealized_pnl,
                realized_pnl, daily_pnl, max_drawdown, created_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                account_mode,
                summary["account_balance"],
                summary["available_balance"],
                summary["unrealized_pnl"],
                summary["realized_pnl"],
                summary["daily_pnl"],
                summary["max_drawdown_pct"],
                now,
            ),
        )
        return summary
