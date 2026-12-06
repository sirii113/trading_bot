"""Pydantic request validation schemas for TradePilot AI API."""

from __future__ import annotations

from typing import Any, Literal

from pydantic import BaseModel, Field


class RegisterRequest(BaseModel):
    email: str = Field(..., min_length=5, max_length=120)
    full_name: str = Field(..., min_length=2, max_length=80)
    password: str = Field(..., min_length=8, max_length=128)


class LoginRequest(BaseModel):
    email: str = Field(..., min_length=5, max_length=120)
    password: str = Field(..., min_length=1, max_length=128)


class ForgotPasswordRequest(BaseModel):
    email: str = Field(..., min_length=5, max_length=120)


class ResetPasswordRequest(BaseModel):
    email: str = Field(..., min_length=5, max_length=120)
    reset_token: str = Field(..., min_length=8, max_length=128)
    new_password: str = Field(..., min_length=8, max_length=128)


class OrderSubmitRequest(BaseModel):
    symbol: str = Field(default="BTCUSDT", min_length=3, max_length=20)
    side: Literal["BUY", "SELL"]
    order_type: Literal["MARKET", "LIMIT", "STOP_MARKET", "TAKE_PROFIT_MARKET", "STOP_LOSS_LIMIT"] = "MARKET"
    quantity: float = Field(..., gt=0)
    price: float | None = Field(default=None, gt=0)
    stop_price: float | None = Field(default=None, gt=0)
    stop_loss: float | None = Field(default=None, gt=0)
    take_profit: float | None = Field(default=None, gt=0)
    account_mode: Literal["paper", "spot_testnet", "futures_testnet", "live"] = "paper"
    market_type: Literal["spot", "futures"] = "futures"
    strategy_name: str = Field(default="manual", max_length=64)
    idempotency_key: str | None = Field(default=None, max_length=64)
    reduce_only: bool = False
    live_confirmation: str | None = None


class StrategyEvalRequest(BaseModel):
    strategy_type: str
    symbol: str = "BTCUSDT"
    timeframe: str = "1h"
    params: dict[str, Any] | None = None


class StrategyConfigUpdate(BaseModel):
    symbol: str | None = None
    timeframe: str | None = None
    params: dict[str, Any] | None = None
    enabled: bool | None = None


class BacktestRunRequest(BaseModel):
    strategy_type: str = "ema_crossover"
    symbol: str = "BTCUSDT"
    timeframe: str = "1h"
    limit: int = Field(default=300, ge=60, le=1000)
    initial_capital: float = Field(default=10000.0, gt=0)
    fee_bps: float = Field(default=4.0, ge=0, le=100)
    slippage_bps: float = Field(default=2.0, ge=0, le=100)
    position_size_pct: float = Field(default=25.0, gt=0, le=100)
    stop_loss_pct: float = Field(default=2.0, ge=0, le=50)
    take_profit_pct: float = Field(default=4.0, ge=0, le=200)
    params: dict[str, Any] | None = None


class MLTrainRequest(BaseModel):
    symbol: str = "BTCUSDT"
    timeframe: str = "1h"
    model_type: Literal["random_forest", "gradient_boosting", "logistic_regression"] = "random_forest"
    horizon: int = Field(default=1, ge=1, le=12)
    limit: int = Field(default=300, ge=80, le=1000)


class RiskSettingsUpdate(BaseModel):
    max_risk_per_trade_pct: float | None = Field(default=None, gt=0, le=25)
    max_daily_loss_pct: float | None = Field(default=None, gt=0, le=50)
    max_drawdown_pct: float | None = Field(default=None, gt=0, le=80)
    max_exposure_pct: float | None = Field(default=None, gt=0, le=100)
    max_open_positions: int | None = Field(default=None, ge=1, le=50)
    max_consecutive_losses: int | None = Field(default=None, ge=1, le=20)
    kill_switch_active: bool | None = None


class KillSwitchRequest(BaseModel):
    active: bool
    reason: str = ""


class PositionSizeRequest(BaseModel):
    account_equity: float = Field(..., gt=0)
    entry_price: float = Field(..., gt=0)
    stop_loss: float = Field(..., gt=0)
    risk_per_trade_pct: float = Field(default=1.5, gt=0, le=25)


class JournalEntryRequest(BaseModel):
    symbol: str = Field(..., min_length=3, max_length=20)
    side: Literal["BUY", "SELL"]
    strategy_name: str = Field(default="manual", max_length=64)
    entry_price: float = Field(..., gt=0)
    exit_price: float | None = Field(default=None, gt=0)
    pnl: float = 0.0
    entry_reason: str = Field(..., min_length=1, max_length=500)
    exit_reason: str = Field(default="", max_length=500)
    notes: str = Field(default="", max_length=2000)
    tags: list[str] = Field(default_factory=list)


class ExchangeCredentialsRequest(BaseModel):
    account_mode: Literal["spot_testnet", "futures_testnet"]
    api_key: str = Field(..., min_length=8, max_length=128)
    api_secret: str = Field(..., min_length=8, max_length=128)
