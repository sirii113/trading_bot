import React, { useEffect, useState } from 'react';
import { apiFetch } from '../api/client';
import { MLModelResult } from '../types';

export const AISignalsView: React.FC = () => {
  const [symbol, setSymbol] = useState('BTCUSDT');
  const [timeframe, setTimeframe] = useState('1h');
  const [models, setModels] = useState<MLModelResult[]>([]);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const loadModels = async () => {
    try {
      const res = await apiFetch<{ models: MLModelResult[] }>('/api/ai/models');
      setModels(res.models);
    } catch {
      // ignore
    }
  };

  useEffect(() => {
    loadModels();
  }, []);

  const handleCompare = async () => {
    setLoading(true);
    setError(null);
    try {
      const res = await apiFetch<{ models: MLModelResult[] }>(
        `/api/ai/compare?symbol=${symbol}&timeframe=${timeframe}&limit=300`,
        { method: 'POST' }
      );
      setModels((prev) => [...res.models, ...prev].slice(0, 15));
    } catch (err) {
      setError(err instanceof Error ? err.message : 'ML training failed.');
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h1 className="text-xl font-bold text-white">AI & Machine Learning Signals</h1>
          <p className="text-xs text-slate-400">
            Chronological Scikit-learn training (Random Forest, Gradient Boosting, Logistic Regression) with zero look-ahead bias.
          </p>
        </div>
        <div className="flex items-center gap-2">
          <select
            aria-label="ML Symbol"
            value={symbol}
            onChange={(e) => setSymbol(e.target.value)}
            className="rounded-lg border border-slate-700 bg-slate-900 px-3 py-2 text-xs text-white"
          >
            {['BTCUSDT', 'ETHUSDT', 'SOLUSDT', 'BNBUSDT'].map((s) => (
              <option key={s} value={s}>{s}</option>
            ))}
          </select>
          <select
            aria-label="ML Timeframe"
            value={timeframe}
            onChange={(e) => setTimeframe(e.target.value)}
            className="rounded-lg border border-slate-700 bg-slate-900 px-3 py-2 text-xs text-white"
          >
            {['15m', '1h', '4h', '1d'].map((tf) => (
              <option key={tf} value={tf}>{tf}</option>
            ))}
          </select>
          <button
            type="button"
            disabled={loading}
            onClick={handleCompare}
            className="rounded-xl bg-gradient-to-r from-cyan-400 to-blue-500 px-4 py-2 text-xs font-bold text-slate-950 hover:brightness-110 disabled:opacity-60"
          >
            {loading ? 'Training Models...' : 'Train & Compare 3 Models'}
          </button>
        </div>
      </div>

      <div className="rounded-xl border border-amber-500/30 bg-amber-500/10 p-3 text-xs text-amber-200">
        Risk Notice: Model confidence reflects out-of-sample historical classification score, NOT guaranteed probability of profit. AI signals never bypass backend risk validation.
      </div>

      {error && <div className="rounded-xl border border-rose-500/40 bg-rose-500/10 p-3 text-xs text-rose-300">{error}</div>}

      <div className="grid grid-cols-1 gap-4 lg:grid-cols-3">
        {models.map((m) => (
          <div key={`${m.id}-${m.version}`} className="rounded-xl border border-slate-800 bg-[#0b1327] p-4 space-y-3">
            <div className="flex items-start justify-between">
              <div>
                <p className="text-sm font-bold text-white">{m.model_type.replace('_', ' ').toUpperCase()}</p>
                <p className="text-[11px] text-slate-400">{m.symbol} • {m.timeframe} • {m.version}</p>
              </div>
              {m.latest_prediction && (
                <span
                  className={`rounded-lg px-2.5 py-1 text-xs font-bold ${
                    m.latest_prediction.signal === 'BUY'
                      ? 'bg-emerald-500/20 text-emerald-300'
                      : m.latest_prediction.signal === 'SELL'
                      ? 'bg-rose-500/20 text-rose-300'
                      : 'bg-slate-800 text-slate-300'
                  }`}
                >
                  {m.latest_prediction.signal} ({(m.latest_prediction.confidence * 100).toFixed(1)}%)
                </span>
              )}
            </div>

            <div className="grid grid-cols-2 gap-2 text-xs font-mono">
              <div className="rounded-lg bg-slate-900/80 p-2">Accuracy: <strong className="text-white">{(m.metrics.accuracy * 100).toFixed(1)}%</strong></div>
              <div className="rounded-lg bg-slate-900/80 p-2">F1 Score: <strong className="text-cyan-300">{m.metrics.f1.toFixed(3)}</strong></div>
              <div className="rounded-lg bg-slate-900/80 p-2">Precision: <strong className="text-white">{m.metrics.precision.toFixed(3)}</strong></div>
              <div className="rounded-lg bg-slate-900/80 p-2">Recall: <strong className="text-white">{m.metrics.recall.toFixed(3)}</strong></div>
              <div className="rounded-lg bg-slate-900/80 p-2">OOS Return: <strong className={m.metrics.oos_strategy_return_pct >= 0 ? 'text-emerald-400' : 'text-rose-400'}>{m.metrics.oos_strategy_return_pct}%</strong></div>
              <div className="rounded-lg bg-slate-900/80 p-2">OOS Sharpe: <strong className="text-white">{m.metrics.oos_sharpe_ratio}</strong></div>
            </div>

            <div>
              <p className="mb-1 text-[11px] font-semibold uppercase tracking-wider text-slate-400">Top Feature Drivers</p>
              <div className="space-y-1">
                {Object.entries(m.feature_importances).slice(0, 4).map(([feat, imp]) => (
                  <div key={feat} className="flex items-center justify-between text-[11px]">
                    <span className="font-mono text-slate-300">{feat}</span>
                    <span className="font-mono text-cyan-300">{(imp * 100).toFixed(1)}%</span>
                  </div>
                ))}
              </div>
            </div>
          </div>
        ))}
      </div>
    </div>
  );
};

interface StrategyConfigItem {
  id: number;
  name: string;
  strategy_type: string;
  symbol: string;
  timeframe: string;
  params: Record<string, number>;
  enabled: boolean;
}

interface ComparedSignal {
  strategy_id: string;
  name: string;
  signal: string;
  confidence: number;
  price: number;
  reasons: string[];
}

export const StrategiesView: React.FC = () => {
  const [configs, setConfigs] = useState<StrategyConfigItem[]>([]);
  const [signals, setSignals] = useState<ComparedSignal[]>([]);
  const [symbol, setSymbol] = useState('BTCUSDT');
  const [timeframe, setTimeframe] = useState('1h');
  const [loading, setLoading] = useState(false);

  const load = async () => {
    const res = await apiFetch<{ configs: StrategyConfigItem[] }>('/api/strategies');
    setConfigs(res.configs);
  };

  useEffect(() => {
    load();
  }, []);

  const compareSignals = async () => {
    setLoading(true);
    try {
      const res = await apiFetch<{ signals: ComparedSignal[] }>(
        `/api/strategies/compare-signals?symbol=${symbol}&timeframe=${timeframe}`,
        { method: 'POST' }
      );
      setSignals(res.signals);
    } finally {
      setLoading(false);
    }
  };

  const toggleStrategy = async (cfg: StrategyConfigItem) => {
    await apiFetch(`/api/strategies/${cfg.id}`, {
      method: 'PUT',
      body: JSON.stringify({ enabled: !cfg.enabled }),
    });
    load();
  };

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h1 className="text-xl font-bold text-white">Strategy Engine (7 Explainable Strategies)</h1>
          <p className="text-xs text-slate-400">Evaluate live BUY / SELL / HOLD signals with full indicator explanations.</p>
        </div>
        <div className="flex items-center gap-2">
          <select
            aria-label="Strategy symbol"
            value={symbol}
            onChange={(e) => setSymbol(e.target.value)}
            className="rounded-lg border border-slate-700 bg-slate-900 px-3 py-2 text-xs text-white"
          >
            {['BTCUSDT', 'ETHUSDT', 'SOLUSDT', 'BNBUSDT'].map((s) => <option key={s} value={s}>{s}</option>)}
          </select>
          <select
            aria-label="Strategy timeframe"
            value={timeframe}
            onChange={(e) => setTimeframe(e.target.value)}
            className="rounded-lg border border-slate-700 bg-slate-900 px-3 py-2 text-xs text-white"
          >
            {['15m', '1h', '4h', '1d'].map((tf) => <option key={tf} value={tf}>{tf}</option>)}
          </select>
          <button
            type="button"
            onClick={compareSignals}
            disabled={loading}
            className="rounded-xl bg-gradient-to-r from-cyan-400 to-blue-500 px-4 py-2 text-xs font-bold text-slate-950"
          >
            {loading ? 'Evaluating...' : 'Evaluate All 7 Strategies'}
          </button>
        </div>
      </div>

      {signals.length > 0 && (
        <div className="grid grid-cols-1 gap-3 md:grid-cols-2 lg:grid-cols-3">
          {signals.map((s) => (
            <div key={s.strategy_id} className="rounded-xl border border-slate-800 bg-[#0b1327] p-4 space-y-2">
              <div className="flex items-center justify-between">
                <p className="text-sm font-bold text-white">{s.name}</p>
                <span
                  className={`rounded-md px-2 py-0.5 text-xs font-bold ${
                    s.signal === 'BUY'
                      ? 'bg-emerald-500/20 text-emerald-300'
                      : s.signal === 'SELL'
                      ? 'bg-rose-500/20 text-rose-300'
                      : 'bg-slate-800 text-slate-300'
                  }`}
                >
                  {s.signal} ({(s.confidence * 100).toFixed(0)}%)
                </span>
              </div>
              <p className="text-xs text-slate-300">{s.reasons.join(' ')}</p>
            </div>
          ))}
        </div>
      )}

      <div className="rounded-xl border border-slate-800 bg-[#0b1327] p-4">
        <h2 className="mb-3 text-sm font-semibold text-white">Configured Strategies</h2>
        <div className="space-y-2">
          {configs.map((c) => (
            <div key={c.id} className="flex flex-wrap items-center justify-between gap-2 rounded-lg border border-slate-800/80 bg-slate-950/60 px-4 py-3 text-xs">
              <div>
                <p className="font-semibold text-white">{c.name}</p>
                <p className="font-mono text-[11px] text-slate-400">
                  {c.strategy_type} • {c.symbol} ({c.timeframe}) • {JSON.stringify(c.params)}
                </p>
              </div>
              <button
                type="button"
                onClick={() => toggleStrategy(c)}
                className={`rounded-lg px-3 py-1.5 font-semibold ${
                  c.enabled ? 'bg-emerald-500/20 text-emerald-300 border border-emerald-500/30' : 'bg-slate-800 text-slate-400'
                }`}
              >
                {c.enabled ? 'Enabled' : 'Disabled'}
              </button>
            </div>
          ))}
        </div>
      </div>
    </div>
  );
};
