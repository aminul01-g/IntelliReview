import React, { useState } from 'react';
import { useNavigate, Link, useLocation } from 'react-router-dom';
import { useAuth } from '../contexts/AuthContext';
import { ShieldCheck, Mail, Lock, ArrowRight, Github } from 'lucide-react';

const Login: React.FC = () => {
  const { login } = useAuth();
  const navigate = useNavigate();
  const location = useLocation();
  const [email, setEmail] = useState('');
  const [password, setPassword] = useState('');
  const [error, setError] = useState<string | null>(null);
  const [isLoading, setIsLoading] = useState(false);

  const from = (location.state as any)?.from?.pathname || '/dashboard';

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setError(null);
    setIsLoading(true);

    try {
      await login(email, password);
      navigate(from, { replace: true });
    } catch (err: any) {
      setError(err.response?.data?.detail || 'Invalid email or password. Please try again.');
    } finally {
      setIsLoading(false);
    }
  };

  // Real GitHub OAuth: redirect to GitHub's authorize URL with a random
  // state nonce (verified on callback). Only offered when a client id is
  // configured at build time — otherwise the button says so honestly
  // instead of fabricating an authorization code.
  const githubClientId = import.meta.env.VITE_GITHUB_CLIENT_ID as string | undefined;

  const handleGitHubLogin = () => {
    if (!githubClientId) return;
    const state = Math.random().toString(36).substring(2) + Date.now().toString(36);
    sessionStorage.setItem('github_oauth_state', state);
    const params = new URLSearchParams({
      client_id: githubClientId,
      redirect_uri: `${window.location.origin}/auth/github/callback`,
      state,
      scope: 'user:email',
    });
    window.location.href = `https://github.com/login/oauth/authorize?${params.toString()}`;
  };

  return (
    <div className="min-h-screen flex items-center justify-center bg-slate-50 dark:bg-slate-950 p-6 relative overflow-hidden transition-colors duration-300">
      {/* Background gradients */}
      <div className="absolute top-[-20%] left-[-10%] w-[50%] h-[50%] rounded-full bg-purple-600/10 blur-[120px] dark:bg-purple-600/5"></div>
      <div className="absolute bottom-[-20%] right-[-10%] w-[50%] h-[50%] rounded-full bg-indigo-600/10 blur-[120px] dark:bg-indigo-600/5"></div>

      <div className="w-full max-w-md glass p-8 rounded-2xl border border-slate-200/50 dark:border-slate-800/40 shadow-xl dark:shadow-purple-950/5 relative z-10 flex flex-col items-center">
        {/* Brand logo */}
        <div className="h-12 w-12 rounded-xl bg-gradient-to-tr from-purple-600 to-indigo-600 flex items-center justify-center shadow-lg shadow-purple-500/30 mb-4 animate-bounce">
          <ShieldCheck className="text-white" size={24} />
        </div>
        <h2 className="text-2xl font-bold bg-gradient-to-r from-slate-900 to-slate-700 dark:from-white dark:to-slate-300 bg-clip-text text-transparent mb-1 text-center">
          Welcome back
        </h2>
        <p className="text-sm text-slate-500 dark:text-slate-400 mb-6 text-center">
          Securely sign in to your IntelliReview account
        </p>

        {error && (
          <div className="w-full mb-4 p-3.5 rounded-xl border border-rose-200/50 dark:border-rose-900/50 bg-rose-500/10 dark:bg-rose-950/20 text-rose-600 dark:text-rose-450 text-xs font-semibold">
            {error}
          </div>
        )}

        <form onSubmit={handleSubmit} className="w-full space-y-4">
          <div className="space-y-1">
            <label className="text-xs font-semibold text-slate-500 dark:text-slate-400">Email Address</label>
            <div className="relative">
              <Mail className="absolute left-3 top-1/2 -translate-y-1/2 text-slate-400" size={16} />
              <input
                type="email"
                autoComplete="username"
                required
                value={email}
                onChange={(e) => setEmail(e.target.value)}
                placeholder="dev@example.com"
                className="w-full pl-10 pr-4 py-2.5 rounded-xl border border-slate-200 dark:border-slate-800 bg-white/50 dark:bg-slate-900/50 focus:border-primary focus:ring-1 focus:ring-primary outline-none transition-all text-sm"
              />
            </div>
          </div>

          <div className="space-y-1">
            <div className="flex justify-between items-center">
              <label htmlFor="login-password" className="text-xs font-semibold text-slate-500 dark:text-slate-400">Password</label>
              <span title="Password reset is not available yet — contact your administrator" className="text-xs font-semibold text-slate-400 cursor-not-allowed">Forgot password?</span>
            </div>
            <div className="relative">
              <Lock className="absolute left-3 top-1/2 -translate-y-1/2 text-slate-400" size={16} />
              <input
                id="login-password"
                type="password"
                autoComplete="current-password"
                required
                value={password}
                onChange={(e) => setPassword(e.target.value)}
                placeholder="••••••••"
                className="w-full pl-10 pr-4 py-2.5 rounded-xl border border-slate-200 dark:border-slate-800 bg-white/50 dark:bg-slate-900/50 focus:border-primary focus:ring-1 focus:ring-primary outline-none transition-all text-sm"
              />
            </div>
          </div>

          <button
            type="submit"
            disabled={isLoading}
            className="w-full py-2.5 bg-primary hover:bg-primary/95 text-white font-semibold rounded-xl shadow-lg shadow-primary/20 hover:shadow-primary/35 flex items-center justify-center gap-2 transition-all disabled:opacity-50 text-sm"
          >
            {isLoading ? 'Signing in...' : 'Sign In'}
            <ArrowRight size={16} />
          </button>
        </form>

        <div className="relative flex items-center justify-center w-full my-6">
          <div className="absolute inset-0 flex items-center">
            <div className="w-full border-t border-slate-200 dark:border-slate-800"></div>
          </div>
          <span className="relative px-3 bg-slate-50 dark:bg-slate-950 text-xs font-medium text-slate-400">
            or connect with
          </span>
        </div>

        <button
          onClick={handleGitHubLogin}
          disabled={isLoading || !githubClientId}
          title={githubClientId ? 'Sign in with GitHub' : 'GitHub sign-in is not configured (set VITE_GITHUB_CLIENT_ID)'}
          className="w-full py-2.5 border border-slate-200 dark:border-slate-800 hover:bg-slate-100 dark:hover:bg-slate-900 text-slate-700 dark:text-slate-300 font-semibold rounded-xl flex items-center justify-center gap-2 transition-all text-sm disabled:opacity-50 disabled:cursor-not-allowed"
        >
          <Github size={16} />
          {githubClientId ? 'GitHub Account' : 'GitHub sign-in not configured'}
        </button>

        <p className="text-xs text-slate-500 dark:text-slate-400 mt-6 text-center">
          New to IntelliReview?{' '}
          <Link to="/register" className="font-semibold text-primary hover:underline">
            Create an account
          </Link>
        </p>
      </div>
    </div>
  );
};

export default Login;
