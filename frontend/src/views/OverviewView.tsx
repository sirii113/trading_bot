import React, { useEffect, useState } from 'react';
import { RefreshCw } from 'lucide-react';
import { apiFetch } from '../api/client';
import { LineAreaChart } from '../components/Charts';
import { AccountMode, OrderRecord, PortfolioSummary, RiskSettings, Ticker24h } from '../types';

interface OverviewResponse {
  account_mode: AccountMode;
  live_trading_enabled: boolean;
  portfolio: PortfolioSummary;
  recent_orders: OrderRecord[];
  equity_curve: Array<{ total_equity: number; max_drawdown: number; created_at: string }>;
  market_overview: Ticker24h[];
  market_error: string | null;
  risk_settings: RiskSettings;
}

export const OverviewView: React.FC<{ accountMode: AccountMode }> = ({ accountMode }) => {
  const [data, setData] = useState<OverviewResponse | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const load = async () => {
    setLoading(true);
    setError(null);
    try {
      const res = await apiFetch<OverviewResponse>(`/api/dashboard/overview?account_mode=${accountMode}`);
      setData(res);
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Failed to load dashboard overview.');
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    load();
  }, [accountMode]);

  if (loading && !data) {
    return <div className="p-6 text-sm text-slate-400">Loading real-time portfolio & market overview...</div>;
  }

  if (error || !data) {
    return (
      <div className="rounded-xl border border-rose-500/40 bg-rose-500/10 p-4 text-sm text-rose-300">
        {error || 'Unable to load overview.'}
      </div>
    );
  }

  const p = data.portfolio;
  const cards = [
    { label: 'Account Balance', value: `$${p.account_balance.toLocaleString()}`, tone: 'text-white' },
    { label: 'Available Balance', value: `$${p.available_balance.toLocaleString()}`, tone: 'text-cyan-300' },
    {
      label: 'Daily P&L',
      value: `${p.daily_pnl >= 0 ? '+' : ''}$${p.daily_pnl.toFixed(2)}`,
      tone: p.daily_pnl >= 0 ? 'text-emerald-400' : 'text-rose-400',
    },
    {
      label: 'Total P&L',
      value: `${p.total_pnl >= 0 ? '+' : ''}$${p.total_pnl.toFixed(2)}`,
      tone: p.total_pnl >= 0 ? 'text-emerald-400' : 'text-rose-400',
    },
    { label: 'Open Positions', value: String(p.open_positions_count), tone: 'text-white' },
    { label: 'Win Rate', value: `${p.win_rate_pct.toFixed(1)}%`, tone: 'text-cyan-300' },
    { label: 'Total Trades', value: String(p.total_trades), tone: 'text-white' },
    { label: 'Max Drawdown', value: `${p.max_drawdown_pct.toFixed(2)}%`, tone: 'text-amber-300' },
  ];

  const eqPoints =
    data.equity_curve.length > 0
      ? data.equity_curve.map((pt) => ({ label: pt.created_at.slice(11, 19), value: pt.total_equity }))
      : [{ label: 'Now', value: p.account_balance }];

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h1 className="text-xl font-bold text-white">Portfolio & Risk Overview</h1>
          <p className="text-xs text-slate-400">
            Active mode: <span className="font-semibold text-cyan-300 uppercase">{data.account_mode}</span> •{' '}
            Live trading: <span className="font-semibold text-slate-200">{data.live_trading_enabled ? 'Enabled' : 'Disabled (Safe)'}</span>
          </p>
        </div>
        <button
          type="button"
          onClick={load}
          className="inline-flex items-center gap-2 rounded-lg border border-slate-700 bg-slate-900 px-3 py-2 text-xs font-medium text-slate-200 hover:border-cyan-400/50"
        >
          <RefreshCw className={`h-3.5 w-3.5 ${loading ? 'animate-spin' : ''}`} />
          Refresh
        </button>
      </div>

      {/* KPI Grid */}
      <div className="grid grid-cols-2 gap-3 sm:grid-cols-4">
        {cards.map((c) => (
          <div key={c.label} className="rounded-xl border border-slate-800/90 bg-[#0b1327] p-4">
            <p className="text-[11px] font-medium uppercase tracking-wider text-slate-400">{c.label}</p>
            <p className={`mt-1.5 text-xl font-bold font-mono ${c.tone}`}>{c.value}</p>
          </div>
        ))}
      </div>

      {/* Equity Curve + Risk Exposure */}
      <div className="grid grid-cols-1 gap-6 lg:grid-cols-3">
        <div className="lg:col-span-2 space-y-2">
          <h2 className="text-sm font-semibold text-white">Equity Curve</h2>
          <LineAreaChart points={eqPoints} color="#22d3ee" />
        </div>

        <div className="rounded-xl border border-slate-800/90 bg-[#0b1327] p-4 space-y-4">
          <h2 className="text-sm font-semibold text-white">Risk Exposure</h2>
          <div>
            <div className="flex justify-between text-xs mb-1">
              <span className="text-slate-400">Current Exposure</span>
              <span className="font-mono text-white">
                {p.exposure_pct.toFixed(1)}% / {data.risk_settings.max_exposure_pct}%
              </span>
            </div>
            <div className="h-2.5 w-full rounded-full bg-slate-800 overflow-hidden">
              <div
                className="h-full bg-cyan-400"
                style={{ width: `${Math.min(100, (p.exposure_pct / Math.max(1, data.risk_settings.max_exposure_pct)) * 100)}%` }}
              />
            </div>
          </div>

          <div className="space-y-2 text-xs">
            <div className="flex justify-between">
              <span className="text-slate-400">Risk per Trade Limit</span>
              <span className="font-mono text-slate-200">{data.risk_settings.max_risk_per_trade_pct}%</span>
            </div>
            <div className="flex justify-between">
              <span className="text-slate-400">Max Daily Loss</span>
              <span className="font-mono text-slate-200">{data.risk_settings.max_daily_loss_pct}%</span>
            </div>
            <div className="flex justify-between">
              <span className="text-slate-400">Max Open Positions</span>
              <span className="font-mono text-slate-200">{p.open_positions_count} / {data.risk_settings.max_open_positions}</span>
            </div>
            <div className="flex justify-between">
              <span className="text-slate-400">Emergency Kill Switch</span>
              <span className={data.risk_settings.kill_switch_active ? 'font-bold text-rose-400' : 'font-semibold text-emerald-400'}>
                {data.risk_settings.kill_switch_active ? 'ACTIVE' : 'ARMED (OFF)'}
              </span>
            </div>
          </div>
        </div>
      </div>

      {/* Market Overview + Recent Orders */}
      <div className="grid grid-cols-1 gap-6 lg:grid-cols-2">
        <div className="rounded-xl border border-slate-800/90 bg-[#0b1327] p-4">
          <h2 className="mb-3 text-sm font-semibold text-white">Live Market Overview (Binance)</h2>
          {data.market_error ? (
            <p className="text-xs text-amber-300">Market feed unavailable: {data.market_error}</p>
          ) : (
            <div tabIndex={0} role="region" aria-label="Live market overview" className="overflow-auto">
              <table className="w-full text-left text-xs">
                <thead className="border-b border-slate-800 text-slate-400">
                  <tr>
                    <th className="py-2">Symbol</th>
                    <th className="py-2 text-right">Last Price</th>
                    <th className="py-2 text-right">24h %</th>
                    <th className="py-2 text-right">24h Vol</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-slate-800/60 font-mono">
                  {data.market_overview.map((t) => (
                    <tr key={t.symbol}>
                      <td className="py-2 font-sans font-semibold text-white">{t.symbol}</td>
                      <td className="py-2 text-right text-slate-200">${t.last_price.toLocaleString()}</td>
                      <td className={`py-2 text-right ${t.price_change_pct >= 0 ? 'text-emerald-400' : 'text-rose-400'}`}>
                        {t.price_change_pct >= 0 ? '+' : ''}{t.price_change_pct.toFixed(2)}%
                      </td>
                      <td className="py-2 text-right text-slate-400">{Math.round(t.volume_24h).toLocaleString()}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}
        </div>

        <div className="rounded-xl border border-slate-800/90 bg-[#0b1327] p-4">
          <h2 className="mb-3 text-sm font-semibold text-white">Recent Orders</h2>
          {data.recent_orders.length === 0 ? (
            <p className="text-xs text-slate-400">No orders placed yet in {data.account_mode} mode.</p>
          ) : (
            <div tabIndex={0} role="region" aria-label="Recent orders" className="overflow-auto">
              <table className="w-full text-left text-xs">
                <thead className="border-b border-slate-800 text-slate-400">
                  <tr>
                    <th className="py-2">Symbol</th>
                    <th className="py-2">Side</th>
                    <th className="py-2">Type</th>
                    <th className="py-2 text-right">Qty</th>
                    <th className="py-2 text-right">Status</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-slate-800/60 font-mono">
                  {data.recent_orders.map((o) => (
                    <tr key={o.id}>
                      <td className="py-2 font-sans font-semibold text-white">{o.symbol}</td>
                      <td className={`py-2 font-bold ${o.side === 'BUY' ? 'text-emerald-400' : 'text-rose-400'}`}>{o.side}</td>
                      <td className="py-2 text-slate-300">{o.order_type}</td>
                      <td className="py-2 text-right text-slate-200">{o.quantity}</td>
                      <td className="py-2 text-right text-cyan-300">{o.status}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}
        </div>
      </div>
    </div>
  );
};
