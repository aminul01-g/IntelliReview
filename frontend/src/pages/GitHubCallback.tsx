import React, { useEffect, useRef, useState } from 'react';
import { useNavigate, useSearchParams } from 'react-router-dom';
import { useAuth } from '../contexts/AuthContext';

/** Landing page for GitHub's OAuth redirect: exchanges the code for a session. */
const GitHubCallback: React.FC = () => {
  const [searchParams] = useSearchParams();
  const { githubLogin } = useAuth();
  const navigate = useNavigate();
  const [error, setError] = useState<string | null>(null);
  const started = useRef(false);

  useEffect(() => {
    if (started.current) return;
    started.current = true;

    const code = searchParams.get('code');
    const state = searchParams.get('state');
    const expected = sessionStorage.getItem('github_oauth_state');

    if (!code) {
      setError('GitHub did not return an authorization code.');
      return;
    }
    if (!expected || state !== expected) {
      setError('GitHub sign-in failed state verification. Please try again from the login page.');
      return;
    }
    sessionStorage.removeItem('github_oauth_state');

    githubLogin(code)
      .then(() => navigate('/dashboard', { replace: true }))
      .catch(() => setError('GitHub sign-in failed. The authorization code may have expired — please try again.'));
  }, [searchParams, githubLogin, navigate]);

  return (
    <div className="min-h-screen flex items-center justify-center bg-slate-50 dark:bg-slate-950 p-6">
      <div className="w-full max-w-sm glass p-8 rounded-2xl border border-slate-200 dark:border-slate-800 text-center">
        {error ? (
          <>
            <p className="text-sm font-semibold text-rose-600 dark:text-rose-400 mb-4">{error}</p>
            <button
              onClick={() => navigate('/login', { replace: true })}
              className="px-4 py-2 rounded-lg bg-primary text-white text-sm font-semibold"
            >
              Back to login
            </button>
          </>
        ) : (
          <p className="text-sm text-slate-500 dark:text-slate-400">Completing GitHub sign-in…</p>
        )}
      </div>
    </div>
  );
};

export default GitHubCallback;
