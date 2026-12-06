import React, { useState } from 'react';
import { apiFetch } from '../api/client';
import { LineAreaChart } from '../components/Charts';
import { BacktestResult } from '../types';

export const BacktestingView: React.FC = () => {
  const [strategy, setStrategy] = useState('ema_crossover');
  const [symbol, setSymbol] = useState('BTCUSDT');
  const [timeframe, setTimeframe] = useState('1h');
  const [initialCapital, setInitialCapital] = useState('10000');
  const [feeBps, setFeeBps] = useState('4');
  const [slippageBps, setSlippageBps] = useState('2');
  const [stopLossPct, setStopLossPct] = useState('2');
  const [takeProfitPct, setTakeProfitPct] = useState('4');
  const [result, setResult] = useState<BacktestResult | null>(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const runBacktest = async (e: React.FormEvent) => {
    e.preventDefault();
    setLoading(true);
    setError(null);
    try {
      const res = await apiFetch<BacktestResult>('/api/backtests/run', {
        method: 'POST',
        body: JSON.stringify({
          strategy_type: strategy,
          symbol,
          timeframe,
          limit: 300,
          initial_capital: Number(initialCapital),
          fee_bps: Number(feeBps),
          slippage_bps: Number(slippageBps),
          position_size_pct: 25,
          stop_loss_pct: Number(stopLossPct),
          take_profit_pct: Number(takeProfitPct),
        }),
      });
      setResult(res);
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Backtest failed.');
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-xl font-bold text-white">Historical Backtesting & Walk-Forward Engine</h1>
        <p className="text-xs text-slate-400">Causal bar[t] → bar[t+1] open simulation with fees, slippage, SL/TP, and out-of-sample folds.</p>
      </div>

      <form onSubmit={runBacktest} className="grid grid-cols-2 gap-3 rounded-xl border border-slate-800 bg-[#0b1327] p-4 sm:grid-cols-4 lg:grid-cols-8 items-end">
        <div className="col-span-2">
          <label htmlFor="bt-strat" className="mb-1 block text-[11px] text-slate-400">Strategy</label>
          <select id="bt-strat" value={strategy} onChange={(e) => setStrategy(e.target.value)} className="w-full rounded-lg border border-slate-700 bg-slate-950 px-2.5 py-2 text-xs text-white">
            <option value="ema_crossover">EMA Crossover</option>
            <option value="rsi">RSI Mean Reversion</option>
            <option value="macd">MACD Momentum</option>
            <option value="bollinger">Bollinger Bands</option>
            <option value="breakout">Donchian Breakout</option>
            <option value="trend_following">Trend Following</option>
            <option value="combined">Combined Confluence</option>
          </select>
        </div>
        <div>
          <label htmlFor="bt-sym" className="mb-1 block text-[11px] text-slate-400">Pair</label>
          <select id="bt-sym" value={symbol} onChange={(e) => setSymbol(e.target.value)} className="w-full rounded-lg border border-slate-700 bg-slate-950 px-2.5 py-2 text-xs text-white">
            {['BTCUSDT', 'ETHUSDT', 'SOLUSDT', 'BNBUSDT'].map((s) => <option key={s} value={s}>{s}</option>)}
          </select>
        </div>
        <div>
          <label htmlFor="bt-tf" className="mb-1 block text-[11px] text-slate-400">Timeframe</label>
          <select id="bt-tf" value={timeframe} onChange={(e) => setTimeframe(e.target.value)} className="w-full rounded-lg border border-slate-700 bg-slate-950 px-2.5 py-2 text-xs text-white">
            {['15m', '1h', '4h', '1d'].map((tf) => <option key={tf} value={tf}>{tf}</option>)}
          </select>
        </div>
        <div>
          <label htmlFor="bt-cap" className="mb-1 block text-[11px] text-slate-400">Capital ($)</label>
          <input id="bt-cap" type="number" value={initialCapital} onChange={(e) => setInitialCapital(e.target.value)} className="w-full rounded-lg border border-slate-700 bg-slate-950 px-2.5 py-2 text-xs font-mono text-white" />
        </div>
        <div>
          <label htmlFor="bt-sl" className="mb-1 block text-[11px] text-slate-400">SL % / TP %</label>
          <div className="flex gap-1">
            <input aria-label="Stop loss percent" type="number" step="0.5" value={stopLossPct} onChange={(e) => setStopLossPct(e.target.value)} className="w-1/2 rounded-lg border border-slate-700 bg-slate-950 px-2 py-2 text-xs font-mono text-white" />
            <input aria-label="Take profit percent" type="number" step="0.5" value={takeProfitPct} onChange={(e) => setTakeProfitPct(e.target.value)} className="w-1/2 rounded-lg border border-slate-700 bg-slate-950 px-2 py-2 text-xs font-mono text-white" />
          </div>
        </div>
        <div>
          <label htmlFor="bt-fee" className="mb-1 block text-[11px] text-slate-400">Fee / Slip (bps)</label>
          <div className="flex gap-1">
            <input aria-label="Fee bps" type="number" value={feeBps} onChange={(e) => setFeeBps(e.target.value)} className="w-1/2 rounded-lg border border-slate-700 bg-slate-950 px-2 py-2 text-xs font-mono text-white" />
            <input aria-label="Slippage bps" type="number" value={slippageBps} onChange={(e) => setSlippageBps(e.target.value)} className="w-1/2 rounded-lg border border-slate-700 bg-slate-950 px-2 py-2 text-xs font-mono text-white" />
          </div>
        </div>
        <button type="submit" disabled={loading} className="min-h-10 rounded-xl bg-gradient-to-r from-cyan-400 to-blue-500 px-4 py-2 text-xs font-bold text-slate-950">
          {loading ? 'Running...' : 'Run Backtest'}
        </button>
      </form>

      {error && <div className="rounded-xl border border-rose-500/40 bg-rose-500/10 p-3 text-xs text-rose-300">{error}</div>}

      {result && (
        <div className="space-y-6">
          <div className="grid grid-cols-2 gap-3 sm:grid-cols-5">
            {[
              { label: 'Total Return', val: `${result.metrics.total_return_pct}%`, tone: result.metrics.total_return_pct >= 0 ? 'text-emerald-400' : 'text-rose-400' },
              { label: 'Win Rate', val: `${result.metrics.win_rate_pct}%`, tone: 'text-cyan-300' },
              { label: 'Profit Factor', val: String(result.metrics.profit_factor), tone: 'text-white' },
              { label: 'Sharpe Ratio', val: String(result.metrics.sharpe_ratio), tone: 'text-white' },
              { label: 'Max Drawdown', val: `${result.metrics.max_drawdown_pct}%`, tone: 'text-amber-300' },
            ].map((m) => (
              <div key={m.label} className="rounded-xl border border-slate-800 bg-[#0b1327] p-3.5">
                <p className="text-[11px] text-slate-400">{m.label}</p>
                <p className={`mt-1 font-mono text-lg font-bold ${m.tone}`}>{m.val}</p>
              </div>
            ))}
          </div>

          <div className="grid grid-cols-1 gap-6 lg:grid-cols-2">
            <div>
              <h2 className="mb-2 text-sm font-semibold text-white">Equity Curve</h2>
              <LineAreaChart
                points={result.equity_curve.map((pt, idx) => ({ label: String(idx), value: pt.equity }))}
                color="#10b981"
              />
            </div>
            <div>
              <h2 className="mb-2 text-sm font-semibold text-white">Drawdown Curve (%)</h2>
              <LineAreaChart
                points={result.equity_curve.map((pt, idx) => ({ label: String(idx), value: pt.drawdown_pct }))}
                color="#f43f5e"
                valuePrefix=""
                valueSuffix="%"
              />
            </div>
          </div>

          {result.walk_forward.length > 0 && (
            <div className="rounded-xl border border-slate-800 bg-[#0b1327] p-4">
              <h2 className="mb-3 text-sm font-semibold text-white">Walk-Forward Out-of-Sample Folds</h2>
              <div className="grid grid-cols-1 gap-3 sm:grid-cols-3">
                {result.walk_forward.map((wf) => (
                  <div key={wf.fold} className="rounded-lg border border-slate-800 bg-slate-950/60 p-3 text-xs font-mono">
                    <p className="font-sans font-bold text-cyan-300">Fold {wf.fold} ({wf.bars} bars)</p>
                    <p className="mt-1">Return: {wf.total_return_pct}% | WR: {wf.win_rate_pct}%</p>
                    <p>Sharpe: {wf.sharpe_ratio} | MaxDD: {wf.max_drawdown_pct}%</p>
                  </div>
                ))}
              </div>
            </div>
          )}

          <div className="rounded-xl border border-slate-800 bg-[#0b1327] p-4">
            <h2 className="mb-2 text-sm font-semibold text-white">Simulation Assumptions</h2>
            <ul className="list-disc pl-5 text-xs text-slate-300 space-y-1">
              {result.assumptions.map((a) => <li key={a}>{a}</li>)}
            </ul>
          </div>
        </div>
      )}
    </div>
  );
};
