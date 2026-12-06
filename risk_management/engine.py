"""Pre-trade risk validation, position sizing, drawdown guards, and kill switch."""

from __future__ import annotations

import json
from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Any

from database.db import Database, utc_now_iso


@dataclass
class RiskCheckResult:
    approved: bool
    reasons: list[str] = field(default_factory=list)
    risk_reward_ratio: float | None = None
    recommended_quantity: float | None = None
    order_risk_pct: float = 0.0


def calculate_risk_reward(
    entry_price: float,
    stop_loss: float | None,
    take_profit: float | None,
    side: str = "BUY",
) -> float | None:
    """Calculate reward-to-risk ratio for a trade setup."""
    if not stop_loss or not take_profit or entry_price <= 0:
        return None
    if side.upper() == "BUY":
        risk = entry_price - stop_loss
        reward = take_profit - entry_price
    else:
        risk = stop_loss - entry_price
        reward = entry_price - take_profit
    if risk <= 0 or reward <= 0:
        return None
    return round(reward / risk, 3)


def calculate_position_size(
    account_equity: float,
    entry_price: float,
    stop_loss: float,
    risk_per_trade_pct: float = 1.5,
) -> float:
    """Compute risk-based position quantity: (equity * risk%) / |entry - stop_loss|."""
    if account_equity <= 0 or entry_price <= 0 or stop_loss <= 0:
        return 0.0
    stop_distance = abs(entry_price - stop_loss)
    if stop_distance <= 1e-9:
        return 0.0
    risk_dollars = account_equity * (risk_per_trade_pct / 100.0)
    return round(risk_dollars / stop_distance, 6)


class RiskEngine:
    """Enforces portfolio-level and trade-level risk limits before any order executes."""

    def __init__(self, db: Database) -> None:
        self.db = db

    def get_settings(self) -> dict[str, Any]:
        row = self.db.fetch_one("SELECT * FROM risk_settings WHERE id = 1")
        assert row is not None
        row["kill_switch_active"] = bool(row["kill_switch_active"])
        return row

    def update_settings(self, updates: dict[str, Any]) -> dict[str, Any]:
        current = self.get_settings()
        fields = [
            "max_risk_per_trade_pct",
            "max_daily_loss_pct",
            "max_drawdown_pct",
            "max_exposure_pct",
            "max_open_positions",
            "max_consecutive_losses",
            "kill_switch_active",
        ]
        merged = {k: updates.get(k, current[k]) for k in fields}
        with self.db.transaction() as conn:
            conn.execute(
                """
                UPDATE risk_settings SET
                    max_risk_per_trade_pct = ?,
                    max_daily_loss_pct = ?,
                    max_drawdown_pct = ?,
                    max_exposure_pct = ?,
                    max_open_positions = ?,
                    max_consecutive_losses = ?,
                    kill_switch_active = ?,
                    updated_at = ?
                WHERE id = 1
                """,
                (
                    float(merged["max_risk_per_trade_pct"]),
                    float(merged["max_daily_loss_pct"]),
                    float(merged["max_drawdown_pct"]),
                    float(merged["max_exposure_pct"]),
                    int(merged["max_open_positions"]),
                    int(merged["max_consecutive_losses"]),
                    1 if merged["kill_switch_active"] else 0,
                    utc_now_iso(),
                ),
            )
        return self.get_settings()

    def set_kill_switch(self, active: bool, reason: str = "") -> dict[str, Any]:
        updated = self.update_settings({"kill_switch_active": active})
        self.log_risk_event(
            event_type="KILL_SWITCH",
            severity="CRITICAL" if active else "INFO",
            symbol=None,
            message=f"Emergency kill switch {'ACTIVATED' if active else 'DEACTIVATED'}. {reason}".strip(),
            details={"active": active, "reason": reason},
        )
        return updated

    def log_risk_event(
        self,
        event_type: str,
        severity: str,
        symbol: str | None,
        message: str,
        details: dict[str, Any] | None = None,
    ) -> None:
        with self.db.transaction() as conn:
            conn.execute(
                """
                INSERT INTO risk_events (event_type, severity, symbol, message, details_json, created_at)
                VALUES (?, ?, ?, ?, ?, ?)
                """,
                (event_type, severity, symbol, message, json.dumps(details or {}), utc_now_iso()),
            )
            conn.execute(
                """
                INSERT INTO notifications (level, category, title, message, is_read, created_at)
                VALUES (?, 'risk', ?, ?, 0, ?)
                """,
                (severity, f"Risk: {event_type}", message, utc_now_iso()),
            )

    def _get_daily_realized_pnl(self, account_mode: str) -> float:
        today_prefix = datetime.now(timezone.utc).strftime("%Y-%m-%d")
        row = self.db.fetch_one(
            """
            SELECT COALESCE(SUM(realized_pnl), 0.0) AS pnl
            FROM trades
            WHERE account_mode = ? AND created_at LIKE ?
            """,
            (account_mode, f"{today_prefix}%"),
        )
        return float(row["pnl"]) if row else 0.0

    def _get_consecutive_losses(self, account_mode: str) -> int:
        rows = self.db.fetch_all(
            """
            SELECT realized_pnl FROM trades
            WHERE account_mode = ? AND realized_pnl != 0
            ORDER BY created_at DESC LIMIT 20
            """,
            (account_mode,),
        )
        streak = 0
        for r in rows:
            if float(r["realized_pnl"]) < 0:
                streak += 1
            else:
                break
        return streak

    def _get_current_drawdown_pct(self, account_mode: str, current_equity: float) -> float:
        row = self.db.fetch_one(
            "SELECT MAX(total_equity) AS peak FROM portfolio_snapshots WHERE account_mode = ?",
            (account_mode,),
        )
        peak = float(row["peak"]) if row and row["peak"] is not None else current_equity
        peak = max(peak, current_equity)
        if peak <= 0:
            return 0.0
        return round(max(0.0, (peak - current_equity) / peak * 100.0), 3)

    def validate_order(
        self,
        account_mode: str,
        symbol: str,
        side: str,
        quantity: float,
        price: float,
        account_equity: float,
        stop_loss: float | None = None,
        take_profit: float | None = None,
        reduce_only: bool = False,
    ) -> RiskCheckResult:
        """Validate order against all risk controls. Rejects if any limit is breached."""
        cfg = self.get_settings()
        reasons: list[str] = []

        if quantity <= 0 or price <= 0:
            reasons.append("Quantity and price must be strictly positive.")
            return RiskCheckResult(approved=False, reasons=reasons)

        if cfg["kill_switch_active"] and not reduce_only:
            reasons.append("Emergency kill switch is ACTIVE. All new opening orders are blocked.")

        if reduce_only:
            return RiskCheckResult(
                approved=len(reasons) == 0,
                reasons=reasons,
                risk_reward_ratio=calculate_risk_reward(price, stop_loss, take_profit, side),
            )

        # Open positions & exposure checks
        open_positions = self.db.fetch_all(
            "SELECT symbol, quantity, entry_price, mark_price FROM positions WHERE account_mode = ? AND status = 'OPEN'",
            (account_mode,),
        )
        same_symbol_open = any(p["symbol"] == symbol.upper() for p in open_positions)
        if not same_symbol_open and len(open_positions) >= int(cfg["max_open_positions"]):
            reasons.append(
                f"Max open positions limit reached ({len(open_positions)}/{cfg['max_open_positions']})."
            )

        existing_exposure = sum(
            float(p["quantity"]) * float(p.get("mark_price") or p["entry_price"])
            for p in open_positions
        )
        order_notional = quantity * price
        new_exposure_pct = (
            ((existing_exposure + order_notional) / account_equity) * 100.0
            if account_equity > 0
            else 100.0
        )
        if new_exposure_pct > float(cfg["max_exposure_pct"]):
            reasons.append(
                f"Projected exposure {new_exposure_pct:.1f}% exceeds max_exposure_pct ({cfg['max_exposure_pct']}%)."
            )

        # Risk per trade
        if stop_loss and stop_loss > 0:
            risk_dollars = abs(price - stop_loss) * quantity
            risk_pct = (risk_dollars / account_equity) * 100.0 if account_equity > 0 else 100.0
        else:
            # Without explicit SL, assume 2% adverse move as risk estimate
            risk_pct = ((order_notional * 0.02) / account_equity) * 100.0 if account_equity > 0 else 100.0

        if risk_pct > float(cfg["max_risk_per_trade_pct"]):
            reasons.append(
                f"Estimated trade risk {risk_pct:.2f}% exceeds max_risk_per_trade_pct ({cfg['max_risk_per_trade_pct']}%)."
            )

        # Daily loss limit
        daily_pnl = self._get_daily_realized_pnl(account_mode)
        if account_equity > 0 and daily_pnl < 0:
            daily_loss_pct = abs(daily_pnl) / account_equity * 100.0
            if daily_loss_pct >= float(cfg["max_daily_loss_pct"]):
                reasons.append(
                    f"Daily loss {daily_loss_pct:.2f}% breached max_daily_loss_pct ({cfg['max_daily_loss_pct']}%)."
                )

        # Max drawdown check
        dd_pct = self._get_current_drawdown_pct(account_mode, account_equity)
        if dd_pct >= float(cfg["max_drawdown_pct"]):
            reasons.append(
                f"Account drawdown {dd_pct:.2f}% reached max_drawdown_pct ({cfg['max_drawdown_pct']}%)."
            )

        # Consecutive loss protection
        consec = self._get_consecutive_losses(account_mode)
        if consec >= int(cfg["max_consecutive_losses"]):
            reasons.append(
                f"Consecutive loss streak ({consec}) reached max_consecutive_losses ({cfg['max_consecutive_losses']})."
            )

        rr = calculate_risk_reward(price, stop_loss, take_profit, side)
        rec_qty = (
            calculate_position_size(account_equity, price, stop_loss, float(cfg["max_risk_per_trade_pct"]))
            if stop_loss
            else round((account_equity * (float(cfg["max_risk_per_trade_pct"]) / 100.0)) / (price * 0.02), 6)
        )

        approved = len(reasons) == 0
        if not approved:
            self.log_risk_event(
                event_type="ORDER_REJECTED",
                severity="WARNING",
                symbol=symbol.upper(),
                message="; ".join(reasons),
                details={"side": side, "quantity": quantity, "price": price, "risk_pct": round(risk_pct, 3)},
            )

        return RiskCheckResult(
            approved=approved,
            reasons=reasons,
            risk_reward_ratio=rr,
            recommended_quantity=rec_qty,
            order_risk_pct=round(risk_pct, 3),
        )
