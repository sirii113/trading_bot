"""Main FastAPI application for TradePilot AI."""

from __future__ import annotations

import base64
import hashlib
import json
import time
from collections import defaultdict, deque
from typing import Any

from fastapi import Depends, FastAPI, HTTPException, Query, Request, Response
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from ai_models.pipeline import MLService
from analytics.service import AnalyticsService
from api.auth import AuthService, get_current_user
from api.schemas import (
    BacktestRunRequest,
    ExchangeCredentialsRequest,
    ForgotPasswordRequest,
    JournalEntryRequest,
    KillSwitchRequest,
    LoginRequest,
    MLTrainRequest,
    OrderSubmitRequest,
    PositionSizeRequest,
    RegisterRequest,
    ResetPasswordRequest,
    RiskSettingsUpdate,
    StrategyConfigUpdate,
    StrategyEvalRequest,
)
from backtesting.engine import BacktestConfig, BacktestEngine
from config.logging_config import configure_logging, redact_secret
from config.settings import AccountMode, MarketType, get_settings
from database.db import Database, get_db, utc_now_iso
from execution.service import ExecutionError, ExecutionService, OrderIntent
from indicators.technical import compute_all_indicators
from market_data.service import (
    SUPPORTED_SYMBOLS,
    SUPPORTED_TIMEFRAMES,
    MarketDataError,
    MarketDataService,
    get_market_data_service,
)
from portfolio.service import PortfolioService
from risk_management.engine import RiskEngine, calculate_position_size
from strategies.engine import evaluate_strategy, list_strategies


def _obfuscate(secret_value: str, key_material: str) -> str:
    digest = hashlib.sha256(key_material.encode("utf-8")).digest()
    raw = secret_value.encode("utf-8")
    xored = bytes(b ^ digest[i % len(digest)] for i, b in enumerate(raw))
    return base64.urlsafe_b64encode(xored).decode("ascii")


def create_app(
    db: Database | None = None,
    market_service: MarketDataService | None = None,
) -> FastAPI:
    """Create and configure the TradePilot AI FastAPI application."""
    settings = get_settings()
    configure_logging(settings.log_level)

    app = FastAPI(
        title="TradePilot AI API",
        version=settings.app_version,
        description="Algorithmic Trading, Backtesting, AI Signal & Risk Analytics Platform",
    )

    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origins,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    # Simple per-IP sliding window rate limiter
    rate_buckets: dict[str, deque[float]] = defaultdict(deque)

    @app.middleware("http")
    async def rate_limit_middleware(request: Request, call_next: Any) -> Response:
        client_ip = request.client.host if request.client else "local"
        now = time.monotonic()
        bucket = rate_buckets[client_ip]
        while bucket and bucket[0] < now - 60.0:
            bucket.popleft()
        if len(bucket) >= settings.rate_limit_per_minute:
            return JSONResponse(status_code=429, content={"detail": "Rate limit exceeded."})
        bucket.append(now)
        return await call_next(request)

    def _db() -> Database:
        return db or get_db()

    def _market() -> MarketDataService:
        return market_service or get_market_data_service()

    def _price_resolver(symbol: str) -> float:
        return _market().get_ticker_price(symbol)

    # Override dependency when custom db injected (e.g. in pytest)
    if db is not None:
        app.dependency_overrides[get_db] = lambda: db

    # ── Health ────────────────────────────────────────────────────────────────
    @app.get("/api/health")
    def health() -> dict[str, Any]:
        return {
            "status": "ok",
            "app": settings.app_name,
            "version": settings.app_version,
            "default_mode": settings.default_account_mode.value,
            "live_trading_enabled": settings.live_trading_enabled,
        }

    # ── Authentication ────────────────────────────────────────────────────────
    @app.post("/api/auth/register")
    def register(req: RegisterRequest, database: Database = Depends(get_db)) -> dict[str, Any]:
        return AuthService(database).register(req.email, req.full_name, req.password)

    @app.post("/api/auth/login")
    def login(req: LoginRequest, database: Database = Depends(get_db)) -> dict[str, Any]:
        return AuthService(database).login(req.email, req.password)

    @app.post("/api/auth/forgot-password")
    def forgot_password(
        req: ForgotPasswordRequest, database: Database = Depends(get_db)
    ) -> dict[str, Any]:
        return AuthService(database).request_password_reset(req.email)

    @app.post("/api/auth/reset-password")
    def reset_password(
        req: ResetPasswordRequest, database: Database = Depends(get_db)
    ) -> dict[str, str]:
        return AuthService(database).reset_password(req.email, req.reset_token, req.new_password)

    @app.get("/api/auth/me")
    def me(current_user: dict[str, Any] = Depends(get_current_user)) -> dict[str, Any]:
        return {"user": current_user}

    # ── Dashboard Overview ────────────────────────────────────────────────────
    @app.get("/api/dashboard/overview")
    def dashboard_overview(
        account_mode: str = Query(default="paper"),
        current_user: dict[str, Any] = Depends(get_current_user),
        database: Database = Depends(get_db),
    ) -> dict[str, Any]:
        portfolio = PortfolioService(database, price_resolver=_price_resolver).get_summary(account_mode)
        recent_orders = database.fetch_all(
            "SELECT * FROM orders WHERE account_mode = ? ORDER BY created_at DESC LIMIT 8",
            (account_mode,),
        )
        snapshots = database.fetch_all(
            "SELECT total_equity, max_drawdown, created_at FROM portfolio_snapshots WHERE account_mode = ? ORDER BY created_at ASC LIMIT 100",
            (account_mode,),
        )
        risk_cfg = RiskEngine(database).get_settings()

        try:
            tickers = _market().get_24h_tickers(SUPPORTED_SYMBOLS[:6])
            market_error = None
        except MarketDataError as exc:
            tickers = []
            market_error = str(exc)

        return {
            "account_mode": account_mode,
            "live_trading_enabled": settings.live_trading_enabled,
            "portfolio": portfolio,
            "recent_orders": recent_orders,
            "equity_curve": snapshots,
            "market_overview": tickers,
            "market_error": market_error,
            "risk_settings": risk_cfg,
        }

    # ── Live Markets & Indicators ─────────────────────────────────────────────
    @app.get("/api/markets/meta")
    def market_meta() -> dict[str, Any]:
        return {"symbols": SUPPORTED_SYMBOLS, "timeframes": SUPPORTED_TIMEFRAMES}

    @app.get("/api/markets/tickers")
    def market_tickers(
        market_type: str = Query(default="spot"),
        current_user: dict[str, Any] = Depends(get_current_user),
    ) -> dict[str, Any]:
        try:
            mt = MarketType(market_type)
            return {"tickers": _market().get_24h_tickers(SUPPORTED_SYMBOLS, market_type=mt)}
        except MarketDataError as exc:
            raise HTTPException(status_code=502, detail=str(exc)) from exc

    @app.get("/api/markets/klines")
    def market_klines(
        symbol: str = Query(default="BTCUSDT"),
        timeframe: str = Query(default="1h"),
        limit: int = Query(default=150, ge=30, le=500),
        market_type: str = Query(default="spot"),
        current_user: dict[str, Any] = Depends(get_current_user),
    ) -> dict[str, Any]:
        try:
            mt = MarketType(market_type)
            df = _market().get_klines(symbol=symbol, timeframe=timeframe, limit=limit, market_type=mt)
            enriched = compute_all_indicators(df)
            # Replace NaN with None for clean JSON serialization
            records = json.loads(enriched.to_json(orient="records"))
            return {
                "symbol": symbol.upper(),
                "timeframe": timeframe,
                "market_type": mt.value,
                "candles": records,
            }
        except MarketDataError as exc:
            raise HTTPException(status_code=502, detail=str(exc)) from exc

    # ── Strategies ────────────────────────────────────────────────────────────
    @app.get("/api/strategies")
    def get_strategies(
        current_user: dict[str, Any] = Depends(get_current_user),
        database: Database = Depends(get_db),
    ) -> dict[str, Any]:
        configs = database.fetch_all("SELECT * FROM strategy_configs ORDER BY id ASC")
        for c in configs:
            c["params"] = json.loads(c.pop("params_json"))
            c["enabled"] = bool(c["enabled"])
        return {"registry": list_strategies(), "configs": configs}

    @app.put("/api/strategies/{config_id}")
    def update_strategy_config(
        config_id: int,
        req: StrategyConfigUpdate,
        current_user: dict[str, Any] = Depends(get_current_user),
        database: Database = Depends(get_db),
    ) -> dict[str, Any]:
        existing = database.fetch_one("SELECT * FROM strategy_configs WHERE id = ?", (config_id,))
        if not existing:
            raise HTTPException(status_code=404, detail="Strategy configuration not found.")
        params = req.params if req.params is not None else json.loads(existing["params_json"])
        with database.transaction() as conn:
            conn.execute(
                """
                UPDATE strategy_configs
                SET symbol = ?, timeframe = ?, params_json = ?, enabled = ?, updated_at = ?
                WHERE id = ?
                """,
                (
                    (req.symbol or existing["symbol"]).upper(),
                    req.timeframe or existing["timeframe"],
                    json.dumps(params),
                    1 if (req.enabled if req.enabled is not None else existing["enabled"]) else 0,
                    utc_now_iso(),
                    config_id,
                ),
            )
        updated = database.fetch_one("SELECT * FROM strategy_configs WHERE id = ?", (config_id,))
        assert updated is not None
        updated["params"] = json.loads(updated.pop("params_json"))
        updated["enabled"] = bool(updated["enabled"])
        return updated

    @app.post("/api/strategies/evaluate")
    def evaluate_strategy_endpoint(
        req: StrategyEvalRequest,
        current_user: dict[str, Any] = Depends(get_current_user),
        database: Database = Depends(get_db),
    ) -> dict[str, Any]:
        try:
            df = _market().get_klines(req.symbol, req.timeframe, limit=150)
            sig = evaluate_strategy(df, req.strategy_type, params=req.params)
        except (MarketDataError, ValueError) as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc

        database.execute(
            """
            INSERT INTO signals (symbol, timeframe, strategy_name, signal, confidence, price, reasons_json, created_at)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                req.symbol.upper(),
                req.timeframe,
                sig.strategy,
                sig.signal,
                sig.confidence,
                sig.price,
                json.dumps(sig.reasons),
                utc_now_iso(),
            ),
        )
        return {
            "strategy": sig.strategy,
            "symbol": req.symbol.upper(),
            "timeframe": req.timeframe,
            "signal": sig.signal,
            "confidence": sig.confidence,
            "price": sig.price,
            "reasons": sig.reasons,
            "metrics": sig.metrics,
        }

    @app.post("/api/strategies/compare-signals")
    def compare_all_strategy_signals(
        symbol: str = Query(default="BTCUSDT"),
        timeframe: str = Query(default="1h"),
        current_user: dict[str, Any] = Depends(get_current_user),
    ) -> dict[str, Any]:
        try:
            df = _market().get_klines(symbol, timeframe, limit=150)
        except MarketDataError as exc:
            raise HTTPException(status_code=502, detail=str(exc)) from exc
        results = []
        for s in list_strategies():
            sig = evaluate_strategy(df, s["id"])
            results.append(
                {
                    "strategy_id": s["id"],
                    "name": s["name"],
                    "signal": sig.signal,
                    "confidence": sig.confidence,
                    "price": sig.price,
                    "reasons": sig.reasons,
                    "metrics": sig.metrics,
                }
            )
        return {"symbol": symbol.upper(), "timeframe": timeframe, "signals": results}

    # ── AI / Machine Learning ─────────────────────────────────────────────────
    @app.post("/api/ai/train")
    def train_ml_model(
        req: MLTrainRequest,
        current_user: dict[str, Any] = Depends(get_current_user),
        database: Database = Depends(get_db),
    ) -> dict[str, Any]:
        try:
            df = _market().get_klines(req.symbol, req.timeframe, limit=req.limit)
            return MLService(database).train_and_evaluate(
                df=df,
                symbol=req.symbol,
                timeframe=req.timeframe,
                model_type=req.model_type,
                horizon=req.horizon,
            )
        except (MarketDataError, ValueError) as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc

    @app.post("/api/ai/compare")
    def compare_ml_models(
        symbol: str = Query(default="BTCUSDT"),
        timeframe: str = Query(default="1h"),
        limit: int = Query(default=300, ge=80, le=1000),
        current_user: dict[str, Any] = Depends(get_current_user),
        database: Database = Depends(get_db),
    ) -> dict[str, Any]:
        try:
            df = _market().get_klines(symbol, timeframe, limit=limit)
            models = MLService(database).compare_models(df, symbol=symbol, timeframe=timeframe)
            return {"symbol": symbol.upper(), "timeframe": timeframe, "models": models}
        except (MarketDataError, ValueError) as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc

    @app.get("/api/ai/models")
    def list_ml_models(
        current_user: dict[str, Any] = Depends(get_current_user),
        database: Database = Depends(get_db),
    ) -> dict[str, Any]:
        return {"models": MLService(database).list_models()}

    # ── Backtesting ───────────────────────────────────────────────────────────
    @app.post("/api/backtests/run")
    def run_backtest(
        req: BacktestRunRequest,
        current_user: dict[str, Any] = Depends(get_current_user),
        database: Database = Depends(get_db),
    ) -> dict[str, Any]:
        try:
            df = _market().get_klines(req.symbol, req.timeframe, limit=req.limit)
            cfg = BacktestConfig(
                strategy_type=req.strategy_type,
                symbol=req.symbol,
                timeframe=req.timeframe,
                initial_capital=req.initial_capital,
                fee_bps=req.fee_bps,
                slippage_bps=req.slippage_bps,
                position_size_pct=req.position_size_pct,
                stop_loss_pct=req.stop_loss_pct,
                take_profit_pct=req.take_profit_pct,
                params=req.params,
            )
            return BacktestEngine(database).run_and_persist(df, cfg)
        except (MarketDataError, ValueError) as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc

    @app.get("/api/backtests")
    def list_backtests(
        current_user: dict[str, Any] = Depends(get_current_user),
        database: Database = Depends(get_db),
    ) -> dict[str, Any]:
        rows = database.fetch_all(
            "SELECT id, strategy_name, symbol, timeframe, start_date, end_date, initial_capital, final_capital, metrics_json, walk_forward_json, created_at FROM backtests ORDER BY created_at DESC LIMIT 20"
        )
        for r in rows:
            r["metrics"] = json.loads(r.pop("metrics_json"))
            r["walk_forward"] = json.loads(r.pop("walk_forward_json"))
        return {"backtests": rows}

    # ── Orders & Positions ────────────────────────────────────────────────────
    @app.get("/api/orders")
    def list_orders(
        account_mode: str = Query(default="paper"),
        current_user: dict[str, Any] = Depends(get_current_user),
        database: Database = Depends(get_db),
    ) -> dict[str, Any]:
        orders = database.fetch_all(
            "SELECT * FROM orders WHERE account_mode = ? ORDER BY created_at DESC LIMIT 100",
            (account_mode,),
        )
        return {"orders": orders}

    @app.post("/api/orders")
    def submit_order(
        req: OrderSubmitRequest,
        current_user: dict[str, Any] = Depends(get_current_user),
        database: Database = Depends(get_db),
    ) -> dict[str, Any]:
        exec_svc = ExecutionService(database, price_resolver=_price_resolver)
        try:
            return exec_svc.submit_order(
                OrderIntent(
                    symbol=req.symbol,
                    side=req.side,
                    order_type=req.order_type,
                    quantity=req.quantity,
                    price=req.price,
                    stop_price=req.stop_price,
                    stop_loss=req.stop_loss,
                    take_profit=req.take_profit,
                    account_mode=AccountMode(req.account_mode),
                    market_type=MarketType(req.market_type),
                    strategy_name=req.strategy_name,
                    idempotency_key=req.idempotency_key,
                    reduce_only=req.reduce_only,
                    live_confirmation=req.live_confirmation,
                )
            )
        except Exception as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc

    @app.post("/api/orders/{order_id}/cancel")
    def cancel_order(
        order_id: int,
        current_user: dict[str, Any] = Depends(get_current_user),
        database: Database = Depends(get_db),
    ) -> dict[str, Any]:
        try:
            return ExecutionService(database, price_resolver=_price_resolver).cancel_order(order_id)
        except ExecutionError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc

    @app.post("/api/orders/{order_id}/reconcile")
    def reconcile_order(
        order_id: int,
        current_user: dict[str, Any] = Depends(get_current_user),
        database: Database = Depends(get_db),
    ) -> dict[str, Any]:
        try:
            return ExecutionService(database, price_resolver=_price_resolver).reconcile_order(order_id)
        except ExecutionError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc

    @app.get("/api/orders/export/csv")
    def export_orders_csv(
        account_mode: str = Query(default="paper"),
        current_user: dict[str, Any] = Depends(get_current_user),
        database: Database = Depends(get_db),
    ) -> Response:
        csv_data = AnalyticsService(database).export_orders_csv(account_mode)
        return Response(
            content=csv_data,
            media_type="text/csv",
            headers={"Content-Disposition": f'attachment; filename="orders_{account_mode}.csv"'},
        )

    @app.get("/api/positions")
    def list_positions(
        account_mode: str = Query(default="paper"),
        current_user: dict[str, Any] = Depends(get_current_user),
        database: Database = Depends(get_db),
    ) -> dict[str, Any]:
        summary = PortfolioService(database, price_resolver=_price_resolver).get_summary(account_mode)
        return {"positions": summary["open_positions"]}

    @app.post("/api/positions/{position_id}/close")
    def close_position(
        position_id: int,
        current_user: dict[str, Any] = Depends(get_current_user),
        database: Database = Depends(get_db),
    ) -> dict[str, Any]:
        pos = database.fetch_one("SELECT * FROM positions WHERE id = ? AND status = 'OPEN'", (position_id,))
        if not pos:
            raise HTTPException(status_code=404, detail="Open position not found.")
        close_side = "SELL" if pos["side"] == "LONG" else "BUY"
        exec_svc = ExecutionService(database, price_resolver=_price_resolver)
        return exec_svc.submit_order(
            OrderIntent(
                symbol=pos["symbol"],
                side=close_side,
                order_type="MARKET",
                quantity=float(pos["quantity"]),
                account_mode=AccountMode(pos["account_mode"]),
                market_type=MarketType(pos["market_type"]),
                strategy_name=pos["strategy_name"] or "manual_close",
                reduce_only=True,
            )
        )

    # ── Risk Management ───────────────────────────────────────────────────────
    @app.get("/api/risk/settings")
    def get_risk_settings(
        current_user: dict[str, Any] = Depends(get_current_user),
        database: Database = Depends(get_db),
    ) -> dict[str, Any]:
        return {
            "settings": RiskEngine(database).get_settings(),
            "events": database.fetch_all("SELECT * FROM risk_events ORDER BY created_at DESC LIMIT 30"),
        }

    @app.put("/api/risk/settings")
    def update_risk_settings(
        req: RiskSettingsUpdate,
        current_user: dict[str, Any] = Depends(get_current_user),
        database: Database = Depends(get_db),
    ) -> dict[str, Any]:
        updates = {k: v for k, v in req.model_dump().items() if v is not None}
        return {"settings": RiskEngine(database).update_settings(updates)}

    @app.post("/api/risk/kill-switch")
    def toggle_kill_switch(
        req: KillSwitchRequest,
        current_user: dict[str, Any] = Depends(get_current_user),
        database: Database = Depends(get_db),
    ) -> dict[str, Any]:
        return {"settings": RiskEngine(database).set_kill_switch(req.active, req.reason)}

    @app.post("/api/risk/position-size")
    def compute_position_size(
        req: PositionSizeRequest,
        current_user: dict[str, Any] = Depends(get_current_user),
    ) -> dict[str, Any]:
        qty = calculate_position_size(
            req.account_equity, req.entry_price, req.stop_loss, req.risk_per_trade_pct
        )
        notional = round(qty * req.entry_price, 2)
        return {"recommended_quantity": qty, "notional_value": notional}

    # ── Portfolio & Analytics ─────────────────────────────────────────────────
    @app.get("/api/portfolio")
    def get_portfolio(
        account_mode: str = Query(default="paper"),
        current_user: dict[str, Any] = Depends(get_current_user),
        database: Database = Depends(get_db),
    ) -> dict[str, Any]:
        return PortfolioService(database, price_resolver=_price_resolver).get_summary(account_mode)

    @app.post("/api/portfolio/snapshot")
    def take_portfolio_snapshot(
        account_mode: str = Query(default="paper"),
        current_user: dict[str, Any] = Depends(get_current_user),
        database: Database = Depends(get_db),
    ) -> dict[str, Any]:
        return PortfolioService(database, price_resolver=_price_resolver).record_snapshot(account_mode)

    @app.get("/api/analytics")
    def get_analytics(
        account_mode: str = Query(default="paper"),
        current_user: dict[str, Any] = Depends(get_current_user),
        database: Database = Depends(get_db),
    ) -> dict[str, Any]:
        return AnalyticsService(database).get_analytics(account_mode)

    @app.get("/api/analytics/export/trades.csv")
    def export_trades_csv(
        account_mode: str = Query(default="paper"),
        current_user: dict[str, Any] = Depends(get_current_user),
        database: Database = Depends(get_db),
    ) -> Response:
        csv_data = AnalyticsService(database).export_trades_csv(account_mode)
        return Response(
            content=csv_data,
            media_type="text/csv",
            headers={"Content-Disposition": f'attachment; filename="trades_{account_mode}.csv"'},
        )

    # ── Trade Journal ─────────────────────────────────────────────────────────
    @app.get("/api/journal")
    def list_journal(
        search: str = Query(default=""),
        start_date: str = Query(default=""),
        end_date: str = Query(default=""),
        current_user: dict[str, Any] = Depends(get_current_user),
        database: Database = Depends(get_db),
    ) -> dict[str, Any]:
        clauses: list[str] = []
        params: list[Any] = []
        if search.strip():
            like = f"%{search.strip()}%"
            clauses.append("(symbol LIKE ? OR strategy_name LIKE ? OR entry_reason LIKE ? OR notes LIKE ? OR tags_json LIKE ?)")
            params.extend([like, like, like, like, like])
        if start_date.strip():
            clauses.append("created_at >= ?")
            params.append(start_date.strip())
        if end_date.strip():
            clauses.append("created_at <= ?")
            params.append(f"{end_date.strip()}T23:59:59")
        where = f"WHERE {' AND '.join(clauses)}" if clauses else ""
        rows = database.fetch_all(
            f"SELECT * FROM trade_journal {where} ORDER BY created_at DESC LIMIT 100",
            tuple(params),
        )
        for r in rows:
            r["tags"] = json.loads(r.pop("tags_json"))
        return {"entries": rows}

    @app.post("/api/journal")
    def create_journal_entry(
        req: JournalEntryRequest,
        current_user: dict[str, Any] = Depends(get_current_user),
        database: Database = Depends(get_db),
    ) -> dict[str, Any]:
        now = utc_now_iso()
        entry_id = database.execute(
            """
            INSERT INTO trade_journal (
                symbol, side, strategy_name, entry_price, exit_price, pnl,
                entry_reason, exit_reason, notes, tags_json, created_at, updated_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                req.symbol.upper(),
                req.side,
                req.strategy_name,
                req.entry_price,
                req.exit_price,
                req.pnl,
                req.entry_reason,
                req.exit_reason,
                req.notes,
                json.dumps(req.tags),
                now,
                now,
            ),
        )
        row = database.fetch_one("SELECT * FROM trade_journal WHERE id = ?", (entry_id,))
        assert row is not None
        row["tags"] = json.loads(row.pop("tags_json"))
        return row

    @app.delete("/api/journal/{entry_id}")
    def delete_journal_entry(
        entry_id: int,
        current_user: dict[str, Any] = Depends(get_current_user),
        database: Database = Depends(get_db),
    ) -> dict[str, str]:
        database.execute("DELETE FROM trade_journal WHERE id = ?", (entry_id,))
        return {"status": "deleted"}

    # ── Notifications ─────────────────────────────────────────────────────────
    @app.get("/api/notifications")
    def list_notifications(
        current_user: dict[str, Any] = Depends(get_current_user),
        database: Database = Depends(get_db),
    ) -> dict[str, Any]:
        rows = database.fetch_all("SELECT * FROM notifications ORDER BY created_at DESC LIMIT 50")
        for r in rows:
            r["is_read"] = bool(r["is_read"])
        return {"notifications": rows}

    @app.post("/api/notifications/read-all")
    def mark_all_notifications_read(
        current_user: dict[str, Any] = Depends(get_current_user),
        database: Database = Depends(get_db),
    ) -> dict[str, str]:
        database.execute("UPDATE notifications SET is_read = 1 WHERE is_read = 0")
        return {"status": "ok"}

    # ── Settings & Masked Credentials ─────────────────────────────────────────
    @app.get("/api/settings")
    def get_app_settings(
        current_user: dict[str, Any] = Depends(get_current_user),
        database: Database = Depends(get_db),
    ) -> dict[str, Any]:
        stored_creds = database.fetch_all(
            "SELECT account_mode, api_key_masked, updated_at FROM exchange_credentials"
        )
        return {
            "default_account_mode": settings.default_account_mode.value,
            "live_trading_enabled": settings.live_trading_enabled,
            "paper_initial_balance": settings.paper_initial_balance,
            "endpoints": {
                "spot_testnet": "https://testnet.binance.vision/api",
                "futures_testnet": "https://testnet.binancefuture.com",
            },
            "env_credentials": {
                "spot_testnet": redact_secret(settings.spot_testnet_api_key),
                "futures_testnet": redact_secret(settings.futures_testnet_api_key),
                "live_spot": redact_secret(settings.spot_live_api_key),
                "live_futures": redact_secret(settings.futures_live_api_key),
            },
            "stored_credentials": stored_creds,
        }

    @app.post("/api/settings/credentials")
    def save_testnet_credentials(
        req: ExchangeCredentialsRequest,
        current_user: dict[str, Any] = Depends(get_current_user),
        database: Database = Depends(get_db),
    ) -> dict[str, Any]:
        masked = redact_secret(req.api_key)
        enc_key = _obfuscate(req.api_key, settings.jwt_secret)
        enc_secret = _obfuscate(req.api_secret, settings.jwt_secret)
        now = utc_now_iso()
        with database.transaction() as conn:
            existing = conn.execute(
                "SELECT id FROM exchange_credentials WHERE account_mode = ?",
                (req.account_mode,),
            ).fetchone()
            if existing:
                conn.execute(
                    """
                    UPDATE exchange_credentials
                    SET api_key_masked = ?, api_key_enc = ?, api_secret_enc = ?, updated_at = ?
                    WHERE account_mode = ?
                    """,
                    (masked, enc_key, enc_secret, now, req.account_mode),
                )
            else:
                conn.execute(
                    """
                    INSERT INTO exchange_credentials (account_mode, api_key_masked, api_key_enc, api_secret_enc, updated_at)
                    VALUES (?, ?, ?, ?, ?)
                    """,
                    (req.account_mode, masked, enc_key, enc_secret, now),
                )
        return {"account_mode": req.account_mode, "api_key_masked": masked, "updated_at": now}

    return app


app = create_app()
