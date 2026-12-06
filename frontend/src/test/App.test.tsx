import { render, screen, fireEvent, waitFor } from '@testing-library/react';
import { vi } from 'vitest';
import App from '../App';

describe('TradePilot AI Frontend', () => {
  beforeEach(() => {
    localStorage.clear();
    vi.restoreAllMocks();
  });

  it('renders full-screen welcome experience and opens authentication inside same view', async () => {
    vi.spyOn(globalThis, 'fetch').mockResolvedValue({
      ok: true,
      json: async () => ({ default_mode: 'paper' }),
    } as Response);

    render(<App />);

    expect(await screen.findByText(/TRADE SMARTER\./i)).toBeInTheDocument();
    expect(screen.getByText(/ANALYZE DEEPER\./i)).toBeInTheDocument();

    fireEvent.click(screen.getAllByRole('button', { name: /SIGN IN/i })[1]);
    expect(screen.getByText(/Sign in to TradePilot AI/i)).toBeInTheDocument();

    const toggleBtn = screen.getByRole('button', { name: /Show password/i });
    const pwInput = screen.getByLabelText(/^Password$/i);
    expect(pwInput).toHaveAttribute('type', 'password');
    fireEvent.click(toggleBtn);
    expect(pwInput).toHaveAttribute('type', 'text');

    fireEvent.click(screen.getByRole('button', { name: /Back to Welcome/i }));
    expect(screen.getByRole('button', { name: /GET STARTED/i })).toBeInTheDocument();
  });

  it('navigates across all 14 sidebar sections when authenticated', async () => {
    localStorage.setItem('tradepilot_jwt_token', 'fake-jwt-token');

    vi.spyOn(globalThis, 'fetch').mockImplementation(async (input) => {
      const url = typeof input === 'string' ? input : input.toString();
      if (url.includes('/api/auth/me')) {
        return {
          ok: true,
          json: async () => ({
            user: { id: 1, email: 'trader@test.com', full_name: 'Quant Trader', role: 'trader', created_at: '2026-01-01' },
          }),
        } as Response;
      }
      if (url.includes('/api/dashboard/overview')) {
        return {
          ok: true,
          json: async () => ({
            account_mode: 'paper',
            live_trading_enabled: false,
            portfolio: {
              account_mode: 'paper',
              initial_balance: 100000,
              account_balance: 100000,
              available_balance: 100000,
              cash_balance: 100000,
              daily_pnl: 0,
              total_pnl: 0,
              realized_pnl: 0,
              unrealized_pnl: 0,
              open_positions_count: 0,
              open_positions: [],
              total_trades: 0,
              closed_trades: 0,
              win_rate_pct: 0,
              max_drawdown_pct: 0,
              exposure_value: 0,
              exposure_pct: 0,
              allocations: [],
            },
            recent_orders: [],
            equity_curve: [],
            market_overview: [],
            market_error: null,
            risk_settings: {
              max_risk_per_trade_pct: 1.5,
              max_daily_loss_pct: 5,
              max_drawdown_pct: 15,
              max_exposure_pct: 60,
              max_open_positions: 5,
              max_consecutive_losses: 4,
              kill_switch_active: false,
              updated_at: '2026-01-01',
            },
          }),
        } as Response;
      }
      return { ok: true, json: async () => ({}) } as Response;
    });

    render(<App />);

    await waitFor(() => {
      expect(screen.getByText(/Portfolio & Risk Overview/i)).toBeInTheDocument();
    });

    const navLabels = [
      'Overview',
      'Live Markets',
      'Trading Terminal',
      'AI Signals',
      'Strategies',
      'Backtesting',
      'Portfolio',
      'Open Positions',
      'Order History',
      'Risk Management',
      'Analytics',
      'Trade Journal',
      'Notifications',
      'Settings',
    ];
    for (const label of navLabels) {
      expect(screen.getByRole('button', { name: label })).toBeInTheDocument();
    }

    fireEvent.click(screen.getByRole('button', { name: 'Backtesting' }));
    expect(screen.getByText(/Historical Backtesting & Walk-Forward Engine/i)).toBeInTheDocument();
  });
});
