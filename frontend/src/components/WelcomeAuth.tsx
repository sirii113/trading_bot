import React, { useState } from 'react';
import {
  Activity,
  ArrowLeft,
  ArrowRight,
  Cpu,
  Eye,
  EyeOff,
  Lock,
  ShieldCheck,
  TrendingUp,
} from 'lucide-react';
import { apiFetch, setStoredToken } from '../api/client';
import { User } from '../types';

interface WelcomeAuthProps {
  defaultMode: string;
  onAuthenticated: (user: User) => void;
}

type AuthPanelMode = 'welcome' | 'signin' | 'register' | 'forgot';

export const WelcomeAuth: React.FC<WelcomeAuthProps> = ({
  defaultMode,
  onAuthenticated,
}) => {
  const [panel, setPanel] = useState<AuthPanelMode>('welcome');
  const [email, setEmail] = useState('');
  const [fullName, setFullName] = useState('');
  const [password, setPassword] = useState('');
  const [showPassword, setShowPassword] = useState(false);
  const [resetToken, setResetToken] = useState('');
  const [generatedToken, setGeneratedToken] = useState<string | null>(null);
  const [newPassword, setNewPassword] = useState('');
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [statusMsg, setStatusMsg] = useState<string | null>(null);

  const openPanel = (next: AuthPanelMode) => {
    setError(null);
    setStatusMsg(null);
    setPanel(next);
  };

  const handleSignIn = async (e: React.FormEvent) => {
    e.preventDefault();
    setError(null);
    if (!email.includes('@') || password.length < 1) {
      setError('Please enter a valid email and password.');
      return;
    }
    setLoading(true);
    try {
      const res = await apiFetch<{ access_token: string; user: User }>('/api/auth/login', {
        method: 'POST',
        body: JSON.stringify({ email, password }),
      });
      setStoredToken(res.access_token);
      onAuthenticated(res.user);
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Sign in failed.');
    } finally {
      setLoading(false);
    }
  };

  const handleRegister = async (e: React.FormEvent) => {
    e.preventDefault();
    setError(null);
    if (fullName.trim().length < 2) {
      setError('Full name must be at least 2 characters.');
      return;
    }
    if (!email.includes('@')) {
      setError('Please enter a valid email address.');
      return;
    }
    if (password.length < 8) {
      setError('Password must be at least 8 characters.');
      return;
    }
    setLoading(true);
    try {
      const res = await apiFetch<{ access_token: string; user: User }>('/api/auth/register', {
        method: 'POST',
        body: JSON.stringify({ email, full_name: fullName, password }),
      });
      setStoredToken(res.access_token);
      onAuthenticated(res.user);
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Registration failed.');
    } finally {
      setLoading(false);
    }
  };

  const handleRequestReset = async (e: React.FormEvent) => {
    e.preventDefault();
    setError(null);
    setStatusMsg(null);
    if (!email.includes('@')) {
      setError('Please enter your account email.');
      return;
    }
    setLoading(true);
    try {
      const res = await apiFetch<{ message: string; reset_token: string | null }>(
        '/api/auth/forgot-password',
        {
          method: 'POST',
          body: JSON.stringify({ email }),
        }
      );
      setStatusMsg(res.message);
      if (res.reset_token) {
        setGeneratedToken(res.reset_token);
        setResetToken(res.reset_token);
      }
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Reset request failed.');
    } finally {
      setLoading(false);
    }
  };

  const handleConfirmReset = async (e: React.FormEvent) => {
    e.preventDefault();
    setError(null);
    if (newPassword.length < 8) {
      setError('New password must be at least 8 characters.');
      return;
    }
    setLoading(true);
    try {
      const res = await apiFetch<{ message: string }>('/api/auth/reset-password', {
        method: 'POST',
        body: JSON.stringify({
          email,
          reset_token: resetToken,
          new_password: newPassword,
        }),
      });
      setStatusMsg(res.message);
      setGeneratedToken(null);
      setPanel('signin');
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Password reset failed.');
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className="relative min-h-screen overflow-hidden bg-[#060b18] text-slate-100 flex flex-col">
      {/* Animated financial background */}
      <div className="pointer-events-none absolute inset-0 overflow-hidden">
        <div
          className="animate-pulse-grid absolute inset-0"
          style={{
            backgroundImage:
              'linear-gradient(to right, rgba(34,211,238,0.08) 1px, transparent 1px), linear-gradient(to bottom, rgba(34,211,238,0.08) 1px, transparent 1px)',
            backgroundSize: '48px 48px',
          }}
        />
        <div className="absolute -top-40 -left-40 h-96 w-96 rounded-full bg-cyan-500/15 blur-3xl" />
        <div className="absolute -bottom-40 -right-20 h-[28rem] w-[28rem] rounded-full bg-indigo-600/20 blur-3xl" />
        {/* Subtle animated market SVG wave */}
        <svg
          viewBox="0 0 1440 360"
          className="absolute bottom-0 left-0 w-full opacity-20"
          preserveAspectRatio="none"
        >
          <path
            d="M0,260 L120,230 L240,250 L360,180 L480,205 L600,130 L720,165 L840,95 L960,140 L1080,85 L1200,115 L1320,55 L1440,75 L1440,360 L0,360 Z"
            fill="url(#heroWave)"
          />
          <path
            d="M0,260 L120,230 L240,250 L360,180 L480,205 L600,130 L720,165 L840,95 L960,140 L1080,85 L1200,115 L1320,55 L1440,75"
            fill="none"
            stroke="#22d3ee"
            strokeWidth="2.5"
          />
          <defs>
            <linearGradient id="heroWave" x1="0" y1="0" x2="0" y2="1">
              <stop offset="0%" stopColor="#22d3ee" stopOpacity="0.45" />
              <stop offset="100%" stopColor="#060b18" stopOpacity="0" />
            </linearGradient>
          </defs>
        </svg>
      </div>

      {/* Top Bar */}
      <header className="relative z-10 mx-auto flex w-full max-w-7xl items-center justify-between px-6 py-5">
        <div className="flex items-center gap-3">
          <div className="flex h-10 w-10 items-center justify-center rounded-xl bg-gradient-to-br from-cyan-400 to-blue-600 shadow-lg shadow-cyan-500/20">
            <TrendingUp className="h-5 w-5 text-slate-950" />
          </div>
          <div>
            <span className="text-lg font-bold tracking-tight text-white">TradePilot AI</span>
            <p className="text-[11px] uppercase tracking-widest text-cyan-400/90">
              Quant & Risk Platform
            </p>
          </div>
        </div>

        <div className="flex items-center gap-3">
          <span className="inline-flex items-center gap-2 rounded-full border border-emerald-500/30 bg-emerald-500/10 px-3.5 py-1.5 text-xs font-medium text-emerald-300">
            <span className="h-2 w-2 rounded-full bg-emerald-400 animate-pulse" />
            {defaultMode.toUpperCase()} / TESTNET SAFE MODE
          </span>
          {panel === 'welcome' && (
            <button
              type="button"
              onClick={() => openPanel('signin')}
              className="hidden sm:inline-flex items-center rounded-lg border border-slate-700 bg-slate-900/70 px-4 py-2 text-sm font-medium text-slate-200 transition hover:border-cyan-400/60 hover:text-white"
            >
              Sign In
            </button>
          )}
        </div>
      </header>

      {/* Main Content */}
      <main className="relative z-10 mx-auto flex w-full max-w-7xl flex-1 items-center px-6 py-8">
        {panel === 'welcome' ? (
          <div className="grid w-full grid-cols-1 items-center gap-12 lg:grid-cols-12">
            <div className="lg:col-span-7 space-y-6">
              <div className="inline-flex items-center gap-2 rounded-full border border-cyan-500/30 bg-cyan-500/10 px-3 py-1 text-xs font-semibold text-cyan-300">
                <Cpu className="h-3.5 w-3.5" />
                Algorithmic Execution • Chronological ML • Pre-Trade Risk Engine
              </div>

              <h1 className="text-4xl font-extrabold tracking-tight text-white sm:text-6xl leading-[1.08]">
                TRADE SMARTER.{' '}
                <span className="bg-gradient-to-r from-cyan-300 via-sky-400 to-indigo-400 bg-clip-text text-transparent">
                  ANALYZE DEEPER.
                </span>
              </h1>

              <p className="max-w-2xl text-lg text-slate-300 leading-relaxed">
                AI-powered algorithmic trading, intelligent strategy research and advanced risk analytics.
              </p>

              <div className="flex flex-wrap items-center gap-4 pt-2">
                <button
                  type="button"
                  onClick={() => openPanel('register')}
                  className="inline-flex min-h-12 items-center gap-2 rounded-xl bg-gradient-to-r from-cyan-400 to-blue-500 px-7 py-3.5 text-sm font-bold tracking-wide text-slate-950 shadow-lg shadow-cyan-500/25 transition hover:brightness-110"
                >
                  GET STARTED
                  <ArrowRight className="h-4 w-4" />
                </button>
                <button
                  type="button"
                  onClick={() => openPanel('signin')}
                  className="inline-flex min-h-12 items-center gap-2 rounded-xl border border-slate-700 bg-slate-900/80 px-7 py-3.5 text-sm font-semibold tracking-wide text-slate-100 transition hover:border-cyan-400/60 hover:bg-slate-800"
                >
                  SIGN IN
                </button>
              </div>

              <div className="grid grid-cols-1 gap-4 pt-6 sm:grid-cols-3">
                <div className="rounded-xl border border-slate-800/90 bg-slate-900/50 p-4 backdrop-blur">
                  <Activity className="mb-2 h-5 w-5 text-cyan-400" />
                  <h2 className="text-sm font-semibold text-white">Spot & Futures Isolated</h2>
                  <p className="mt-1 text-xs text-slate-400">
                    Strict Spot Testnet vs USD-M Futures Testnet routing with Paper Trading default.
                  </p>
                </div>
                <div className="rounded-xl border border-slate-800/90 bg-slate-900/50 p-4 backdrop-blur">
                  <ShieldCheck className="mb-2 h-5 w-5 text-emerald-400" />
                  <h2 className="text-sm font-semibold text-white">Backend Risk Guard</h2>
                  <p className="mt-1 text-xs text-slate-400">
                    Drawdown limits, daily loss caps, position sizing, and emergency kill switch.
                  </p>
                </div>
                <div className="rounded-xl border border-slate-800/90 bg-slate-900/50 p-4 backdrop-blur">
                  <Lock className="mb-2 h-5 w-5 text-indigo-400" />
                  <h2 className="text-sm font-semibold text-white">Zero Look-Ahead ML</h2>
                  <p className="mt-1 text-xs text-slate-400">
                    Chronological Scikit-learn evaluation & walk-forward historical simulation.
                  </p>
                </div>
              </div>
            </div>

            {/* Right visual card */}
            <div className="lg:col-span-5">
              <div className="animate-float-slow rounded-2xl border border-slate-800 bg-[#0b1327]/90 p-6 shadow-2xl shadow-cyan-950/40 backdrop-blur-xl">
                <div className="flex items-center justify-between border-b border-slate-800 pb-4">
                  <div>
                    <p className="text-xs font-medium uppercase tracking-wider text-slate-400">
                      Execution Architecture
                    </p>
                    <p className="text-base font-bold text-white">Risk-Validated Quant Pipeline</p>
                  </div>
                  <span className="rounded-lg bg-cyan-500/15 px-2.5 py-1 text-xs font-semibold text-cyan-300">
                    v2.0
                  </span>
                </div>

                {/* Financial visualization SVG */}
                <div className="my-5 rounded-xl border border-slate-800/80 bg-[#060b18] p-4">
                  <svg viewBox="0 0 360 150" className="w-full">
                    {[20, 55, 90, 125].map((y) => (
                      <line key={y} x1="0" y1={y} x2="360" y2={y} stroke="#1e293b" strokeDasharray="3 3" />
                    ))}
                    {[
                      { x: 25, o: 105, c: 90, h: 82, l: 112 },
                      { x: 55, o: 90, c: 98, h: 84, l: 104 },
                      { x: 85, o: 98, c: 76, h: 70, l: 102 },
                      { x: 115, o: 76, c: 64, h: 58, l: 82 },
                      { x: 145, o: 64, c: 74, h: 60, l: 80 },
                      { x: 175, o: 74, c: 52, h: 46, l: 78 },
                      { x: 205, o: 52, c: 44, h: 38, l: 58 },
                      { x: 235, o: 44, c: 55, h: 40, l: 62 },
                      { x: 265, o: 55, c: 34, h: 28, l: 60 },
                      { x: 295, o: 34, c: 24, h: 18, l: 42 },
                      { x: 325, o: 24, c: 30, h: 20, l: 38 },
                    ].map((bar) => {
                      const up = bar.c < bar.o;
                      const col = up ? '#10b981' : '#f43f5e';
                      const top = Math.min(bar.o, bar.c);
                      const h = Math.max(4, Math.abs(bar.o - bar.c));
                      return (
                        <g key={bar.x}>
                          <line x1={bar.x} y1={bar.h} x2={bar.x} y2={bar.l} stroke={col} strokeWidth="2" />
                          <rect x={bar.x - 6} y={top} width="12" height={h} fill={col} rx="2" />
                        </g>
                      );
                    })}
                    <path
                      d="M25,102 Q115,78 175,60 T325,26"
                      fill="none"
                      stroke="#22d3ee"
                      strokeWidth="2"
                      strokeDasharray="4 2"
                    />
                  </svg>
                </div>

                <div className="space-y-2.5 text-xs">
                  <div className="flex items-center justify-between rounded-lg bg-slate-900/80 px-3 py-2">
                    <span className="text-slate-400">Default Execution Mode</span>
                    <span className="font-semibold text-emerald-400">Paper Trading (Protected)</span>
                  </div>
                  <div className="flex items-center justify-between rounded-lg bg-slate-900/80 px-3 py-2">
                    <span className="text-slate-400">Market Data Source</span>
                    <span className="font-semibold text-cyan-300">Live Binance REST Feed</span>
                  </div>
                  <div className="flex items-center justify-between rounded-lg bg-slate-900/80 px-3 py-2">
                    <span className="text-slate-400">Strategies & ML Models</span>
                    <span className="font-semibold text-slate-200">7 Quant + 3 Scikit-learn</span>
                  </div>
                </div>
              </div>
            </div>
          </div>
        ) : (
          <div className="mx-auto w-full max-w-md rounded-2xl border border-slate-800 bg-[#0b1327]/95 p-7 shadow-2xl backdrop-blur-xl">
            <button
              type="button"
              onClick={() => openPanel('welcome')}
              className="mb-5 inline-flex items-center gap-1.5 text-xs font-medium text-slate-400 transition hover:text-cyan-300"
            >
              <ArrowLeft className="h-3.5 w-3.5" />
              Back to Welcome
            </button>

            <div className="mb-5 flex gap-2 rounded-xl bg-slate-900/90 p-1">
              <button
                type="button"
                onClick={() => openPanel('signin')}
                className={`flex-1 rounded-lg py-2 text-xs font-semibold transition ${
                  panel === 'signin' ? 'bg-cyan-500 text-slate-950' : 'text-slate-300 hover:text-white'
                }`}
              >
                Sign In
              </button>
              <button
                type="button"
                onClick={() => openPanel('register')}
                className={`flex-1 rounded-lg py-2 text-xs font-semibold transition ${
                  panel === 'register' ? 'bg-cyan-500 text-slate-950' : 'text-slate-300 hover:text-white'
                }`}
              >
                Register
              </button>
              <button
                type="button"
                onClick={() => openPanel('forgot')}
                className={`flex-1 rounded-lg py-2 text-xs font-semibold transition ${
                  panel === 'forgot' ? 'bg-cyan-500 text-slate-950' : 'text-slate-300 hover:text-white'
                }`}
              >
                Reset
              </button>
            </div>

            {error && (
              <div
                role="alert"
                aria-live="polite"
                className="mb-4 rounded-lg border border-rose-500/40 bg-rose-500/10 px-3.5 py-2.5 text-xs text-rose-300"
              >
                {error}
              </div>
            )}

            {statusMsg && (
              <div
                role="status"
                aria-live="polite"
                className="mb-4 rounded-lg border border-emerald-500/40 bg-emerald-500/10 px-3.5 py-2.5 text-xs text-emerald-300"
              >
                {statusMsg}
                {generatedToken && (
                  <p className="mt-1 font-mono text-[11px] break-all text-cyan-200">
                    Token: {generatedToken}
                  </p>
                )}
              </div>
            )}

            {panel === 'signin' && (
              <form onSubmit={handleSignIn} className="space-y-4" noValidate>
                <h2 className="text-xl font-bold text-white">Sign in to TradePilot AI</h2>
                <div>
                  <label htmlFor="signin-email" className="mb-1.5 block text-xs font-medium text-slate-300">
                    Email address
                  </label>
                  <input
                    id="signin-email"
                    name="email"
                    type="email"
                    autoComplete="username"
                    required
                    value={email}
                    onChange={(e) => setEmail(e.target.value)}
                    className="w-full min-h-11 rounded-xl border border-slate-700 bg-slate-950/80 px-3.5 text-sm text-white placeholder-slate-500"
                    placeholder="trader@example.com"
                  />
                </div>
                <div>
                  <label htmlFor="signin-password" className="mb-1.5 block text-xs font-medium text-slate-300">
                    Password
                  </label>
                  <div className="relative">
                    <input
                      id="signin-password"
                      name="password"
                      type={showPassword ? 'text' : 'password'}
                      autoComplete="current-password"
                      required
                      value={password}
                      onChange={(e) => setPassword(e.target.value)}
                      className="w-full min-h-11 rounded-xl border border-slate-700 bg-slate-950/80 px-3.5 pr-11 text-sm text-white placeholder-slate-500"
                      placeholder="Enter your password"
                    />
                    <button
                      type="button"
                      aria-pressed={showPassword}
                      aria-label={showPassword ? 'Hide password' : 'Show password'}
                      onClick={() => setShowPassword((v) => !v)}
                      className="absolute right-2.5 top-1/2 -translate-y-1/2 rounded-lg p-1.5 text-slate-400 hover:text-white"
                    >
                      {showPassword ? <EyeOff className="h-4 w-4" /> : <Eye className="h-4 w-4" />}
                    </button>
                  </div>
                </div>
                <button
                  type="submit"
                  disabled={loading}
                  className="w-full min-h-11 rounded-xl bg-gradient-to-r from-cyan-400 to-blue-500 py-2.5 text-sm font-bold text-slate-950 transition hover:brightness-110 disabled:opacity-60"
                >
                  {loading ? 'Signing in...' : 'Sign In'}
                </button>
              </form>
            )}

            {panel === 'register' && (
              <form onSubmit={handleRegister} className="space-y-4" noValidate>
                <h2 className="text-xl font-bold text-white">Create your trader account</h2>
                <div>
                  <label htmlFor="reg-name" className="mb-1.5 block text-xs font-medium text-slate-300">
                    Full name
                  </label>
                  <input
                    id="reg-name"
                    name="full_name"
                    type="text"
                    autoComplete="name"
                    required
                    value={fullName}
                    onChange={(e) => setFullName(e.target.value)}
                    className="w-full min-h-11 rounded-xl border border-slate-700 bg-slate-950/80 px-3.5 text-sm text-white"
                    placeholder="Alex Morgan"
                  />
                </div>
                <div>
                  <label htmlFor="reg-email" className="mb-1.5 block text-xs font-medium text-slate-300">
                    Email address
                  </label>
                  <input
                    id="reg-email"
                    name="email"
                    type="email"
                    autoComplete="username"
                    required
                    value={email}
                    onChange={(e) => setEmail(e.target.value)}
                    className="w-full min-h-11 rounded-xl border border-slate-700 bg-slate-950/80 px-3.5 text-sm text-white"
                    placeholder="trader@example.com"
                  />
                </div>
                <div>
                  <label htmlFor="reg-password" className="mb-1.5 block text-xs font-medium text-slate-300">
                    Password (min 8 characters)
                  </label>
                  <div className="relative">
                    <input
                      id="reg-password"
                      name="password"
                      type={showPassword ? 'text' : 'password'}
                      autoComplete="new-password"
                      minLength={8}
                      required
                      value={password}
                      onChange={(e) => setPassword(e.target.value)}
                      className="w-full min-h-11 rounded-xl border border-slate-700 bg-slate-950/80 px-3.5 pr-11 text-sm text-white"
                      placeholder="At least 8 characters"
                    />
                    <button
                      type="button"
                      aria-pressed={showPassword}
                      aria-label={showPassword ? 'Hide password' : 'Show password'}
                      onClick={() => setShowPassword((v) => !v)}
                      className="absolute right-2.5 top-1/2 -translate-y-1/2 rounded-lg p-1.5 text-slate-400 hover:text-white"
                    >
                      {showPassword ? <EyeOff className="h-4 w-4" /> : <Eye className="h-4 w-4" />}
                    </button>
                  </div>
                </div>
                <button
                  type="submit"
                  disabled={loading}
                  className="w-full min-h-11 rounded-xl bg-gradient-to-r from-cyan-400 to-blue-500 py-2.5 text-sm font-bold text-slate-950 transition hover:brightness-110 disabled:opacity-60"
                >
                  {loading ? 'Creating account...' : 'Create Account'}
                </button>
              </form>
            )}

            {panel === 'forgot' && (
              <div className="space-y-4">
                <h2 className="text-xl font-bold text-white">Reset Password</h2>
                <form onSubmit={handleRequestReset} className="space-y-3" noValidate>
                  <div>
                    <label htmlFor="reset-email" className="mb-1.5 block text-xs font-medium text-slate-300">
                      Account email
                    </label>
                    <input
                      id="reset-email"
                      type="email"
                      required
                      value={email}
                      onChange={(e) => setEmail(e.target.value)}
                      className="w-full min-h-11 rounded-xl border border-slate-700 bg-slate-950/80 px-3.5 text-sm text-white"
                      placeholder="trader@example.com"
                    />
                  </div>
                  <button
                    type="submit"
                    disabled={loading}
                    className="w-full min-h-10 rounded-xl border border-cyan-500/40 bg-cyan-500/15 py-2 text-xs font-semibold text-cyan-200 hover:bg-cyan-500/25"
                  >
                    {loading ? 'Generating token...' : 'Generate Reset Token'}
                  </button>
                </form>

                <form onSubmit={handleConfirmReset} className="space-y-3 border-t border-slate-800 pt-4" noValidate>
                  <div>
                    <label htmlFor="reset-token" className="mb-1.5 block text-xs font-medium text-slate-300">
                      Reset token
                    </label>
                    <input
                      id="reset-token"
                      type="text"
                      required
                      value={resetToken}
                      onChange={(e) => setResetToken(e.target.value)}
                      className="w-full min-h-11 rounded-xl border border-slate-700 bg-slate-950/80 px-3.5 text-sm font-mono text-white"
                      placeholder="Paste reset token"
                    />
                  </div>
                  <div>
                    <label htmlFor="reset-new-pw" className="mb-1.5 block text-xs font-medium text-slate-300">
                      New password (min 8 characters)
                    </label>
                    <input
                      id="reset-new-pw"
                      type={showPassword ? 'text' : 'password'}
                      minLength={8}
                      required
                      value={newPassword}
                      onChange={(e) => setNewPassword(e.target.value)}
                      className="w-full min-h-11 rounded-xl border border-slate-700 bg-slate-950/80 px-3.5 text-sm text-white"
                      placeholder="Enter new password"
                    />
                  </div>
                  <button
                    type="submit"
                    disabled={loading}
                    className="w-full min-h-11 rounded-xl bg-gradient-to-r from-cyan-400 to-blue-500 py-2.5 text-sm font-bold text-slate-950"
                  >
                    {loading ? 'Updating...' : 'Update Password'}
                  </button>
                </form>
              </div>
            )}
          </div>
        )}
      </main>
    </div>
  );
};
