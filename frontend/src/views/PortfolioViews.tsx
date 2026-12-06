import React, { useEffect, useState } from 'react';
import { Download } from 'lucide-react';
import { apiFetch, downloadCsv } from '../api/client';
import { AccountMode, OrderRecord, PortfolioSummary, PositionRecord } from '../types';

export const PortfolioView: React.FC<{ accountMode: AccountMode }> = ({ accountMode }) => {
  const [summary, setSummary] = useState<PortfolioSummary | null>(null);

  const load = async () => {
    const res = await apiFetch<PortfolioSummary>(`/api/portfolio?account_mode=${accountMode}`);
    setSummary(res);
  };

  useEffect(() => {
    load();
  }, [accountMode]);

  const takeSnapshot = async () => {
    const res = await apiFetch<PortfolioSummary>(`/api/portfolio/snapshot?account_mode=${accountMode}`, {
      method: 'POST',
    });
    setSummary(res);
  };

  if (!summary) return <div className="p-6 text-xs text-slate-400">Loading portfolio...</div>;

  return (
    <div className="space-y-6">
      <div className="flex items-center justify-between">
        <div>
          <h1 className="text-xl font-bold text-white">Portfolio Holdings & Allocation</h1>
          <p className="text-xs text-slate-400">Mode: {summary.account_mode.toUpperCase()} • Realized + Unrealized P&L</p>
        </div>
        <button type="button" onClick={takeSnapshot} className="rounded-lg border border-cyan-500/40 bg-cyan-500/15 px-3.5 py-2 text-xs font-semibold text-cyan-200">
          Record Snapshot
        </button>
      </div>

      <div className="grid grid-cols-2 gap-3 sm:grid-cols-4">
        <div className="rounded-xl border border-slate-800 bg-[#0b1327] p-4">
          <p className="text-[11px] text-slate-400">Total Equity</p>
          <p className="mt-1 font-mono text-lg font-bold text-white">${summary.account_balance.toLocaleString()}</p>
        </div>
        <div className="rounded-xl border border-slate-800 bg-[#0b1327] p-4">
          <p className="text-[11px] text-slate-400">Cash Balance</p>
          <p className="mt-1 font-mono text-lg font-bold text-cyan-300">${summary.cash_balance.toLocaleString()}</p>
        </div>
        <div className="rounded-xl border border-slate-800 bg-[#0b1327] p-4">
          <p className="text-[11px] text-slate-400">Realized P&L</p>
          <p className={`mt-1 font-mono text-lg font-bold ${summary.realized_pnl >= 0 ? 'text-emerald-400' : 'text-rose-400'}`}>
            ${summary.realized_pnl.toFixed(2)}
          </p>
        </div>
        <div className="rounded-xl border border-slate-800 bg-[#0b1327] p-4">
          <p className="text-[11px] text-slate-400">Unrealized P&L</p>
          <p className={`mt-1 font-mono text-lg font-bold ${summary.unrealized_pnl >= 0 ? 'text-emerald-400' : 'text-rose-400'}`}>
            ${summary.unrealized_pnl.toFixed(2)}
          </p>
        </div>
      </div>

      <div className="rounded-xl border border-slate-800 bg-[#0b1327] p-4">
        <h2 className="mb-3 text-sm font-semibold text-white">Asset Allocation</h2>
        <div className="space-y-2.5">
          {summary.allocations.map((a) => (
            <div key={a.asset} className="space-y-1">
              <div className="flex justify-between text-xs">
                <span className="font-semibold text-slate-200">{a.asset}</span>
                <span className="font-mono text-slate-300">${a.value.toLocaleString()} ({a.pct}%)</span>
              </div>
              <div className="h-2 rounded-full bg-slate-800 overflow-hidden">
                <div className="h-full bg-cyan-400" style={{ width: `${Math.min(100, a.pct)}%` }} />
              </div>
            </div>
          ))}
        </div>
      </div>
    </div>
  );
};

export const OpenPositionsView: React.FC<{ accountMode: AccountMode }> = ({ accountMode }) => {
  const [positions, setPositions] = useState<PositionRecord[]>([]);
  const [msg, setMsg] = useState<string | null>(null);

  const load = async () => {
    const res = await apiFetch<{ positions: PositionRecord[] }>(`/api/positions?account_mode=${accountMode}`);
    setPositions(res.positions);
  };

  useEffect(() => {
    load();
  }, [accountMode]);

  const closePos = async (id: number) => {
    await apiFetch(`/api/positions/${id}/close`, { method: 'POST' });
    setMsg(`Closed position #${id}.`);
    load();
  };

  return (
    <div className="space-y-4">
      <h1 className="text-xl font-bold text-white">Open Positions ({accountMode.toUpperCase()})</h1>
      {msg && <div className="rounded-lg border border-emerald-500/40 bg-emerald-500/10 p-2.5 text-xs text-emerald-300">{msg}</div>}
      <div className="rounded-xl border border-slate-800 bg-[#0b1327] p-4">
        {positions.length === 0 ? (
          <p className="text-xs text-slate-400">No open positions in {accountMode} mode.</p>
        ) : (
          <div tabIndex={0} role="region" aria-label="Open positions" className="overflow-auto">
            <table className="w-full text-left text-xs">
              <thead className="border-b border-slate-800 text-slate-400">
                <tr>
                  <th className="py-2">Symbol</th>
                  <th className="py-2">Side</th>
                  <th className="py-2 text-right">Qty</th>
                  <th className="py-2 text-right">Entry</th>
                  <th className="py-2 text-right">Mark</th>
                  <th className="py-2 text-right">Unrealized P&L</th>
                  <th className="py-2 text-right">Action</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-800/60 font-mono">
                {positions.map((p) => (
                  <tr key={p.id}>
                    <td className="py-2.5 font-sans font-semibold text-white">{p.symbol}</td>
                    <td className={`py-2.5 font-bold ${p.side === 'LONG' ? 'text-emerald-400' : 'text-rose-400'}`}>{p.side}</td>
                    <td className="py-2.5 text-right">{p.quantity}</td>
                    <td className="py-2.5 text-right">${p.entry_price.toFixed(2)}</td>
                    <td className="py-2.5 text-right">${p.mark_price.toFixed(2)}</td>
                    <td className={`py-2.5 text-right ${p.unrealized_pnl >= 0 ? 'text-emerald-400' : 'text-rose-400'}`}>
                      ${p.unrealized_pnl.toFixed(2)}
                    </td>
                    <td className="py-2.5 text-right">
                      <button type="button" onClick={() => closePos(p.id)} className="rounded-md border border-rose-500/40 bg-rose-500/15 px-2.5 py-1 text-[11px] font-sans font-semibold text-rose-300">
                        Close
                      </button>
                    </td>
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

export const OrderHistoryView: React.FC<{ accountMode: AccountMode }> = ({ accountMode }) => {
  const [orders, setOrders] = useState<OrderRecord[]>([]);

  const load = async () => {
    const res = await apiFetch<{ orders: OrderRecord[] }>(`/api/orders?account_mode=${accountMode}`);
    setOrders(res.orders);
  };

  useEffect(() => {
    load();
  }, [accountMode]);

  const cancelOrder = async (id: number) => {
    await apiFetch(`/api/orders/${id}/cancel`, { method: 'POST' });
    load();
  };

  return (
    <div className="space-y-4">
      <div className="flex items-center justify-between">
        <h1 className="text-xl font-bold text-white">Order History ({accountMode.toUpperCase()})</h1>
        <button
          type="button"
          onClick={() => downloadCsv(`/api/orders/export/csv?account_mode=${accountMode}`, `orders_${accountMode}.csv`)}
          className="inline-flex items-center gap-1.5 rounded-lg border border-slate-700 bg-slate-900 px-3 py-2 text-xs text-slate-200 hover:border-cyan-400/50"
        >
          <Download className="h-3.5 w-3.5" />
          Export CSV
        </button>
      </div>
      <div className="rounded-xl border border-slate-800 bg-[#0b1327] p-4">
        {orders.length === 0 ? (
          <p className="text-xs text-slate-400">No orders recorded yet.</p>
        ) : (
          <div tabIndex={0} role="region" aria-label="Order history" className="overflow-auto">
            <table className="w-full text-left text-xs">
              <thead className="border-b border-slate-800 text-slate-400">
                <tr>
                  <th className="py-2">Client ID</th>
                  <th className="py-2">Symbol</th>
                  <th className="py-2">Side</th>
                  <th className="py-2">Type</th>
                  <th className="py-2 text-right">Qty</th>
                  <th className="py-2 text-right">Fill Price</th>
                  <th className="py-2 text-right">Status</th>
                  <th className="py-2 text-right">Action</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-800/60 font-mono">
                {orders.map((o) => (
                  <tr key={o.id}>
                    <td className="py-2 text-slate-300">{o.client_order_id}</td>
                    <td className="py-2 font-sans font-semibold text-white">{o.symbol}</td>
                    <td className={`py-2 font-bold ${o.side === 'BUY' ? 'text-emerald-400' : 'text-rose-400'}`}>{o.side}</td>
                    <td className="py-2">{o.order_type}</td>
                    <td className="py-2 text-right">{o.filled_quantity}/{o.quantity}</td>
                    <td className="py-2 text-right">${(o.avg_fill_price || o.price || 0).toFixed(2)}</td>
                    <td className="py-2 text-right text-cyan-300">{o.status}</td>
                    <td className="py-2 text-right">
                      {(o.status === 'NEW' || o.status === 'PARTIALLY_FILLED') && (
                        <button type="button" onClick={() => cancelOrder(o.id)} className="rounded border border-amber-500/40 px-2 py-0.5 text-[11px] font-sans text-amber-300">
                          Cancel
                        </button>
                      )}
                    </td>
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
