import React, { useEffect, useState } from 'react';
import { apiFetch } from '../api/client';

interface JournalEntry {
  id: number;
  symbol: string;
  side: 'BUY' | 'SELL';
  strategy_name: string;
  entry_price: number;
  exit_price: number | null;
  pnl: number;
  entry_reason: string;
  exit_reason: string;
  notes: string;
  tags: string[];
  created_at: string;
}

export const TradeJournalView: React.FC = () => {
  const [entries, setEntries] = useState<JournalEntry[]>([]);
  const [search, setSearch] = useState('');
  const [symbol, setSymbol] = useState('BTCUSDT');
  const [side, setSide] = useState<'BUY' | 'SELL'>('BUY');
  const [strategy, setStrategy] = useState('ema_crossover');
  const [entryPrice, setEntryPrice] = useState('95000');
  const [pnl, setPnl] = useState('0');
  const [entryReason, setEntryReason] = useState('');
  const [notes, setNotes] = useState('');
  const [tags, setTags] = useState('momentum,trend');

  const load = async (q = search) => {
    const res = await apiFetch<{ entries: JournalEntry[] }>(`/api/journal?search=${encodeURIComponent(q)}`);
    setEntries(res.entries);
  };

  useEffect(() => {
    load('');
  }, []);

  const createEntry = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!entryReason.trim()) return;
    await apiFetch('/api/journal', {
      method: 'POST',
      body: JSON.stringify({
        symbol,
        side,
        strategy_name: strategy,
        entry_price: Number(entryPrice),
        pnl: Number(pnl),
        entry_reason: entryReason,
        notes,
        tags: tags.split(',').map((t) => t.trim()).filter(Boolean),
      }),
    });
    setEntryReason('');
    setNotes('');
    load();
  };

  const deleteEntry = async (id: number) => {
    await apiFetch(`/api/journal/${id}`, { method: 'DELETE' });
    load();
  };

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <h1 className="text-xl font-bold text-white">Trade Journal</h1>
        <form
          onSubmit={(e) => {
            e.preventDefault();
            load(search);
          }}
          className="flex gap-2"
        >
          <input
            type="search"
            value={search}
            onChange={(e) => setSearch(e.target.value)}
            placeholder="Search symbol, strategy, tag..."
            className="rounded-lg border border-slate-700 bg-slate-950 px-3 py-1.5 text-xs text-white"
          />
          <button type="submit" className="rounded-lg bg-slate-800 px-3 py-1.5 text-xs font-semibold text-white">
            Filter
          </button>
        </form>
      </div>

      <form onSubmit={createEntry} className="grid grid-cols-1 gap-3 rounded-xl border border-slate-800 bg-[#0b1327] p-4 sm:grid-cols-6">
        <input value={symbol} onChange={(e) => setSymbol(e.target.value)} placeholder="Symbol" className="rounded-lg border border-slate-700 bg-slate-950 px-3 py-2 text-xs text-white" />
        <select value={side} onChange={(e) => setSide(e.target.value as 'BUY' | 'SELL')} className="rounded-lg border border-slate-700 bg-slate-950 px-3 py-2 text-xs text-white">
          <option value="BUY">BUY</option>
          <option value="SELL">SELL</option>
        </select>
        <input value={strategy} onChange={(e) => setStrategy(e.target.value)} placeholder="Strategy" className="rounded-lg border border-slate-700 bg-slate-950 px-3 py-2 text-xs text-white" />
        <input type="number" step="any" value={entryPrice} onChange={(e) => setEntryPrice(e.target.value)} placeholder="Entry Price" className="rounded-lg border border-slate-700 bg-slate-950 px-3 py-2 text-xs font-mono text-white" />
        <input type="number" step="any" value={pnl} onChange={(e) => setPnl(e.target.value)} placeholder="P&L ($)" className="rounded-lg border border-slate-700 bg-slate-950 px-3 py-2 text-xs font-mono text-white" />
        <input value={tags} onChange={(e) => setTags(e.target.value)} placeholder="Tags (comma)" className="rounded-lg border border-slate-700 bg-slate-950 px-3 py-2 text-xs text-white" />
        <input value={entryReason} onChange={(e) => setEntryReason(e.target.value)} required placeholder="Entry reason (e.g. EMA 12/26 cross + RSI > 50)" className="sm:col-span-3 rounded-lg border border-slate-700 bg-slate-950 px-3 py-2 text-xs text-white" />
        <input value={notes} onChange={(e) => setNotes(e.target.value)} placeholder="Notes & lessons learned" className="sm:col-span-2 rounded-lg border border-slate-700 bg-slate-950 px-3 py-2 text-xs text-white" />
        <button type="submit" className="rounded-xl bg-cyan-500 py-2 text-xs font-bold text-slate-950">Add Entry</button>
      </form>

      <div className="space-y-2.5">
        {entries.map((item) => (
          <div key={item.id} className="rounded-xl border border-slate-800 bg-[#0b1327] p-4 text-xs">
            <div className="flex flex-wrap items-center justify-between gap-2">
              <div className="flex items-center gap-2">
                <span className="font-bold text-white">{item.symbol}</span>
                <span className={`font-bold ${item.side === 'BUY' ? 'text-emerald-400' : 'text-rose-400'}`}>{item.side}</span>
                <span className="text-slate-400">{item.strategy_name}</span>
                <span className="font-mono text-slate-300">@ ${item.entry_price}</span>
              </div>
              <div className="flex items-center gap-3">
                <span className={`font-mono font-bold ${item.pnl >= 0 ? 'text-emerald-400' : 'text-rose-400'}`}>
                  {item.pnl >= 0 ? '+' : ''}${item.pnl.toFixed(2)}
                </span>
                <button type="button" onClick={() => deleteEntry(item.id)} className="text-rose-400 hover:underline">Delete</button>
              </div>
            </div>
            <p className="mt-1.5 text-slate-200">{item.entry_reason}</p>
            {item.notes && <p className="mt-1 text-slate-400">{item.notes}</p>}
            {item.tags.length > 0 && (
              <div className="mt-2 flex flex-wrap gap-1.5">
                {item.tags.map((t) => (
                  <span key={t} className="rounded bg-slate-800 px-2 py-0.5 text-[10px] text-cyan-300">#{t}</span>
                ))}
              </div>
            )}
          </div>
        ))}
      </div>
    </div>
  );
};

interface NotificationItem {
  id: number;
  level: string;
  category: string;
  title: string;
  message: string;
  is_read: boolean;
  created_at: string;
}

export const NotificationsView: React.FC = () => {
  const [items, setItems] = useState<NotificationItem[]>([]);

  const load = async () => {
    const res = await apiFetch<{ notifications: NotificationItem[] }>('/api/notifications');
    setItems(res.notifications);
  };

  useEffect(() => {
    load();
  }, []);

  const markAllRead = async () => {
    await apiFetch('/api/notifications/read-all', { method: 'POST' });
    load();
  };

  return (
    <div className="space-y-4">
      <div className="flex items-center justify-between">
        <h1 className="text-xl font-bold text-white">Notifications & Alerts</h1>
        <button type="button" onClick={markAllRead} className="rounded-lg border border-slate-700 bg-slate-900 px-3 py-1.5 text-xs text-slate-200">
          Mark All Read
        </button>
      </div>
      <div className="space-y-2">
        {items.length === 0 ? (
          <p className="text-xs text-slate-400">No notifications yet.</p>
        ) : (
          items.map((n) => (
            <div key={n.id} className={`rounded-xl border p-3.5 text-xs ${n.is_read ? 'border-slate-800 bg-[#0b1327]/60' : 'border-cyan-500/40 bg-[#0b1327]'}`}>
              <div className="flex items-center justify-between">
                <span className="font-bold text-white">{n.title}</span>
                <span className="font-mono text-[10px] text-slate-400">{n.created_at.slice(0, 19)}</span>
              </div>
              <p className="mt-1 text-slate-300">{n.message}</p>
            </div>
          ))
        )}
      </div>
    </div>
  );
};

interface SettingsResponse {
  default_account_mode: string;
  live_trading_enabled: boolean;
  paper_initial_balance: number;
  endpoints: { spot_testnet: string; futures_testnet: string };
  env_credentials: Record<string, string>;
  stored_credentials: Array<{ account_mode: string; api_key_masked: string; updated_at: string }>;
}

export const SettingsView: React.FC = () => {
  const [data, setData] = useState<SettingsResponse | null>(null);
  const [mode, setMode] = useState<'spot_testnet' | 'futures_testnet'>('futures_testnet');
  const [apiKey, setApiKey] = useState('');
  const [apiSecret, setApiSecret] = useState('');
  const [savedMsg, setSavedMsg] = useState<string | null>(null);

  const load = async () => {
    const res = await apiFetch<SettingsResponse>('/api/settings');
    setData(res);
  };

  useEffect(() => {
    load();
  }, []);

  const saveCreds = async (e: React.FormEvent) => {
    e.preventDefault();
    const res = await apiFetch<{ account_mode: string; api_key_masked: string }>('/api/settings/credentials', {
      method: 'POST',
      body: JSON.stringify({ account_mode: mode, api_key: apiKey, api_secret: apiSecret }),
    });
    setSavedMsg(`Saved masked credentials for ${res.account_mode}: ${res.api_key_masked}`);
    setApiKey('');
    setApiSecret('');
    load();
  };

  if (!data) return <div className="p-6 text-xs text-slate-400">Loading settings...</div>;

  return (
    <div className="space-y-6">
      <h1 className="text-xl font-bold text-white">Settings & Testnet Credentials</h1>

      <div className="grid grid-cols-1 gap-6 lg:grid-cols-2">
        <div className="rounded-xl border border-slate-800 bg-[#0b1327] p-5 space-y-3 text-xs">
          <h2 className="text-sm font-semibold text-white">Isolated Exchange Endpoints</h2>
          <div className="space-y-2 font-mono">
            <div className="rounded-lg bg-slate-950 p-2.5">
              <p className="text-slate-400">Spot Testnet REST</p>
              <p className="text-cyan-300">{data.endpoints.spot_testnet}</p>
            </div>
            <div className="rounded-lg bg-slate-950 p-2.5">
              <p className="text-slate-400">USD-M Futures Testnet REST</p>
              <p className="text-emerald-300">{data.endpoints.futures_testnet}</p>
            </div>
            <div className="rounded-lg bg-slate-950 p-2.5">
              <p className="text-slate-400">Live Trading Safety</p>
              <p className="text-slate-200">{data.live_trading_enabled ? 'ENABLED' : 'DISABLED BY DEFAULT'}</p>
            </div>
          </div>
        </div>

        <form onSubmit={saveCreds} className="rounded-xl border border-slate-800 bg-[#0b1327] p-5 space-y-3 text-xs">
          <h2 className="text-sm font-semibold text-white">Store Testnet API Keys (Masked & Encrypted)</h2>
          {savedMsg && <div className="rounded bg-emerald-500/15 p-2 text-emerald-300">{savedMsg}</div>}
          <div>
            <label htmlFor="cred-mode" className="mb-1 block text-slate-400">Testnet Target</label>
            <select id="cred-mode" value={mode} onChange={(e) => setMode(e.target.value as 'spot_testnet' | 'futures_testnet')} className="w-full rounded-lg border border-slate-700 bg-slate-950 px-3 py-2 text-white">
              <option value="futures_testnet">USD-M Futures Testnet</option>
              <option value="spot_testnet">Spot Testnet</option>
            </select>
          </div>
          <div>
            <label htmlFor="cred-key" className="mb-1 block text-slate-400">API Key</label>
            <input id="cred-key" type="password" required minLength={8} value={apiKey} onChange={(e) => setApiKey(e.target.value)} className="w-full rounded-lg border border-slate-700 bg-slate-950 px-3 py-2 text-white" />
          </div>
          <div>
            <label htmlFor="cred-sec" className="mb-1 block text-slate-400">API Secret</label>
            <input id="cred-sec" type="password" required minLength={8} value={apiSecret} onChange={(e) => setApiSecret(e.target.value)} className="w-full rounded-lg border border-slate-700 bg-slate-950 px-3 py-2 text-white" />
          </div>
          <button type="submit" className="rounded-xl bg-cyan-500 px-4 py-2 font-bold text-slate-950">Save Testnet Credentials</button>
        </form>
      </div>
    </div>
  );
};
