import React, { useEffect, useState } from 'react';
import { Menu } from 'lucide-react';
import { apiFetch, getStoredToken, setStoredToken } from './api/client';
import { Sidebar } from './components/Sidebar';
import { WelcomeAuth } from './components/WelcomeAuth';
import { AccountMode, NavSection, User } from './types';
import { BacktestingView } from './views/BacktestView';
import {
  NotificationsView,
  SettingsView,
  TradeJournalView,
} from './views/JournalNotificationsSettingsViews';
import { LiveMarketsView, TradingTerminalView } from './views/MarketsAndTerminalView';
import { OverviewView } from './views/OverviewView';
import {
  OpenPositionsView,
  OrderHistoryView,
  PortfolioView,
} from './views/PortfolioViews';
import { AnalyticsView, RiskManagementView } from './views/RiskAndAnalyticsViews';
import { AISignalsView, StrategiesView } from './views/SignalsAndStrategiesView';

export function App() {
  const [user, setUser] = useState<User | null>(null);
  const [checkingAuth, setCheckingAuth] = useState(true);
  const [defaultMode, setDefaultMode] = useState<string>('paper');
  const [activeNav, setActiveNav] = useState<NavSection>('overview');
  const [accountMode, setAccountMode] = useState<AccountMode>('paper');
  const [killSwitchActive, setKillSwitchActive] = useState(false);
  const [mobileOpen, setMobileOpen] = useState(false);

  useEffect(() => {
    apiFetch<{ default_mode: string }>('/api/health')
      .then((h) => setDefaultMode(h.default_mode || 'paper'))
      .catch(() => {});

    const token = getStoredToken();
    if (!token) {
      setCheckingAuth(false);
      return;
    }
    apiFetch<{ user: User }>('/api/auth/me')
      .then((res) => setUser(res.user))
      .catch(() => setStoredToken(null))
      .finally(() => setCheckingAuth(false));
  }, []);

  const handleSignOut = () => {
    setStoredToken(null);
    setUser(null);
    setActiveNav('overview');
  };

  if (checkingAuth) {
    return (
      <div className="flex min-h-screen items-center justify-center bg-[#060b18] text-sm text-slate-400">
        Initializing TradePilot AI...
      </div>
    );
  }

  if (!user) {
    return <WelcomeAuth defaultMode={defaultMode} onAuthenticated={(u) => setUser(u)} />;
  }

  const renderView = () => {
    switch (activeNav) {
      case 'overview':
        return <OverviewView accountMode={accountMode} />;
      case 'markets':
        return <LiveMarketsView />;
      case 'terminal':
        return <TradingTerminalView accountMode={accountMode} />;
      case 'ai-signals':
        return <AISignalsView />;
      case 'strategies':
        return <StrategiesView />;
      case 'backtesting':
        return <BacktestingView />;
      case 'portfolio':
        return <PortfolioView accountMode={accountMode} />;
      case 'positions':
        return <OpenPositionsView accountMode={accountMode} />;
      case 'orders':
        return <OrderHistoryView accountMode={accountMode} />;
      case 'risk':
        return <RiskManagementView onKillSwitchChange={setKillSwitchActive} />;
      case 'analytics':
        return <AnalyticsView accountMode={accountMode} />;
      case 'journal':
        return <TradeJournalView />;
      case 'notifications':
        return <NotificationsView />;
      case 'settings':
        return <SettingsView />;
      default:
        return <OverviewView accountMode={accountMode} />;
    }
  };

  return (
    <div className="flex min-h-screen bg-[#060b18] text-slate-100">
      <Sidebar
        active={activeNav}
        onSelect={setActiveNav}
        accountMode={accountMode}
        onAccountModeChange={setAccountMode}
        user={user}
        onSignOut={handleSignOut}
        killSwitchActive={killSwitchActive}
        mobileOpen={mobileOpen}
        onCloseMobile={() => setMobileOpen(false)}
      />

      <div className="flex flex-1 flex-col min-w-0">
        <header className="flex items-center justify-between border-b border-slate-800/80 bg-[#080f20]/80 px-4 py-3 lg:hidden">
          <button
            type="button"
            aria-label="Open navigation menu"
            onClick={() => setMobileOpen(true)}
            className="rounded-lg border border-slate-700 p-2 text-slate-200"
          >
            <Menu className="h-4 w-4" />
          </button>
          <span className="text-sm font-bold text-white">TradePilot AI</span>
          <span className="rounded bg-cyan-500/15 px-2 py-0.5 text-[10px] font-semibold text-cyan-300 uppercase">
            {accountMode}
          </span>
        </header>

        <main className="flex-1 overflow-y-auto p-5 lg:p-8">{renderView()}</main>
      </div>
    </div>
  );
}

export default App;
