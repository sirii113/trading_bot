export type AccountMode = 'paper' | 'spot_testnet' | 'futures_testnet' | 'live';
export type MarketType = 'spot' | 'futures';

export type NavSection =
  | 'overview'
  | 'markets'
  | 'terminal'
  | 'ai-signals'
  | 'strategies'
  | 'backtesting'
  | 'portfolio'
  | 'positions'
  | 'orders'
  | 'risk'
  | 'analytics'
  | 'journal'
  | 'notifications'
  | 'settings';

export interface User {
  id: number;
  email: string;
  full_name: string;
  role: string;
  created_at: string;
}

export interface Ticker24h {
  symbol: string;
  last_price: number;
  price_change_pct: number;
  high_24h: number;
  low_24h: number;
  volume_24h: number;
  quote_volume_24h: number;
}

export interface Candle {
  timestamp: number;
  open: number;
  high: number;
  low: number;
  close: number;
  volume: number;
  sma_20?: number | null;
  ema_12?: number | null;
  ema_26?: number | null;
  rsi_14?: number | null;
  macd?: number | null;
  macd_signal?: number | null;
  macd_hist?: number | null;
  bb_upper?: number | null;
  bb_middle?: number | null;
  bb_lower?: number | null;
  atr_14?: number | null;
  stoch_k?: number | null;
  stoch_d?: number | null;
}

export interface OrderRecord {
  id: number;
  client_order_id: string;
  exchange_order_id: string | null;
  account_mode: AccountMode;
  market_type: MarketType;
  symbol: string;
  side: 'BUY' | 'SELL';
  order_type: string;
  quantity: number;
  filled_quantity: number;
  price: number | null;
  avg_fill_price: number | null;
  stop_price: number | null;
  status: string;
  strategy_name: string | null;
  error_message: string | null;
  created_at: string;
}

export interface PositionRecord {
  id: number;
  symbol: string;
  side: 'LONG' | 'SHORT';
  quantity: number;
  entry_price: number;
  mark_price: number;
  stop_loss: number | null;
  take_profit: number | null;
  unrealized_pnl: number;
  notional_value?: number;
  strategy_name: string | null;
  market_type: MarketType;
}

export interface PortfolioSummary {
  account_mode: AccountMode;
  initial_balance: number;
  account_balance: number;
  available_balance: number;
  cash_balance: number;
  daily_pnl: number;
  total_pnl: number;
  realized_pnl: number;
  unrealized_pnl: number;
  open_positions_count: number;
  open_positions: PositionRecord[];
  total_trades: number;
  closed_trades: number;
  win_rate_pct: number;
  max_drawdown_pct: number;
  exposure_value: number;
  exposure_pct: number;
  allocations: Array<{ asset: string; value: number; pct: number }>;
}

export interface RiskSettings {
  max_risk_per_trade_pct: number;
  max_daily_loss_pct: number;
  max_drawdown_pct: number;
  max_exposure_pct: number;
  max_open_positions: number;
  max_consecutive_losses: number;
  kill_switch_active: boolean;
  updated_at: string;
}

export interface MLModelResult {
  id: number;
  model_name: string;
  model_type: string;
  version: string;
  symbol: string;
  timeframe: string;
  target_definition: string;
  metrics: {
    accuracy: number;
    precision: number;
    recall: number;
    f1: number;
    train_samples: number;
    test_samples: number;
    oos_strategy_return_pct: number;
    oos_buy_hold_return_pct: number;
    oos_sharpe_ratio: number;
    oos_buy_win_rate_pct: number;
  };
  feature_importances: Record<string, number>;
  latest_prediction?: {
    signal: string;
    confidence: number;
    prob_up: number;
  };
  disclaimer: string;
}

export interface BacktestResult {
  id: number | null;
  strategy_name: string;
  symbol: string;
  timeframe: string;
  initial_capital: number;
  final_capital: number;
  metrics: {
    total_return_pct: number;
    win_rate_pct: number;
    profit_factor: number;
    sharpe_ratio: number;
    max_drawdown_pct: number;
    avg_win: number;
    avg_loss: number;
    total_trades: number;
    exposure_pct: number;
    final_capital: number;
  };
  equity_curve: Array<{ timestamp: number; equity: number; drawdown_pct: number }>;
  trades: Array<{
    entry_timestamp: number;
    exit_timestamp: number;
    side: string;
    quantity: number;
    entry_price: number;
    exit_price: number;
    fee: number;
    pnl: number;
    return_pct: number;
    exit_reason: string;
  }>;
  walk_forward: Array<{
    fold: number;
    bars: number;
    total_return_pct: number;
    win_rate_pct: number;
    sharpe_ratio: number;
    max_drawdown_pct: number;
    total_trades: number;
  }>;
  assumptions: string[];
}
