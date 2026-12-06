import React, { useEffect, useState } from 'react';
import { RefreshCw } from 'lucide-react';
import { apiFetch } from '../api/client';
import { CandlestickChart } from '../components/Charts';
import { AccountMode, Candle, MarketType, Ticker24h } from '../types';

const SYMBOLS = ['BTCUSDT', 'ETHUSDT', 'SOLUSDT', 'BNBUSDT', 'XRPUSDT', 'ADAUSDT', 'DOGEUSDT', 'AVAXUSDT'];
const TIMEFRAMES = ['1m', '5m', '15m', '1h', '4h', '1d'];

export const LiveMarketsView: React.FC = () => {
  const [symbol, setSymbol] = useState('BTCUSDT');
  const [timeframe, setTimeframe] = useState('1h');
  const [marketType, setMarketType] = useState<MarketType>('spot');
  const [showEma, setShowEma] = useState(true);
  const [showBb, setShowBb] = useState(true);
  const [tickers, setTickers] = useState<Ticker24h[]>([]);
  const [candles, setCandles] = useState<Candle[]>([]);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const loadData = async () => {
    setLoading(true);
    setError(null);
    try {
      const [tRes, kRes] = await Promise.all([
        apiFetch<{ tickers: Ticker24h[] }>(`/api/markets/tickers?market_type=${marketType}`),
        apiFetch<{ candles: Candle[] }>(`/api/markets/klines?symbol=${symbol}&timeframe=${timeframe}&limit=120&market_type=${marketType}`),
      ]);
      setTickers(tRes.tickers);
      setCandles(kRes.candles);
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Failed to fetch live market data.');
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    loadData();
  }, [symbol, timeframe, marketType]);

  const latest = candles[candles.length - 1];

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h1 className="text-xl font-bold text-white">Live Markets & Technical Overlays</h1>
          <p className="text-xs text-slate-400">Real-time Binance OHLCV feed with RSI, MACD, EMA, SMA, Bollinger Bands, ATR & Stochastic.</p>
        </div>
        <div className="flex flex-wrap items-center gap-2">
          <select
            aria-label="Market type"
            value={marketType}
            onChange={(e) => setMarketType(e.target.value as MarketType)}
            className="rounded-lg border border-slate-700 bg-slate-900 px-3 py-2 text-xs text-white"
          >
            <option value="spot">Spot Market</option>
            <option value="futures">USD-M Futures</option>
          </select>
          <select
            aria-label="Trading pair"
            value={symbol}
            onChange={(e) => setSymbol(e.target.value)}
            className="rounded-lg border border-slate-700 bg-slate-900 px-3 py-2 text-xs font-semibold text-cyan-300"
          >
            {SYMBOLS.map((s) => (
              <option key={s} value={s}>{s}</option>
            ))}
          </select>
          <div className="flex rounded-lg border border-slate-700 bg-slate-900 p-0.5">
            {TIMEFRAMES.map((tf) => (
              <button
                key={tf}
                type="button"
                onClick={() => setTimeframe(tf)}
                className={`rounded-md px-2.5 py-1 text-xs font-medium ${
                  timeframe === tf ? 'bg-cyan-500 text-slate-950 font-bold' : 'text-slate-300 hover:text-white'
                }`}
              >
                {tf}
              </button>
            ))}
          </div>
          <button
            type="button"
            onClick={loadData}
            className="inline-flex items-center gap-1.5 rounded-lg border border-slate-700 bg-slate-900 px-3 py-2 text-xs text-slate-200 hover:border-cyan-400/50"
          >
            <RefreshCw className={`h-3.5 w-3.5 ${loading ? 'animate-spin' : ''}`} />
            Sync
          </button>
        </div>
      </div>

      {error && (
        <div className="rounded-xl border border-amber-500/40 bg-amber-500/10 p-3 text-xs text-amber-200">
          {error}
        </div>
      )}

      <div className="flex flex-wrap items-center gap-4 text-xs">
        <label className="inline-flex items-center gap-2 text-slate-300">
          <input type="checkbox" checked={showEma} onChange={(e) => setShowEma(e.target.checked)} className="accent-cyan-400" />
          EMA 12 / 26 Overlay
        </label>
        <label className="inline-flex items-center gap-2 text-slate-300">
          <input type="checkbox" checked={showBb} onChange={(e) => setShowBb(e.target.checked)} className="accent-cyan-400" />
          Bollinger Bands (20, 2.0)
        </label>
      </div>

      <CandlestickChart candles={candles} showEma={showEma} showBollinger={showBb} />

      {latest && (
        <div className="grid grid-cols-2 gap-3 sm:grid-cols-6">
          {[
            { label: 'RSI (14)', val: latest.rsi_14?.toFixed(2) ?? '—' },
            { label: 'MACD', val: latest.macd?.toFixed(4) ?? '—' },
            { label: 'MACD Signal', val: latest.macd_signal?.toFixed(4) ?? '—' },
            { label: 'SMA (20)', val: latest.sma_20?.toFixed(2) ?? '—' },
            { label: 'ATR (14)', val: latest.atr_14?.toFixed(2) ?? '—' },
            { label: 'Stoch %K', val: latest.stoch_k?.toFixed(1) ?? '—' },
          ].map((m) => (
            <div key={m.label} className="rounded-xl border border-slate-800 bg-[#0b1327] p-3">
              <p className="text-[10px] uppercase tracking-wider text-slate-400">{m.label}</p>
              <p className="mt-1 font-mono text-sm font-bold text-white">{m.val}</p>
            </div>
          ))}
        </div>
      )}

      <div className="rounded-xl border border-slate-800/90 bg-[#0b1327] p-4">
        <h2 className="mb-3 text-sm font-semibold text-white">All Tracked Pairs ({marketType.toUpperCase()})</h2>
        <div tabIndex={0} role="region" aria-label="Tracked pairs" className="overflow-auto">
          <table className="w-full text-left text-xs">
            <thead className="border-b border-slate-800 text-slate-400">
              <tr>
                <th className="py-2">Pair</th>
                <th className="py-2 text-right">Last Price</th>
                <th className="py-2 text-right">24h Change</th>
                <th className="py-2 text-right">24h High</th>
                <th className="py-2 text-right">24h Low</th>
                <th className="py-2 text-right">Quote Volume</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-800/60 font-mono">
              {tickers.map((t) => (
                <tr
                  key={t.symbol}
                  onClick={() => setSymbol(t.symbol)}
                  className="cursor-pointer hover:bg-slate-800/40"
                >
                  <td className="py-2.5 font-sans font-semibold text-cyan-300">{t.symbol}</td>
                  <td className="py-2.5 text-right text-white">${t.last_price.toLocaleString()}</td>
                  <td className={`py-2.5 text-right ${t.price_change_pct >= 0 ? 'text-emerald-400' : 'text-rose-400'}`}>
                    {t.price_change_pct >= 0 ? '+' : ''}{t.price_change_pct.toFixed(2)}%
                  </td>
                  <td className="py-2.5 text-right text-slate-300">${t.high_24h.toLocaleString()}</td>
                  <td className="py-2.5 text-right text-slate-300">${t.low_24h.toLocaleString()}</td>
                  <td className="py-2.5 text-right text-slate-400">${Math.round(t.quote_volume_24h).toLocaleString()}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </div>
    </div>
  );
};

export const TradingTerminalView: React.FC<{ accountMode: AccountMode }> = ({ accountMode }) => {
  const [symbol, setSymbol] = useState('BTCUSDT');
  const [marketType, setMarketType] = useState<MarketType>(accountMode === 'spot_testnet' ? 'spot' : 'futures');
  const [side, setSide] = useState<'BUY' | 'SELL'>('BUY');
  const [orderType, setOrderType] = useState<'MARKET' | 'LIMIT' | 'STOP_MARKET'>('MARKET');
  const [quantity, setQuantity] = useState('0.01');
  const [price, setPrice] = useState('');
  const [stopLoss, setStopLoss] = useState('');
  const [takeProfit, setTakeProfit] = useState('');
  const [candles, setCandles] = useState<Candle[]>([]);
  const [submitting, setSubmitting] = useState(false);
  const [resultMsg, setResultMsg] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    if (accountMode === 'spot_testnet') setMarketType('spot');
    else if (accountMode === 'futures_testnet') setMarketType('futures');
  }, [accountMode]);

  useEffect(() => {
    apiFetch<{ candles: Candle[] }>(`/api/markets/klines?symbol=${symbol}&timeframe=15m&limit=90&market_type=${marketType}`)
      .then((res) => setCandles(res.candles))
      .catch(() => {});
  }, [symbol, marketType]);

  const lastPrice = candles[candles.length - 1]?.close ?? 0;

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setError(null);
    setResultMsg(null);
    const qty = Number(quantity);
    if (!qty || qty <= 0) {
      setError('Quantity must be greater than 0.');
      return;
    }
    setSubmitting(true);
    try {
      const payload = {
        symbol,
        side,
        order_type: orderType,
        quantity: qty,
        price: orderType === 'LIMIT' && price ? Number(price) : null,
        stop_price: orderType === 'STOP_MARKET' && price ? Number(price) : null,
        stop_loss: stopLoss ? Number(stopLoss) : null,
        take_profit: takeProfit ? Number(takeProfit) : null,
        account_mode: accountMode,
        market_type: marketType,
        strategy_name: 'terminal_manual',
        idempotency_key: `term-${Date.now()}-${Math.random().toString(36).slice(2, 7)}`,
      };
      const res = await apiFetch<{ order: { client_order_id: string; status: string; avg_fill_price: number } }>(
        '/api/orders',
        { method: 'POST', body: JSON.stringify(payload) }
      );
      setResultMsg(`Order ${res.order.client_order_id} -> ${res.order.status} @ ${res.order.avg_fill_price || 'MKT'}`);
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Order submission failed.');
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-xl font-bold text-white">Trading Terminal</h1>
        <p className="text-xs text-slate-400">
          Every order passes pre-trade RiskEngine validation. Environment: <strong className="text-cyan-300 uppercase">{accountMode}</strong>
        </p>
      </div>

      <div className="grid grid-cols-1 gap-6 lg:grid-cols-12">
        <div className="lg:col-span-8">
          <CandlestickChart candles={candles} showEma showBollinger={false} height={380} />
        </div>

        <form onSubmit={handleSubmit} className="lg:col-span-4 rounded-xl border border-slate-800 bg-[#0b1327] p-5 space-y-4">
          <div className="flex items-center justify-between">
            <h2 className="text-sm font-bold text-white">Order Ticket</h2>
            <span className="font-mono text-xs text-cyan-300">Mark: ${lastPrice ? lastPrice.toLocaleString() : '—'}</span>
          </div>

          <div className="grid grid-cols-2 gap-2">
            <button
              type="button"
              onClick={() => setSide('BUY')}
              className={`rounded-lg py-2.5 text-xs font-bold ${
                side === 'BUY' ? 'bg-emerald-500 text-slate-950' : 'bg-slate-900 text-slate-300 border border-slate-700'
              }`}
            >
              BUY / LONG
            </button>
            <button
              type="button"
              onClick={() => setSide('SELL')}
              className={`rounded-lg py-2.5 text-xs font-bold ${
                side === 'SELL' ? 'bg-rose-500 text-white' : 'bg-slate-900 text-slate-300 border border-slate-700'
              }`}
            >
              SELL / SHORT
            </button>
          </div>

          <div className="grid grid-cols-2 gap-3">
            <div>
              <label htmlFor="term-symbol" className="mb-1 block text-[11px] text-slate-400">Symbol</label>
              <select
                id="term-symbol"
                value={symbol}
                onChange={(e) => setSymbol(e.target.value)}
                className="w-full rounded-lg border border-slate-700 bg-slate-950 px-2.5 py-2 text-xs text-white"
              >
                {SYMBOLS.map((s) => <option key={s} value={s}>{s}</option>)}
              </select>
            </div>
            <div>
              <label htmlFor="term-market" className="mb-1 block text-[11px] text-slate-400">Market</label>
              <select
                id="term-market"
                value={marketType}
                disabled={accountMode === 'spot_testnet' || accountMode === 'futures_testnet'}
                onChange={(e) => setMarketType(e.target.value as MarketType)}
                className="w-full rounded-lg border border-slate-700 bg-slate-950 px-2.5 py-2 text-xs text-white disabled:opacity-70"
              >
                <option value="futures">USD-M Futures</option>
                <option value="spot">Spot</option>
              </select>
            </div>
          </div>

          <div>
            <label htmlFor="term-type" className="mb-1 block text-[11px] text-slate-400">Order Type</label>
            <select
              id="term-type"
              value={orderType}
              onChange={(e) => setOrderType(e.target.value as 'MARKET' | 'LIMIT' | 'STOP_MARKET')}
              className="w-full rounded-lg border border-slate-700 bg-slate-950 px-2.5 py-2 text-xs text-white"
            >
              <option value="MARKET">MARKET</option>
              <option value="LIMIT">LIMIT</option>
              <option value="STOP_MARKET">STOP_MARKET</option>
            </select>
          </div>

          <div>
            <label htmlFor="term-qty" className="mb-1 block text-[11px] text-slate-400">Quantity</label>
            <input
              id="term-qty"
              type="number"
              step="any"
              min="0.0001"
              required
              value={quantity}
              onChange={(e) => setQuantity(e.target.value)}
              className="w-full rounded-lg border border-slate-700 bg-slate-950 px-3 py-2 text-xs font-mono text-white"
            />
          </div>

          {orderType !== 'MARKET' && (
            <div>
              <label htmlFor="term-price" className="mb-1 block text-[11px] text-slate-400">
                {orderType === 'LIMIT' ? 'Limit Price' : 'Stop Trigger Price'}
              </label>
              <input
                id="term-price"
                type="number"
                step="any"
                required
                value={price}
                onChange={(e) => setPrice(e.target.value)}
                className="w-full rounded-lg border border-slate-700 bg-slate-950 px-3 py-2 text-xs font-mono text-white"
              />
            </div>
          )}

          <div className="grid grid-cols-2 gap-3">
            <div>
              <label htmlFor="term-sl" className="mb-1 block text-[11px] text-slate-400">Stop-Loss (opt)</label>
              <input
                id="term-sl"
                type="number"
                step="any"
                value={stopLoss}
                onChange={(e) => setStopLoss(e.target.value)}
                className="w-full rounded-lg border border-slate-700 bg-slate-950 px-3 py-2 text-xs font-mono text-white"
              />
            </div>
            <div>
              <label htmlFor="term-tp" className="mb-1 block text-[11px] text-slate-400">Take-Profit (opt)</label>
              <input
                id="term-tp"
                type="number"
                step="any"
                value={takeProfit}
                onChange={(e) => setTakeProfit(e.target.value)}
                className="w-full rounded-lg border border-slate-700 bg-slate-950 px-3 py-2 text-xs font-mono text-white"
              />
            </div>
          </div>

          {error && <div className="rounded-lg border border-rose-500/40 bg-rose-500/10 p-2.5 text-xs text-rose-300">{error}</div>}
          {resultMsg && <div className="rounded-lg border border-emerald-500/40 bg-emerald-500/10 p-2.5 text-xs text-emerald-300">{resultMsg}</div>}

          <button
            type="submit"
            disabled={submitting}
            className="w-full min-h-11 rounded-xl bg-gradient-to-r from-cyan-400 to-blue-500 py-2.5 text-xs font-bold uppercase tracking-wider text-slate-950 hover:brightness-110 disabled:opacity-60"
          >
            {submitting ? 'Validating & Routing...' : `Submit ${side} Order (${accountMode})`}
          </button>
        </form>
      </div>
    </div>
  );
};
