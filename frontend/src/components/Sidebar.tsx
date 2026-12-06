import React from 'react';
import {
  Activity,
  BarChart3,
  Bell,
  BookOpen,
  Brain,
  CandlestickChart as CandleIcon,
  History,
  Layers,
  LayoutDashboard,
  LogOut,
  PieChart,
  Settings,
  ShieldAlert,
  Sliders,
  Terminal,
  TrendingUp,
} from 'lucide-react';
import { AccountMode, NavSection, User } from '../types';

export const NAV_ITEMS: Array<{ id: NavSection; label: string; icon: React.ComponentType<{ className?: string }> }> = [
  { id: 'overview', label: 'Overview', icon: LayoutDashboard },
  { id: 'markets', label: 'Live Markets', icon: CandleIcon },
  { id: 'terminal', label: 'Trading Terminal', icon: Terminal },
  { id: 'ai-signals', label: 'AI Signals', icon: Brain },
  { id: 'strategies', label: 'Strategies', icon: Sliders },
  { id: 'backtesting', label: 'Backtesting', icon: Activity },
  { id: 'portfolio', label: 'Portfolio', icon: PieChart },
  { id: 'positions', label: 'Open Positions', icon: Layers },
  { id: 'orders', label: 'Order History', icon: History },
  { id: 'risk', label: 'Risk Management', icon: ShieldAlert },
  { id: 'analytics', label: 'Analytics', icon: BarChart3 },
  { id: 'journal', label: 'Trade Journal', icon: BookOpen },
  { id: 'notifications', label: 'Notifications', icon: Bell },
  { id: 'settings', label: 'Settings', icon: Settings },
];

interface SidebarProps {
  active: NavSection;
  onSelect: (section: NavSection) => void;
  accountMode: AccountMode;
  onAccountModeChange: (mode: AccountMode) => void;
  user: User;
  onSignOut: () => void;
  killSwitchActive: boolean;
  mobileOpen: boolean;
  onCloseMobile: () => void;
}

export const Sidebar: React.FC<SidebarProps> = ({
  active,
  onSelect,
  accountMode,
  onAccountModeChange,
  user,
  onSignOut,
  killSwitchActive,
  mobileOpen,
  onCloseMobile,
}) => {
  return (
    <>
      {mobileOpen && (
        <div
          className="fixed inset-0 z-30 bg-black/60 lg:hidden"
          onClick={onCloseMobile}
        />
      )}
      <aside
        aria-label="Primary Navigation"
        className={`fixed inset-y-0 left-0 z-40 flex w-64 flex-col border-r border-slate-800/90 bg-[#080f20] transition-transform lg:static lg:translate-x-0 ${
          mobileOpen ? 'translate-x-0' : '-translate-x-full'
        }`}
      >
        <div className="flex items-center gap-3 border-b border-slate-800/80 px-5 py-4">
          <div className="flex h-9 w-9 items-center justify-center rounded-xl bg-gradient-to-br from-cyan-400 to-blue-600">
            <TrendingUp className="h-5 w-5 text-slate-950" />
          </div>
          <div>
            <p className="text-sm font-bold text-white">TradePilot AI</p>
            <p className="text-[10px] uppercase tracking-widest text-cyan-400">Quant Platform</p>
          </div>
        </div>

        <div className="border-b border-slate-800/80 px-4 py-3">
          <label htmlFor="account-mode-select" className="mb-1 block text-[10px] font-semibold uppercase tracking-wider text-slate-400">
            Execution Environment
          </label>
          <select
            id="account-mode-select"
            value={accountMode}
            onChange={(e) => onAccountModeChange(e.target.value as AccountMode)}
            className="w-full rounded-lg border border-slate-700 bg-slate-950 px-2.5 py-2 text-xs font-semibold text-cyan-300"
          >
            <option value="paper">Paper Trading (Default)</option>
            <option value="spot_testnet">Binance Spot Testnet</option>
            <option value="futures_testnet">USD-M Futures Testnet</option>
          </select>
          {killSwitchActive && (
            <div className="mt-2 rounded-md border border-rose-500/40 bg-rose-500/15 px-2.5 py-1 text-[11px] font-semibold text-rose-300">
              KILL SWITCH ACTIVE
            </div>
          )}
        </div>

        <nav className="flex-1 overflow-y-auto px-3 py-3 space-y-1">
          {NAV_ITEMS.map((item) => {
            const Icon = item.icon;
            const isActive = active === item.id;
            return (
              <button
                key={item.id}
                type="button"
                onClick={() => {
                  onSelect(item.id);
                  onCloseMobile();
                }}
                aria-current={isActive ? 'page' : undefined}
                className={`flex w-full items-center gap-3 rounded-xl px-3 py-2.5 text-left text-xs font-medium transition ${
                  isActive
                    ? 'bg-cyan-500/15 text-cyan-300 border border-cyan-500/30'
                    : 'text-slate-300 hover:bg-slate-800/60 hover:text-white border border-transparent'
                }`}
              >
                <Icon className={`h-4 w-4 shrink-0 ${isActive ? 'text-cyan-400' : 'text-slate-400'}`} />
                <span>{item.label}</span>
              </button>
            );
          })}
        </nav>

        <div className="border-t border-slate-800/80 p-4">
          <div className="mb-3">
            <p className="truncate text-xs font-semibold text-white">{user.full_name}</p>
            <p className="truncate text-[11px] text-slate-400">{user.email}</p>
          </div>
          <button
            type="button"
            onClick={onSignOut}
            className="flex w-full items-center justify-center gap-2 rounded-lg border border-slate-700 bg-slate-900/70 py-2 text-xs font-medium text-slate-300 transition hover:border-rose-500/50 hover:text-rose-300"
          >
            <LogOut className="h-3.5 w-3.5" />
            Sign Out
          </button>
        </div>
      </aside>
    </>
  );
};
