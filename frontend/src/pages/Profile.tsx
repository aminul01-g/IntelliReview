import React, { useEffect, useState } from 'react';
import api from '../lib/api';
import { useAuth } from '../contexts/AuthContext';
import { 
  Key, 
  PlusCircle, 
  Trash2, 
  Lock, 
  Copy, 
  Check, 
  Terminal, 
  Code,
  ShieldAlert,
  ArrowRight
} from 'lucide-react';

interface ApiKey {
  id: number;
  name: string;
  prefix: string;
  created_at: string;
  api_key?: string; // only present on creation
}

const Profile: React.FC = () => {
  const { user } = useAuth();
  
  // API Keys state
  const [apiKeys, setApiKeys] = useState<ApiKey[]>([]);
  const [newKeyName, setNewKeyName] = useState('');
  const [copiedKey, setCopiedKey] = useState<string | null>(null);
  const [newlyCreatedKey, setNewlyCreatedKey] = useState<string | null>(null);
  
  // Password state
  const [oldPassword, setOldPassword] = useState('');
  const [newPassword, setNewPassword] = useState('');
  const [confirmPassword, setConfirmPassword] = useState('');
  
  const [isLoadingKeys, setIsLoadingKeys] = useState(true);
  const [keysError, setKeysError] = useState<string | null>(null);
  const [passwordMessage, setPasswordMessage] = useState<{ text: string; type: 'success' | 'error' } | null>(null);

  const fetchApiKeys = async () => {
    try {
      setIsLoadingKeys(true);
      const response = await api.get('/profile/api-keys');
      setApiKeys(response.data);
    } catch (err) {
      setKeysError('Failed to fetch API keys.');
    } finally {
      setIsLoadingKeys(false);
    }
  };

  useEffect(() => {
    fetchApiKeys();
  }, []);

  const handleCreateApiKey = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!newKeyName) return;
    setKeysError(null);
    setNewlyCreatedKey(null);
    try {
      const response = await api.post('/profile/api-keys', { name: newKeyName });
      setApiKeys([response.data, ...apiKeys]);
      setNewlyCreatedKey(response.data.api_key || null);
      setNewKeyName('');
    } catch (err: any) {
      setKeysError('Failed to generate new credentials token.');
    }
  };

  const handleRevokeApiKey = async (id: number) => {
    if (!window.confirm('Revoke this API credentials token? head-less request pipelines using it will fail.')) {
      return;
    }
    setKeysError(null);
    try {
      await api.delete(`/profile/api-keys/${id}`);
      setApiKeys(prev => prev.filter(k => k.id !== id));
    } catch (err) {
      setKeysError('Failed to revoke API key.');
    }
  };

  const handleCopy = (key: string) => {
    navigator.clipboard.writeText(key);
    setCopiedKey(key);
    setTimeout(() => setCopiedKey(null), 2000);
  };

  const handleChangePassword = async (e: React.FormEvent) => {
    e.preventDefault();
    setPasswordMessage(null);

    if (newPassword !== confirmPassword) {
      setPasswordMessage({ text: 'New passwords do not match.', type: 'error' });
      return;
    }

    try {
      await api.post('/profile/change-password', {
        old_password: oldPassword,
        new_password: newPassword
      });
      setPasswordMessage({ text: 'Password updated successfully!', type: 'success' });
      setOldPassword('');
      setNewPassword('');
      setConfirmPassword('');
    } catch (err: any) {
      setPasswordMessage({ 
        text: err.response?.data?.detail || 'Failed to change password. Old password may be incorrect.', 
        type: 'error' 
      });
    }
  };

  return (
    <div className="space-y-6">
      {/* Title Header */}
      <div>
        <h2 className="text-3xl font-extrabold tracking-tight bg-gradient-to-r from-slate-900 via-slate-800 to-slate-700 dark:from-white dark:via-slate-200 dark:to-slate-400 bg-clip-text text-transparent">
          Account Settings
        </h2>
        <p className="text-sm text-slate-500 dark:text-slate-400">
          Manage API authentication keys, secure credentials passwords, and integrate headless CLI quality gate hooks.
        </p>
      </div>

      <div className="grid grid-cols-1 lg:grid-cols-12 gap-6">
        {/* Left Column: API Keys Control */}
        <div className="lg:col-span-7 space-y-6">
          {/* CLI Keys creation */}
          <div className="glass p-6 rounded-2xl border border-slate-200/50 dark:border-slate-800/40 space-y-4">
            <div className="flex items-center gap-2">
              <Key size={18} className="text-primary" />
              <h3 className="text-base font-bold">CLI Credentials Tokens</h3>
            </div>
            
            <p className="text-xs text-slate-400 dark:text-slate-400 leading-relaxed font-semibold">
              Generate secure authorization API tokens to securely execute quality gate analysis directly from your Git hooks, local machines, or CI/CD runner pipelines.
            </p>

            {newlyCreatedKey && (
              <div className="p-4 rounded-xl border border-purple-200 dark:border-purple-900 bg-purple-500/10 dark:bg-purple-950/20 space-y-2">
                <span className="text-[10px] font-extrabold text-purple-600 dark:text-purple-400 uppercase tracking-wider block">
                  Copy API Token Credentials (Shown only once)
                </span>
                
                <div className="flex items-center justify-between gap-3 bg-white dark:bg-slate-900 p-2.5 rounded-xl border border-purple-200/30">
                  <span className="font-mono text-xs text-slate-800 dark:text-purple-300 break-all select-all">{newlyCreatedKey}</span>
                  <button
                    onClick={() => handleCopy(newlyCreatedKey)}
                    className="p-1.5 rounded bg-slate-100 hover:bg-slate-200 dark:bg-slate-800 dark:hover:bg-slate-700 text-slate-500 hover:text-slate-700 transition-colors shrink-0"
                  >
                    {copiedKey === newlyCreatedKey ? <Check size={14} className="text-emerald-500" /> : <Copy size={14} />}
                  </button>
                </div>
              </div>
            )}

            {keysError && (
              <div className="p-3 text-xs font-semibold border border-rose-200 dark:border-rose-900 bg-rose-500/10 text-rose-500 rounded-xl">
                {keysError}
              </div>
            )}

            <form onSubmit={handleCreateApiKey} className="flex gap-3">
              <input
                type="text"
                required
                value={newKeyName}
                onChange={(e) => setNewKeyName(e.target.value)}
                placeholder="e.g. Local Development pre-commit"
                className="flex-1 px-3 py-2 rounded-xl border border-slate-200 dark:border-slate-800 bg-white/50 dark:bg-slate-900/50 text-xs font-semibold outline-none focus:border-primary"
              />
              <button
                type="submit"
                className="px-4 py-2 bg-primary hover:bg-primary/95 text-white font-bold rounded-xl flex items-center gap-1.5 shadow-lg shadow-primary/20 transition-all text-xs shrink-0"
              >
                <PlusCircle size={14} />
                Generate Key
              </button>
            </form>

            <div className="divide-y divide-slate-100 dark:divide-slate-800/60 pt-2">
              {isLoadingKeys ? (
                <div className="py-4 text-center text-xs text-slate-400">Loading keys...</div>
              ) : apiKeys.length === 0 ? (
                <div className="py-4 text-center text-xs text-slate-400 font-semibold">No dynamic API keys generated yet.</div>
              ) : (
                apiKeys.map((key) => (
                  <div key={key.id} className="py-3 flex items-center justify-between">
                    <div>
                      <h4 className="text-xs font-bold text-slate-800 dark:text-slate-200">{key.name}</h4>
                      <p className="text-[10px] text-slate-400 font-semibold mt-0.5">
                        Token prefix: <span className="font-mono">{key.prefix}***</span> • Created {new Date(key.created_at).toLocaleDateString()}
                      </p>
                    </div>

                    <button
                      onClick={() => handleRevokeApiKey(key.id)}
                      className="p-1.5 rounded-lg hover:bg-rose-500/10 text-slate-400 hover:text-rose-500 transition-colors"
                      title="Revoke Token"
                    >
                      <Trash2 size={14} />
                    </button>
                  </div>
                ))
              )}
            </div>
          </div>

          {/* Pre-commit integration guide */}
          <div className="glass p-6 rounded-2xl border border-slate-200/50 dark:border-slate-800/40 space-y-4">
            <div className="flex items-center gap-2">
              <Terminal size={18} className="text-primary" />
              <h3 className="text-base font-bold">Git pre-commit Hook Integration</h3>
            </div>
            
            <p className="text-xs text-slate-400 dark:text-slate-400 leading-relaxed font-semibold">
              Force quality compliance checks locally before code leaves your computer by editing your repository precommit hooks.
            </p>

            <div className="bg-slate-950 p-4 rounded-xl border border-slate-900 font-mono text-[11px] text-slate-300 space-y-1.5 overflow-x-auto">
              <p className="text-slate-500">{"# Paste this into your repository .git/hooks/pre-commit file"}</p>
              <p>{"#!/bin/sh"}</p>
              <p className="text-purple-400">{"export INTELLIREVIEW_API_KEY=\"your_generated_api_token_here\""}</p>
              <p className="text-slate-500">{"# Run static & parallel AI scan validation prior to git commits"}</p>
              <p>{"python3 -c \"import urllib.request, json, os; \\"}</p>
              <p>{"headers = {'Authorization': f'Bearer {os.getenv(\\\"INTELLIREVIEW_API_KEY\\\")}', 'Content-Type': 'application/json'}; \\"}</p>
              <p>{"req = urllib.request.Request('http://localhost:8000/api/v1/review/analyze', data=json.dumps({'code': open('snippet.py').read()}).encode(), headers=headers); \\"}</p>
              <p>{"res = json.loads(urllib.request.urlopen(req).read().decode()); \\"}</p>
              <p>{"print(f'Gate status: {res[\\\"status\\\"]} - {res[\\\"suggestions_count\\\"]} violations'); \\"}</p>
              <p>{"exit(1) if res[\\\"suggestions_count\\\"] > 1 else exit(0)\""}</p>
            </div>
          </div>
        </div>

        {/* Right Column: Profile Password Change */}
        <div className="lg:col-span-5 space-y-6">
          <div className="glass p-6 rounded-2xl border border-slate-200/50 dark:border-slate-800/40 space-y-4">
            <div className="flex items-center gap-2">
              <Lock size={18} className="text-primary" />
              <h3 className="text-base font-bold">Change Password</h3>
            </div>

            {passwordMessage && (
              <div className={`p-3 text-xs font-semibold border rounded-xl ${
                passwordMessage.type === 'success'
                  ? 'border-emerald-200 dark:border-emerald-900 bg-emerald-500/10 text-emerald-600 dark:text-emerald-400'
                  : 'border-rose-200 dark:border-rose-900 bg-rose-500/10 text-rose-500'
              }`}>
                {passwordMessage.text}
              </div>
            )}

            <form onSubmit={handleChangePassword} className="space-y-4">
              <input type="text" autoComplete="username" value={user?.email || ''} readOnly className="hidden" aria-hidden="true" tabIndex={-1} />
              <div className="space-y-1">
                <label className="text-xs font-semibold text-slate-500">Current Password</label>
                <input
                  type="password"
                  autoComplete="current-password"
                  required
                  value={oldPassword}
                  onChange={(e) => setOldPassword(e.target.value)}
                  placeholder="••••••••"
                  className="w-full px-3 py-2 rounded-xl border border-slate-200 dark:border-slate-800 bg-white/50 dark:bg-slate-900/50 text-xs font-semibold outline-none focus:border-primary"
                />
              </div>

              <div className="space-y-1">
                <label className="text-xs font-semibold text-slate-500">New Password</label>
                <input
                  type="password"
                  autoComplete="new-password"
                  minLength={8}
                  required
                  value={newPassword}
                  onChange={(e) => setNewPassword(e.target.value)}
                  placeholder="••••••••"
                  className="w-full px-3 py-2 rounded-xl border border-slate-200 dark:border-slate-800 bg-white/50 dark:bg-slate-900/50 text-xs font-semibold outline-none focus:border-primary"
                />
              </div>

              <div className="space-y-1">
                <label className="text-xs font-semibold text-slate-500">Confirm New Password</label>
                <input
                  type="password"
                  autoComplete="new-password"
                  minLength={8}
                  required
                  value={confirmPassword}
                  onChange={(e) => setConfirmPassword(e.target.value)}
                  placeholder="••••••••"
                  className="w-full px-3 py-2 rounded-xl border border-slate-200 dark:border-slate-800 bg-white/50 dark:bg-slate-900/50 text-xs font-semibold outline-none focus:border-primary"
                />
              </div>

              <button
                type="submit"
                className="w-full py-2.5 bg-primary hover:bg-primary/95 text-white font-bold rounded-xl flex items-center justify-center gap-1.5 shadow-lg shadow-primary/20 transition-all text-xs"
              >
                Change Credentials
                <ArrowRight size={14} />
              </button>
            </form>
          </div>
        </div>
      </div>
    </div>
  );
};

export default Profile;
