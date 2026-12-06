"""SQLite database manager with safe migrations and transactional integrity."""

from __future__ import annotations

import json
import sqlite3
from contextlib import contextmanager
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Iterator

from config.settings import get_settings


def utc_now_iso() -> str:
    """Return current UTC timestamp in ISO-8601 format."""
    return datetime.now(timezone.utc).isoformat()


MIGRATIONS: list[tuple[int, str, str]] = [
    (
        1,
        "initial_schema",
        """
        CREATE TABLE IF NOT EXISTS users (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            email TEXT NOT NULL UNIQUE,
            full_name TEXT NOT NULL,
            password_hash TEXT NOT NULL,
            password_salt TEXT NOT NULL,
            reset_token_hash TEXT,
            reset_token_expires TEXT,
            role TEXT NOT NULL DEFAULT 'trader',
            created_at TEXT NOT NULL
        );

        CREATE TABLE IF NOT EXISTS paper_accounts (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            account_mode TEXT NOT NULL UNIQUE,
            initial_balance REAL NOT NULL,
            cash_balance REAL NOT NULL,
            updated_at TEXT NOT NULL
        );

        CREATE TABLE IF NOT EXISTS orders (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            client_order_id TEXT NOT NULL UNIQUE,
            exchange_order_id TEXT,
            account_mode TEXT NOT NULL,
            market_type TEXT NOT NULL,
            symbol TEXT NOT NULL,
            side TEXT NOT NULL,
            order_type TEXT NOT NULL,
            quantity REAL NOT NULL,
            filled_quantity REAL NOT NULL DEFAULT 0.0,
            price REAL,
            avg_fill_price REAL,
            stop_price REAL,
            status TEXT NOT NULL,
            strategy_name TEXT,
            idempotency_key TEXT UNIQUE,
            error_message TEXT,
            created_at TEXT NOT NULL,
            updated_at TEXT NOT NULL
        );

        CREATE INDEX IF NOT EXISTS idx_orders_mode_symbol ON orders(account_mode, symbol);
        CREATE INDEX IF NOT EXISTS idx_orders_created_at ON orders(created_at DESC);

        CREATE TABLE IF NOT EXISTS trades (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            order_id INTEGER REFERENCES orders(id) ON DELETE SET NULL,
            account_mode TEXT NOT NULL,
            market_type TEXT NOT NULL,
            symbol TEXT NOT NULL,
            side TEXT NOT NULL,
            quantity REAL NOT NULL,
            entry_price REAL NOT NULL,
            exit_price REAL,
            fee REAL NOT NULL DEFAULT 0.0,
            realized_pnl REAL NOT NULL DEFAULT 0.0,
            strategy_name TEXT,
            created_at TEXT NOT NULL
        );

        CREATE INDEX IF NOT EXISTS idx_trades_mode_created ON trades(account_mode, created_at DESC);

        CREATE TABLE IF NOT EXISTS positions (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            account_mode TEXT NOT NULL,
            market_type TEXT NOT NULL,
            symbol TEXT NOT NULL,
            side TEXT NOT NULL,
            quantity REAL NOT NULL,
            entry_price REAL NOT NULL,
            mark_price REAL NOT NULL,
            stop_loss REAL,
            take_profit REAL,
            unrealized_pnl REAL NOT NULL DEFAULT 0.0,
            strategy_name TEXT,
            status TEXT NOT NULL DEFAULT 'OPEN',
            opened_at TEXT NOT NULL,
            closed_at TEXT
        );

        CREATE INDEX IF NOT EXISTS idx_positions_open ON positions(account_mode, status, symbol);

        CREATE TABLE IF NOT EXISTS signals (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            symbol TEXT NOT NULL,
            timeframe TEXT NOT NULL,
            strategy_name TEXT NOT NULL,
            signal TEXT NOT NULL,
            confidence REAL NOT NULL,
            price REAL NOT NULL,
            reasons_json TEXT NOT NULL,
            created_at TEXT NOT NULL
        );

        CREATE TABLE IF NOT EXISTS strategy_configs (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT NOT NULL UNIQUE,
            strategy_type TEXT NOT NULL,
            symbol TEXT NOT NULL,
            timeframe TEXT NOT NULL,
            params_json TEXT NOT NULL,
            enabled INTEGER NOT NULL DEFAULT 1,
            updated_at TEXT NOT NULL
        );

        CREATE TABLE IF NOT EXISTS backtests (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            strategy_name TEXT NOT NULL,
            symbol TEXT NOT NULL,
            timeframe TEXT NOT NULL,
            start_date TEXT NOT NULL,
            end_date TEXT NOT NULL,
            initial_capital REAL NOT NULL,
            final_capital REAL NOT NULL,
            metrics_json TEXT NOT NULL,
            equity_curve_json TEXT NOT NULL,
            trades_json TEXT NOT NULL,
            walk_forward_json TEXT NOT NULL,
            created_at TEXT NOT NULL
        );

        CREATE TABLE IF NOT EXISTS portfolio_snapshots (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            account_mode TEXT NOT NULL,
            total_equity REAL NOT NULL,
            available_balance REAL NOT NULL,
            unrealized_pnl REAL NOT NULL,
            realized_pnl REAL NOT NULL,
            daily_pnl REAL NOT NULL,
            max_drawdown REAL NOT NULL,
            created_at TEXT NOT NULL
        );

        CREATE TABLE IF NOT EXISTS risk_events (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            event_type TEXT NOT NULL,
            severity TEXT NOT NULL,
            symbol TEXT,
            message TEXT NOT NULL,
            details_json TEXT NOT NULL,
            created_at TEXT NOT NULL
        );

        CREATE TABLE IF NOT EXISTS risk_settings (
            id INTEGER PRIMARY KEY CHECK (id = 1),
            max_risk_per_trade_pct REAL NOT NULL DEFAULT 1.5,
            max_daily_loss_pct REAL NOT NULL DEFAULT 5.0,
            max_drawdown_pct REAL NOT NULL DEFAULT 15.0,
            max_exposure_pct REAL NOT NULL DEFAULT 60.0,
            max_open_positions INTEGER NOT NULL DEFAULT 5,
            max_consecutive_losses INTEGER NOT NULL DEFAULT 4,
            kill_switch_active INTEGER NOT NULL DEFAULT 0,
            updated_at TEXT NOT NULL
        );

        CREATE TABLE IF NOT EXISTS trade_journal (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            trade_id INTEGER REFERENCES trades(id) ON DELETE SET NULL,
            symbol TEXT NOT NULL,
            side TEXT NOT NULL,
            strategy_name TEXT NOT NULL,
            entry_price REAL NOT NULL,
            exit_price REAL,
            pnl REAL NOT NULL DEFAULT 0.0,
            entry_reason TEXT NOT NULL,
            exit_reason TEXT NOT NULL DEFAULT '',
            notes TEXT NOT NULL DEFAULT '',
            tags_json TEXT NOT NULL DEFAULT '[]',
            created_at TEXT NOT NULL,
            updated_at TEXT NOT NULL
        );

        CREATE TABLE IF NOT EXISTS ml_models (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            model_name TEXT NOT NULL,
            model_type TEXT NOT NULL,
            version TEXT NOT NULL,
            symbol TEXT NOT NULL,
            timeframe TEXT NOT NULL,
            target_definition TEXT NOT NULL,
            metrics_json TEXT NOT NULL,
            feature_importances_json TEXT NOT NULL,
            artifact_path TEXT NOT NULL,
            created_at TEXT NOT NULL
        );

        CREATE TABLE IF NOT EXISTS notifications (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            level TEXT NOT NULL,
            category TEXT NOT NULL,
            title TEXT NOT NULL,
            message TEXT NOT NULL,
            is_read INTEGER NOT NULL DEFAULT 0,
            created_at TEXT NOT NULL
        );

        CREATE TABLE IF NOT EXISTS exchange_credentials (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            account_mode TEXT NOT NULL UNIQUE,
            api_key_masked TEXT NOT NULL,
            api_key_enc TEXT NOT NULL,
            api_secret_enc TEXT NOT NULL,
            updated_at TEXT NOT NULL
        );
        """,
    ),
]


class Database:
    """Thread-safe SQLite database wrapper with migrations and transactional helpers."""

    def __init__(self, db_path: str | Path | None = None) -> None:
        settings = get_settings()
        self.db_path = Path(db_path) if db_path is not None else settings.db_path
        if str(self.db_path) != ":memory:":
            self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self._init_schema()

    def connect(self) -> sqlite3.Connection:
        conn = sqlite3.connect(str(self.db_path), timeout=30.0, check_same_thread=False)
        conn.row_factory = sqlite3.Row
        conn.execute("PRAGMA foreign_keys = ON;")
        if str(self.db_path) != ":memory:":
            conn.execute("PRAGMA journal_mode = WAL;")
        return conn

    @contextmanager
    def transaction(self) -> Iterator[sqlite3.Connection]:
        conn = self.connect()
        try:
            conn.execute("BEGIN;")
            yield conn
            conn.commit()
        except Exception:
            conn.rollback()
            raise
        finally:
            conn.close()

    def _init_schema(self) -> None:
        with self.transaction() as conn:
            conn.execute(
                """
                CREATE TABLE IF NOT EXISTS schema_migrations (
                    version INTEGER PRIMARY KEY,
                    name TEXT NOT NULL,
                    applied_at TEXT NOT NULL
                );
                """
            )
            applied = {
                row["version"]
                for row in conn.execute("SELECT version FROM schema_migrations").fetchall()
            }
            now = utc_now_iso()
            for version, name, sql in MIGRATIONS:
                if version not in applied:
                    conn.executescript(sql)
                    conn.execute(
                        "INSERT INTO schema_migrations (version, name, applied_at) VALUES (?, ?, ?)",
                        (version, name, now),
                    )
            # Seed default risk settings
            existing_risk = conn.execute("SELECT id FROM risk_settings WHERE id = 1").fetchone()
            if not existing_risk:
                conn.execute(
                    "INSERT INTO risk_settings (id, updated_at) VALUES (1, ?)",
                    (now,),
                )
            # Seed default paper account
            settings = get_settings()
            existing_paper = conn.execute(
                "SELECT id FROM paper_accounts WHERE account_mode = 'paper'"
            ).fetchone()
            if not existing_paper:
                conn.execute(
                    """
                    INSERT INTO paper_accounts (account_mode, initial_balance, cash_balance, updated_at)
                    VALUES ('paper', ?, ?, ?)
                    """,
                    (settings.paper_initial_balance, settings.paper_initial_balance, now),
                )
            # Seed default strategy configs
            existing_strats = conn.execute("SELECT COUNT(*) AS c FROM strategy_configs").fetchone()["c"]
            if existing_strats == 0:
                defaults = [
                    ("EMA Crossover (12/26)", "ema_crossover", "BTCUSDT", "1h", {"fast_period": 12, "slow_period": 26}),
                    ("RSI Mean Reversion", "rsi", "BTCUSDT", "1h", {"period": 14, "oversold": 30, "overbought": 70}),
                    ("MACD Momentum", "macd", "ETHUSDT", "1h", {"fast": 12, "slow": 26, "signal": 9}),
                    ("Bollinger Bands Squeeze", "bollinger", "BTCUSDT", "1h", {"period": 20, "std_dev": 2.0}),
                    ("Donchian Breakout", "breakout", "SOLUSDT", "4h", {"lookback": 20}),
                    ("ADX/EMA Trend Following", "trend_following", "BTCUSDT", "4h", {"ema_period": 50, "atr_period": 14}),
                    ("Multi-Indicator Confluence", "combined", "BTCUSDT", "1h", {"ema_fast": 12, "ema_slow": 26, "rsi_period": 14}),
                ]
                for name, stype, sym, tf, params in defaults:
                    conn.execute(
                        """
                        INSERT INTO strategy_configs (name, strategy_type, symbol, timeframe, params_json, enabled, updated_at)
                        VALUES (?, ?, ?, ?, ?, 1, ?)
                        """,
                        (name, stype, sym, tf, json.dumps(params), now),
                    )

    def fetch_one(self, query: str, params: tuple[Any, ...] = ()) -> dict[str, Any] | None:
        conn = self.connect()
        try:
            row = conn.execute(query, params).fetchone()
            return dict(row) if row is not None else None
        finally:
            conn.close()

    def fetch_all(self, query: str, params: tuple[Any, ...] = ()) -> list[dict[str, Any]]:
        conn = self.connect()
        try:
            rows = conn.execute(query, params).fetchall()
            return [dict(r) for r in rows]
        finally:
            conn.close()

    def execute(self, query: str, params: tuple[Any, ...] = ()) -> int:
        with self.transaction() as conn:
            cur = conn.execute(query, params)
            return int(cur.lastrowid)


_db_instance: Database | None = None


def get_db(db_path: str | Path | None = None) -> Database:
    """Return singleton Database instance (or create new if explicit path passed)."""
    global _db_instance
    if db_path is not None:
        return Database(db_path=db_path)
    if _db_instance is None:
        _db_instance = Database()
    return _db_instance
