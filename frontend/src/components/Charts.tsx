import React, { useState } from 'react';
import { Candle } from '../types';

interface CandlestickChartProps {
  candles: Candle[];
  showEma?: boolean;
  showBollinger?: boolean;
  height?: number;
}

export const CandlestickChart: React.FC<CandlestickChartProps> = ({
  candles,
  showEma = true,
  showBollinger = false,
  height = 340,
}) => {
  const [hoverIdx, setHoverIdx] = useState<number | null>(null);

  if (!candles || candles.length === 0) {
    return (
      <div className="flex h-64 items-center justify-center rounded-xl border border-slate-800 bg-slate-950/60 text-sm text-slate-400">
        No market candle data available.
      </div>
    );
  }

  const visible = candles.slice(-90);
  const width = 920;
  const padL = 16;
  const padR = 72;
  const padT = 16;
  const priceH = height - 80;
  const volTop = priceH + 22;
  const volH = 44;

  const lows = visible.map((c) => Math.min(c.low, showBollinger && c.bb_lower ? c.bb_lower : c.low));
  const highs = visible.map((c) => Math.max(c.high, showBollinger && c.bb_upper ? c.bb_upper : c.high));
  const minP = Math.min(...lows);
  const maxP = Math.max(...highs);
  const rangeP = maxP - minP || 1;
  const maxVol = Math.max(...visible.map((c) => c.volume), 1);

  const plotW = width - padL - padR;
  const stepX = plotW / visible.length;
  const candleW = Math.max(2, Math.min(8, stepX * 0.68));

  const yForPrice = (p: number) => padT + ((maxP - p) / rangeP) * (priceH - padT);
  const xForIdx = (i: number) => padL + i * stepX + stepX / 2;

  const buildPath = (accessor: (c: Candle) => number | null | undefined) => {
    let d = '';
    visible.forEach((c, i) => {
      const v = accessor(c);
      if (v === null || v === undefined || Number.isNaN(v)) return;
      const x = xForIdx(i).toFixed(1);
      const y = yForPrice(v).toFixed(1);
      d += d === '' ? `M${x},${y}` : ` L${x},${y}`;
    });
    return d;
  };

  const hovered = hoverIdx !== null ? visible[hoverIdx] : visible[visible.length - 1];

  return (
    <div className="relative rounded-xl border border-slate-800/80 bg-[#080f20] p-3">
      <div className="mb-2 flex flex-wrap items-center justify-between gap-2 text-xs text-slate-300">
        <div className="flex flex-wrap items-center gap-3 font-mono">
          <span>O: <strong className="text-white">{hovered.open.toFixed(2)}</strong></span>
          <span>H: <strong className="text-emerald-400">{hovered.high.toFixed(2)}</strong></span>
          <span>L: <strong className="text-rose-400">{hovered.low.toFixed(2)}</strong></span>
          <span>C: <strong className="text-cyan-300">{hovered.close.toFixed(2)}</strong></span>
          <span>Vol: <strong className="text-slate-200">{hovered.volume.toFixed(2)}</strong></span>
        </div>
        <div className="flex items-center gap-3 text-[11px]">
          {showEma && (
            <>
              <span className="flex items-center gap-1 text-cyan-300"><span className="h-0.5 w-3 bg-cyan-400" />EMA 12</span>
              <span className="flex items-center gap-1 text-amber-300"><span className="h-0.5 w-3 bg-amber-400" />EMA 26</span>
            </>
          )}
          {showBollinger && (
            <span className="flex items-center gap-1 text-violet-300"><span className="h-0.5 w-3 bg-violet-400" />BB (20,2)</span>
          )}
        </div>
      </div>

      <svg
        viewBox={`0 0 ${width} ${height}`}
        className="w-full overflow-visible select-none"
        onMouseLeave={() => setHoverIdx(null)}
      >
        {/* Horizontal grid lines */}
        {[0, 0.25, 0.5, 0.75, 1].map((t) => {
          const p = maxP - t * rangeP;
          const y = yForPrice(p);
          return (
            <g key={t}>
              <line x1={padL} y1={y} x2={width - padR} y2={y} stroke="#1e293b" strokeDasharray="3 3" />
              <text x={width - padR + 6} y={y + 4} fill="#94a3b8" fontSize="10" fontFamily="monospace">
                {p >= 1000 ? p.toFixed(0) : p.toFixed(3)}
              </text>
            </g>
          );
        })}

        {/* Bollinger Bands */}
        {showBollinger && (
          <>
            <path d={buildPath((c) => c.bb_upper)} fill="none" stroke="#8b5cf6" strokeWidth="1.2" strokeDasharray="4 2" />
            <path d={buildPath((c) => c.bb_middle)} fill="none" stroke="#a78bfa" strokeWidth="1" opacity="0.6" />
            <path d={buildPath((c) => c.bb_lower)} fill="none" stroke="#8b5cf6" strokeWidth="1.2" strokeDasharray="4 2" />
          </>
        )}

        {/* Candles + Volume */}
        {visible.map((c, i) => {
          const x = xForIdx(i);
          const isUp = c.close >= c.open;
          const color = isUp ? '#10b981' : '#f43f5e';
          const bodyTop = yForPrice(Math.max(c.open, c.close));
          const bodyBot = yForPrice(Math.min(c.open, c.close));
          const bodyH = Math.max(1.5, bodyBot - bodyTop);
          const vH = (c.volume / maxVol) * volH;

          return (
            <g key={c.timestamp} onMouseEnter={() => setHoverIdx(i)}>
              <line x1={x} y1={yForPrice(c.high)} x2={x} y2={yForPrice(c.low)} stroke={color} strokeWidth="1.2" />
              <rect x={x - candleW / 2} y={bodyTop} width={candleW} height={bodyH} fill={color} rx="1" />
              <rect
                x={x - candleW / 2}
                y={volTop + (volH - vH)}
                width={candleW}
                height={Math.max(1, vH)}
                fill={color}
                opacity="0.35"
              />
              <rect x={x - stepX / 2} y={0} width={stepX} height={height} fill="transparent" />
            </g>
          );
        })}

        {/* EMA overlays */}
        {showEma && (
          <>
            <path d={buildPath((c) => c.ema_12)} fill="none" stroke="#22d3ee" strokeWidth="1.5" />
            <path d={buildPath((c) => c.ema_26)} fill="none" stroke="#f59e0b" strokeWidth="1.5" />
          </>
        )}

        {hoverIdx !== null && (
          <line
            x1={xForIdx(hoverIdx)}
            y1={padT}
            x2={xForIdx(hoverIdx)}
            y2={volTop + volH}
            stroke="#64748b"
            strokeDasharray="3 3"
          />
        )}
      </svg>
    </div>
  );
};

interface LineAreaChartProps {
  points: Array<{ label: string; value: number }>;
  color?: string;
  height?: number;
  valuePrefix?: string;
  valueSuffix?: string;
}

export const LineAreaChart: React.FC<LineAreaChartProps> = ({
  points,
  color = '#22d3ee',
  height = 200,
  valuePrefix = '$',
  valueSuffix = '',
}) => {
  if (!points || points.length === 0) {
    return (
      <div className="flex h-40 items-center justify-center rounded-xl border border-slate-800 bg-slate-950/50 text-xs text-slate-400">
        No series data recorded yet.
      </div>
    );
  }

  const width = 640;
  const padX = 16;
  const padY = 18;
  const vals = points.map((p) => p.value);
  const minV = Math.min(...vals);
  const maxV = Math.max(...vals);
  const range = maxV - minV || 1;

  const coords = points.map((p, i) => {
    const x = padX + (i / Math.max(1, points.length - 1)) * (width - padX * 2);
    const y = padY + ((maxV - p.value) / range) * (height - padY * 2);
    return { x, y, ...p };
  });

  const linePath = coords.map((c, i) => `${i === 0 ? 'M' : 'L'}${c.x.toFixed(1)},${c.y.toFixed(1)}`).join(' ');
  const areaPath = `${linePath} L${coords[coords.length - 1].x.toFixed(1)},${height - padY} L${coords[0].x.toFixed(1)},${height - padY} Z`;
  const gradId = `grad-${color.replace(/[^a-z0-9]/gi, '')}`;

  return (
    <div className="rounded-xl border border-slate-800/80 bg-[#080f20] p-3">
      <div className="mb-1 flex items-center justify-between text-xs text-slate-400">
        <span>Min: {valuePrefix}{minV.toFixed(2)}{valueSuffix}</span>
        <span>Latest: <strong className="text-slate-100">{valuePrefix}{vals[vals.length - 1].toFixed(2)}{valueSuffix}</strong></span>
        <span>Max: {valuePrefix}{maxV.toFixed(2)}{valueSuffix}</span>
      </div>
      <svg viewBox={`0 0 ${width} ${height}`} className="w-full">
        <defs>
          <linearGradient id={gradId} x1="0" y1="0" x2="0" y2="1">
            <stop offset="0%" stopColor={color} stopOpacity="0.32" />
            <stop offset="100%" stopColor={color} stopOpacity="0.0" />
          </linearGradient>
        </defs>
        <path d={areaPath} fill={`url(#${gradId})`} />
        <path d={linePath} fill="none" stroke={color} strokeWidth="2.2" />
      </svg>
    </div>
  );
};

interface BarChartProps {
  items: Array<{ label: string; value: number }>;
  height?: number;
}

export const BarChart: React.FC<BarChartProps> = ({ items, height = 180 }) => {
  if (!items || items.length === 0) {
    return (
      <div className="flex h-36 items-center justify-center rounded-xl border border-slate-800 bg-slate-950/50 text-xs text-slate-400">
        No return data available yet.
      </div>
    );
  }
  const maxAbs = Math.max(...items.map((i) => Math.abs(i.value)), 1);
  return (
    <div className="flex items-end gap-2 rounded-xl border border-slate-800/80 bg-[#080f20] p-4" style={{ height }}>
      {items.slice(-16).map((item) => {
        const pct = Math.max(8, (Math.abs(item.value) / maxAbs) * 100);
        const pos = item.value >= 0;
        return (
          <div key={item.label} className="flex flex-1 flex-col items-center justify-end gap-1 h-full">
            <span className={`text-[10px] font-mono ${pos ? 'text-emerald-400' : 'text-rose-400'}`}>
              {pos ? '+' : ''}{item.value.toFixed(1)}
            </span>
            <div
              className={`w-full max-w-8 rounded-t ${pos ? 'bg-emerald-500/80' : 'bg-rose-500/80'}`}
              style={{ height: `${pct * 0.7}%` }}
              title={`${item.label}: ${item.value}`}
            />
            <span className="truncate max-w-12 text-[10px] text-slate-400">{item.label.slice(-5)}</span>
          </div>
        );
      })}
    </div>
  );
};
