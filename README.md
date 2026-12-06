# TradePilot AI — Algorithmic Trading, Backtesting & Risk Analytics Platform

**TradePilot AI** is a full-stack algorithmic trading, quantitative research, machine learning signal, and risk analytics platform built with **Python (FastAPI, Pandas, NumPy, Scikit-learn, SQLite)** and **React (TypeScript, Vite, Tailwind CSS)**.

> **Safety First:** Paper Trading is enabled by default. Spot Testnet (`https://testnet.binance.vision/api`) and USD-M Futures Testnet (`https://testnet.binancefuture.com`) are strictly isolated. Live trading is disabled by default and requires explicit environment + confirmation guards.

---

## Key Features

- **Strict Spot vs USD-M Futures Isolation**: Dedicated `BinanceSpotAdapter`, `BinanceFuturesAdapter`, and `PaperExchangeAdapter` with zero endpoint or order-method mixing.
- **Live Market Data**: Real-time Binance public REST OHLCV & 24h ticker ingestion across 8 pairs (`BTCUSDT`, `ETHUSDT`, `SOLUSDT`, `BNBUSDT`, `XRPUSDT`, `ADAUSDT`, `DOGEUSDT`, `AVAXUSDT`) and 6 timeframes (`1m`–`1d`), with OHLCV integrity validation, TTL caching, and HTTP 429 backoff.
- **Technical Indicators**: Pure Pandas/NumPy implementations of RSI, MACD, EMA, SMA, Bollinger Bands, ATR, and Stochastic Oscillator.
- **7 Explainable Trading Strategies**: EMA Crossover, RSI Mean Reversion, MACD Momentum, Bollinger Bands, Donchian Breakout, Trend Following (EMA + ATR), and Combined Multi-Indicator Confluence — each returning `BUY`/`SELL`/`HOLD`, confidence, and human-readable reasons.
- **Chronological AI/ML Pipeline**: Scikit-learn `RandomForestClassifier`, `GradientBoostingClassifier`, and `LogisticRegression` trained on strictly causal features with chronological train/test splits (zero look-ahead bias), versioned `.pkl` artifacts, classification + OOS financial metrics, and feature-importance explanations.
- **Causal Backtesting Engine**: Bar-`t` signal → bar-`t+1` open execution with configurable fees, slippage, stop-loss, take-profit, equity/drawdown curves, and walk-forward out-of-sample validation.
- **Pre-Trade Risk Engine & Kill Switch**: Enforces max risk per trade, daily loss limit, max drawdown, max exposure, max open positions, consecutive loss protection, and an emergency kill switch before any order reaches an adapter.
- **Order Execution & Reconciliation**: Supports `MARKET`, `LIMIT`, `STOP_MARKET`, `TAKE_PROFIT_MARKET`, partial fills, idempotency keys, order cancellation, reconciliation, and SQLite position/P&L tracking.
- **Full-Screen Dark Navy Fintech UI**: Interactive Welcome + PBKDF2/JWT Auth (Sign In, Register, Forgot/Reset Password) and a 14-section workspace with SVG candlestick charts, equity/drawdown curves, trade journal, notifications, and CSV exports.

---

## System Architecture

```mermaid
flowchart LR
    UI["React + TypeScript + Tailwind UI"] -->|REST + Bearer JWT| API["FastAPI REST API & Rate Limiter"]
    API --> AUTH["PBKDF2 + PyJWT Auth"]
    API --> MD["MarketDataService (Binance Public REST)"]
    API --> IND["Technical Indicators (RSI, MACD, EMA, BB, ATR, Stoch)"]
    API --> STRAT["7 Explainable Strategies"]
    API --> ML["Scikit-learn Chronological ML Pipeline"]
    API --> BT["Causal Backtesting & Walk-Forward Engine"]
    API --> EXEC["ExecutionService"]
    EXEC -->|Mandatory Pre-Trade Check| RISK["RiskEngine + Kill Switch"]
    EXEC --> PAPER["PaperExchangeAdapter (Default)"]
    EXEC --> SPOT["BinanceSpotAdapter (Spot Testnet / Live)"]
    EXEC --> FUT["BinanceFuturesAdapter (USD-M Futures Testnet / Live)"]
    API --> DB["SQLite (WAL + Migrations)"]
```

---

## Database ER Diagram

```mermaid
erDiagram
    users ||--o{ notifications : receives
    orders ||--o{ trades : fills
    trades ||--o| trade_journal : documents
    users {
        int id PK
        string email UK
        string password_hash
        string password_salt
        string role
    }
    orders {
        int id PK
        string client_order_id UK
        string account_mode
        string market_type
        string symbol
        string side
        string order_type
        float quantity
        float filled_quantity
        string status
        string idempotency_key UK
    }
    trades {
        int id PK
        int order_id FK
        string symbol
        string side
        float quantity
        float entry_price
        float realized_pnl
        string strategy_name
    }
    positions {
        int id PK
        string account_mode
        string symbol
        string side
        float quantity
        float entry_price
        float unrealized_pnl
        string status
    }
    risk_settings {
        int id PK
        float max_risk_per_trade_pct
        float max_daily_loss_pct
        float max_drawdown_pct
        bool kill_switch_active
    }
    trade_journal {
        int id PK
        int trade_id FK
        string symbol
        string entry_reason
        text notes
    }
```

---

## Technology Stack

- **Backend**: Python 3.12+, FastAPI, Uvicorn, Pydantic v2, Pandas, NumPy, Scikit-learn, PyJWT, HTTPX, `python-binance`, SQLite (WAL mode)
- **Frontend**: React 18, TypeScript, Vite 6, Tailwind CSS v4, Lucide Icons
- **Testing & Quality**: Pytest, Vitest, React Testing Library, Ruff, GitHub Actions CI

---

## Windows Installation & Setup

### 1. Backend Setup

```powershell
git clone https://github.com/sirii113/trading_bot.git
cd trading_bot
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
Copy-Item .env.example .env
```

Start the FastAPI backend:

```powershell
uvicorn api.app:app --host 127.0.0.1 --port 8000 --reload
```

### 2. Frontend Setup

```powershell
cd frontend
npm install
npm run dev
```

Open **http://127.0.0.1:5173** in your browser.

---

## CLI Usage (Paper Trading Default)

```powershell
# Paper MARKET order (default)
python cli.py --symbol BTCUSDT --side BUY --type MARKET --quantity 0.01

# Paper LIMIT order
python cli.py --symbol BTCUSDT --side SELL --type LIMIT --quantity 0.01 --price 120000

# Explicit USD-M Futures Testnet order
python cli.py --symbol BTCUSDT --side BUY --type MARKET --quantity 0.001 --mode futures_testnet --market futures
```

---

## Testnet Configuration

1. **Binance Spot Testnet**: Generate keys at `https://testnet.binance.vision/` and set `BINANCE_SPOT_TESTNET_API_KEY` / `BINANCE_SPOT_TESTNET_API_SECRET`.
2. **Binance USD-M Futures Testnet**: Generate keys at `https://testnet.binancefuture.com/` and set `BINANCE_FUTURES_TESTNET_API_KEY` / `BINANCE_FUTURES_TESTNET_API_SECRET`.
3. Never commit `.env` or real API keys. All logs pass through `SecretRedactingFilter`.

---

## Methodology

- **Backtesting**: Signals evaluated at bar `t` close execute at bar `t+1` open with configurable taker fees (`fee_bps`) and slippage (`slippage_bps`). Intra-bar stop-loss is checked conservatively before take-profit. Walk-forward validation splits history into chronological out-of-sample folds.
- **AI/ML**: Features (`ret_1`, `ret_3`, `ret_6`, `volatility_10`, `ema_spread_pct`, `rsi_14`, `macd_hist_pct`, `bb_pct_b`, `atr_pct`, `stoch_k`, `vol_ratio_20`) are strictly backward-looking. Models are fit on the chronological first 75% and evaluated on the final 25% out-of-sample slice. Model confidence is never treated as guaranteed probability of profit, and AI signals never bypass `RiskEngine`.
- **Risk Management**: `RiskEngine.validate_order()` blocks any order breaching `max_risk_per_trade_pct`, `max_daily_loss_pct`, `max_drawdown_pct`, `max_exposure_pct`, `max_open_positions`, `max_consecutive_losses`, or when `kill_switch_active` is enabled.

---

## API Documentation

Interactive OpenAPI docs are available at `http://127.0.0.1:8000/docs` when running the backend. Key endpoints:
- `GET /api/health`
- `POST /api/auth/register`, `POST /api/auth/login`, `POST /api/auth/forgot-password`, `POST /api/auth/reset-password`
- `GET /api/dashboard/overview`
- `GET /api/markets/tickers`, `GET /api/markets/klines`
- `GET /api/strategies`, `POST /api/strategies/compare-signals`
- `POST /api/ai/train`, `POST /api/ai/compare`
- `POST /api/backtests/run`
- `GET/POST /api/orders`, `POST /api/orders/{id}/cancel`, `POST /api/orders/{id}/reconcile`
- `GET/PUT /api/risk/settings`, `POST /api/risk/kill-switch`
- `GET /api/analytics`, `GET /api/analytics/export/trades.csv`
- `GET/POST /api/journal`, `GET /api/notifications`, `GET/POST /api/settings`

---

## Running Tests & Linting

```powershell
# Backend lint + tests
ruff check .
pytest -v

# Frontend tests + production build
cd frontend
npm test
npm run build
```

---

## Troubleshooting

- **Port 8000 already in use**: Start Uvicorn on another port (`--port 8008`) and update `frontend/vite.config.ts` proxy target accordingly.
- **Market data unavailable**: Ensure outbound internet access to `api.binance.com` / `fapi.binance.com`; TradePilot AI never fabricates synthetic market prices.
