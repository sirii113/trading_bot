import React, { useEffect, useState } from 'react';
import { Download, ShieldAlert } from 'lucide-react';
import { apiFetch, downloadCsv } from '../api/client';
import { BarChart, LineAreaChart } from '../components/Charts';
import { AccountMode, RiskSettings } from '../types';

interface RiskEvent {
  id: number;
  event_type: string;
  severity: string;
  symbol: string | null;
  message: string;
  created_at: string;
}

export const RiskManagementView: React.FC<{ onKillSwitchChange?: (active: boolean) => void }> = ({
  onKillSwitchChange,
}) => {
  const [settings, setSettings] = useState<RiskSettings | null>(null);
  const [events, setEvents] = useState<RiskEvent[]>([]);
  const [savedMsg, setSavedMsg] = useState<string | null>(null);

  // Position Size Calculator
  const [equity, setEquity] = useState('100000');
  const [entry, setEntry] = useState('95000');
  const [stop, setStop] = useState('93500');
  const [riskPct, setRiskPct] = useState('1.5');
  const [calcResult, setCalcResult] = useState<{ recommended_quantity: number; notional_value: number } | null>(null);

  const load = async () => {
    const res = await apiFetch<{ settings: RiskSettings; events: RiskEvent[] }>('/api/risk/settings');
    setSettings(res.settings);
    setEvents(res.events);
    onKillSwitchChange?.(res.settings.kill_switch_active);
  };

  useEffect(() => {
    load();
  }, []);

  const saveSettings = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!settings) return;
    const res = await apiFetch<{ settings: RiskSettings }>('/api/risk/settings', {
      method: 'PUT',
      body: JSON.stringify(settings),
    });
    setSettings(res.settings);
    setSavedMsg('Risk limits saved.');
  };

  const toggleKillSwitch = async () => {
    if (!settings) return;
    const res = await apiFetch<{ settings: RiskSettings }>('/api/risk/kill-switch', {
      method: 'POST',
      body: JSON.stringify({
        active: !settings.kill_switch_active,
        reason: 'Manual operator toggle from Risk Management',
      }),
    });
    setSettings(res.settings);
    onKillSwitchChange?.(res.settings.kill_switch_active);
    load();
  };

  const calcPosSize = async (e: React.FormEvent) => {
    e.preventDefault();
    const res = await apiFetch<{ recommended_quantity: number; notional_value: number }>('/api/risk/position-size', {
      method: 'POST',
      body: JSON.stringify({
        account_equity: Number(equity),
        entry_price: Number(entry),
        stop_loss: Number(stop),
        risk_per_trade_pct: Number(riskPct),
      }),
    });
    setCalcResult(res);
  };

  if (!settings) return <div className="p-6 text-xs text-slate-400">Loading risk controls...</div>;

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h1 className="text-xl font-bold text-white">Risk Management & Kill Switch</h1>
          <p className="text-xs text-slate-400">All orders and AI signals pass backend RiskEngine validation before routing.</p>
        </div>
        <button
          type="button"
          onClick={toggleKillSwitch}
          className={`inline-flex items-center gap-2 rounded-xl px-4 py-2.5 text-xs font-bold ${
            settings.kill_switch_active
              ? 'bg-emerald-500 text-slate-950'
              : 'bg-rose-600 text-white shadow-lg shadow-rose-900/40'
          }`}
        >
          <ShieldAlert className="h-4 w-4" />
          {settings.kill_switch_active ? 'Deactivate Kill Switch' : 'Activate Emergency Kill Switch'}
        </button>
      </div>

      {savedMsg && <div className="rounded-lg border border-emerald-500/40 bg-emerald-500/10 p-2.5 text-xs text-emerald-300">{savedMsg}</div>}

      <div className="grid grid-cols-1 gap-6 lg:grid-cols-2">
        <form onSubmit={saveSettings} className="rounded-xl border border-slate-800 bg-[#0b1327] p-5 space-y-3">
          <h2 className="text-sm font-semibold text-white">Portfolio Risk Limits</h2>
          <div className="grid grid-cols-2 gap-3 text-xs">
            {[
              { key: 'max_risk_per_trade_pct', label: 'Max Risk / Trade (%)' },
              { key: 'max_daily_loss_pct', label: 'Max Daily Loss (%)' },
              { key: 'max_drawdown_pct', label: 'Max Drawdown (%)' },
              { key: 'max_exposure_pct', label: 'Max Exposure (%)' },
              { key: 'max_open_positions', label: 'Max Open Positions' },
              { key: 'max_consecutive_losses', label: 'Max Consecutive Losses' },
            ].map((field) => (
              <div key={field.key}>
                <label className="mb-1 block text-slate-400">{field.label}</label>
                <input
                  type="number"
                  step="any"
                  value={settings[field.key as keyof RiskSettings] as number}
                  onChange={(e) => setSettings({ ...settings, [field.key]: Number(e.target.value) })}
                  className="w-full rounded-lg border border-slate-700 bg-slate-950 px-3 py-2 font-mono text-white"
                />
              </div>
            ))}
          </div>
          <button type="submit" className="rounded-xl bg-cyan-500 px-4 py-2 text-xs font-bold text-slate-950">
            Save Risk Configuration
          </button>
        </form>

        <form onSubmit={calcPosSize} className="rounded-xl border border-slate-800 bg-[#0b1327] p-5 space-y-3">
          <h2 className="text-sm font-semibold text-white">Risk-Based Position Size Calculator</h2>
          <div className="grid grid-cols-2 gap-3 text-xs">
            <div>
              <label className="mb-1 block text-slate-400">Account Equity ($)</label>
              <input type="number" value={equity} onChange={(e) => setEquity(e.target.value)} className="w-full rounded-lg border border-slate-700 bg-slate-950 px-3 py-2 font-mono text-white" />
            </div>
            <div>
              <label className="mb-1 block text-slate-400">Risk / Trade (%)</label>
              <input type="number" step="0.1" value={riskPct} onChange={(e) => setRiskPct(e.target.value)} className="w-full rounded-lg border border-slate-700 bg-slate-950 px-3 py-2 font-mono text-white" />
            </div>
            <div>
              <label className="mb-1 block text-slate-400">Entry Price ($)</label>
              <input type="number" step="any" value={entry} onChange={(e) => setEntry(e.target.value)} className="w-full rounded-lg border border-slate-700 bg-slate-950 px-3 py-2 font-mono text-white" />
            </div>
            <div>
              <label className="mb-1 block text-slate-400">Stop-Loss Price ($)</label>
              <input type="number" step="any" value={stop} onChange={(e) => setStop(e.target.value)} className="w-full rounded-lg border border-slate-700 bg-slate-950 px-3 py-2 font-mono text-white" />
            </div>
          </div>
          <button type="submit" className="rounded-xl border border-cyan-500/40 bg-cyan-500/15 px-4 py-2 text-xs font-semibold text-cyan-200">
            Calculate Safe Quantity
          </button>
          {calcResult && (
            <div className="rounded-lg border border-slate-800 bg-slate-950/70 p-3 text-xs font-mono">
              Recommended Qty: <strong className="text-cyan-300">{calcResult.recommended_quantity}</strong> | Notional: <strong className="text-white">${calcResult.notional_value.toLocaleString()}</strong>
            </div>
          )}
        </form>
      </div>

      <div className="rounded-xl border border-slate-800 bg-[#0b1327] p-4">
        <h2 className="mb-3 text-sm font-semibold text-white">Risk Audit Events</h2>
        {events.length === 0 ? (
          <p className="text-xs text-slate-400">No risk breach or kill-switch events recorded.</p>
        ) : (
          <div className="space-y-2 text-xs">
            {events.map((ev) => (
              <div key={ev.id} className="flex items-center justify-between rounded-lg border border-slate-800/80 bg-slate-950/60 px-3 py-2">
                <div>
                  <span className="font-bold text-amber-300">{ev.event_type}</span>{' '}
                  <span className="text-slate-300">{ev.message}</span>
                </div>
                <span className="font-mono text-[11px] text-slate-500">{ev.created_at.slice(0, 19)}</span>
              </div>
            ))}
          </div>
        )}
      </div>
    </div>
  );
};

interface AnalyticsResponse {
  equity_history: Array<{ timestamp: string; total_equity: number; drawdown_pct: number }>;
  daily_returns: Array<{ date: string; pnl: number }>;
  monthly_returns: Array<{ month: string; pnl: number }>;
  strategy_comparison: Array<{ strategy: string; trades: number; wins: number; losses: number; pnl: number; win_rate_pct: number }>;
  win_loss_distribution: {
    wins_count: number;
    losses_count: number;
    avg_win: number;
    avg_loss: number;
    best_trade: number;
    worst_trade: number;
  };
}

export const AnalyticsView: React.FC<{ accountMode: AccountMode }> = ({ accountMode }) => {
  const [data, setData] = useState<AnalyticsResponse | null>(null);

  useEffect(() => {
    apiFetch<AnalyticsResponse>(`/api/analytics?account_mode=${accountMode}`).then(setData).catch(() => {});
  }, [accountMode]);

  if (!data) return <div className="p-6 text-xs text-slate-400">Loading analytics...</div>;

  return (
    <div className="space-y-6">
      <div className="flex items-center justify-between">
        <h1 className="text-xl font-bold text-white">Performance Analytics ({accountMode.toUpperCase()})</h1>
        <button
          type="button"
          onClick={() => downloadCsv(`/api/analytics/export/trades.csv?account_mode=${accountMode}`, `trades_${accountMode}.csv`)}
          className="inline-flex items-center gap-1.5 rounded-lg border border-slate-700 bg-slate-900 px-3 py-2 text-xs text-slate-200 hover:border-cyan-400/50"
        >
          <Download className="h-3.5 w-3.5" />
          Export Trades CSV
        </button>
      </div>

      <div className="grid grid-cols-2 gap-3 sm:grid-cols-6">
        {[
          { label: 'Winning Trades', val: String(data.win_loss_distribution.wins_count) },
          { label: 'Losing Trades', val: String(data.win_loss_distribution.losses_count) },
          { label: 'Avg Win', val: `$${data.win_loss_distribution.avg_win}` },
          { label: 'Avg Loss', val: `$${data.win_loss_distribution.avg_loss}` },
          { label: 'Best Trade', val: `$${data.win_loss_distribution.best_trade}` },
          { label: 'Worst Trade', val: `$${data.win_loss_distribution.worst_trade}` },
        ].map((m) => (
          <div key={m.label} className="rounded-xl border border-slate-800 bg-[#0b1327] p-3">
            <p className="text-[11px] text-slate-400">{m.label}</p>
            <p className="mt-1 font-mono text-sm font-bold text-white">{m.val}</p>
          </div>
        ))}
      </div>

      <div className="grid grid-cols-1 gap-6 lg:grid-cols-2">
        <div>
          <h2 className="mb-2 text-sm font-semibold text-white">Daily Realized P&L</h2>
          <BarChart items={data.daily_returns.map((d) => ({ label: d.date, value: d.pnl }))} />
        </div>
        <div>
          <h2 className="mb-2 text-sm font-semibold text-white">Historical Equity Snapshots</h2>
          <LineAreaChart
            points={data.equity_history.map((e) => ({ label: e.timestamp.slice(0, 10), value: e.total_equity }))}
          />
        </div>
      </div>

      <div className="rounded-xl border border-slate-800 bg-[#0b1327] p-4">
        <h2 className="mb-3 text-sm font-semibold text-white">Strategy Comparison</h2>
        {data.strategy_comparison.length === 0 ? (
          <p className="text-xs text-slate-400">Execute trades to populate strategy breakdown.</p>
        ) : (
          <div tabIndex={0} role="region" aria-label="Strategy comparison" className="overflow-auto">
            <table className="w-full text-left text-xs">
              <thead className="border-b border-slate-800 text-slate-400">
                <tr>
                  <th className="py-2">Strategy</th>
                  <th className="py-2 text-right">Trades</th>
                  <th className="py-2 text-right">Win Rate</th>
                  <th className="py-2 text-right">Net P&L</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-800/60 font-mono">
                {data.strategy_comparison.map((s) => (
                  <tr key={s.strategy}>
                    <td className="py-2 font-sans font-semibold text-white">{s.strategy}</td>
                    <td className="py-2 text-right">{s.trades}</td>
                    <td className="py-2 text-right">{s.win_rate_pct}%</td>
                    <td className={`py-2 text-right ${s.pnl >= 0 ? 'text-emerald-400' : 'text-rose-400'}`}>${s.pnl.toFixed(2)}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </div>
    </div>
  );
};
