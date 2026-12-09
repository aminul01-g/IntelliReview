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
  ArrowRight,
  Bot,
  PlugZap,
  Star,
  Pencil
} from 'lucide-react';

interface ApiKey {
  id: number;
  name: string;
  prefix: string;
  created_at: string;
  api_key?: string; // only present on creation
}

interface LlmConfig {
  id: number;
  label: string;
  provider: string;
  base_url: string;
  model_id: string;
  is_default: boolean;
  has_api_key: boolean;
  masked_key: string | null;
}

const LLM_PRESETS: Record<string, { label: string; base_url: string; model: string }> = {
  groq: { label: 'Groq', base_url: 'https://api.groq.com/openai/v1', model: 'openai/gpt-oss-120b' },
  openai: { label: 'OpenAI', base_url: 'https://api.openai.com/v1', model: 'gpt-4o-mini' },
  google: { label: 'Google Gemini', base_url: 'https://generativelanguage.googleapis.com/v1beta', model: 'gemini-pro' },
  openrouter: { label: 'OpenRouter', base_url: 'https://openrouter.ai/api/v1', model: 'openai/gpt-4o-mini' },
  ollama: { label: 'Ollama (local)', base_url: 'http://localhost:11434/v1', model: 'llama3.1' },
  custom: { label: 'Custom OpenAI-compatible', base_url: '', model: '' },
};

const apiDetail = (err: unknown): string | undefined =>
  (err as { response?: { data?: { detail?: string } } })?.response?.data?.detail;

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

  // LLM provider configuration (BYOK) state
  const [llmConfigs, setLlmConfigs] = useState<LlmConfig[]>([]);
  const [llmLoading, setLlmLoading] = useState(true);
  const [llmError, setLlmError] = useState<string | null>(null);
  const [editingLlmId, setEditingLlmId] = useState<number | null>(null);
  const [llmForm, setLlmForm] = useState({ label: '', provider: 'groq', base_url: LLM_PRESETS.groq.base_url, model: LLM_PRESETS.groq.model, api_key: '' });
  const [llmTestResult, setLlmTestResult] = useState<{ configId: number | 'form'; ok: boolean; text: string } | null>(null);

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
    void fetchLlmConfigs();
  }, []);

  const fetchLlmConfigs = async () => {
    try {
      setLlmLoading(true);
      const response = await api.get<LlmConfig[]>('/llm-configs');
      setLlmConfigs(response.data);
    } catch {
      setLlmError('Failed to load LLM configurations.');
    } finally {
      setLlmLoading(false);
    }
  };

  const handleLlmProviderChange = (provider: string) => {
    const preset = LLM_PRESETS[provider];
    setLlmForm((prev) => ({
      ...prev,
      provider,
      base_url: preset?.base_url ?? prev.base_url,
      model: preset?.model ?? prev.model,
    }));
  };

  const resetLlmForm = () => {
    setEditingLlmId(null);
    setLlmForm({ label: '', provider: 'groq', base_url: LLM_PRESETS.groq.base_url, model: LLM_PRESETS.groq.model, api_key: '' });
    setLlmTestResult(null);
  };

  const handleSaveLlmConfig = async (e: React.FormEvent) => {
    e.preventDefault();
    setLlmError(null);
    try {
      if (editingLlmId) {
        const response = await api.put<LlmConfig>(`/llm-configs/${editingLlmId}`, {
          label: llmForm.label || undefined,
          provider: llmForm.provider,
          base_url: llmForm.base_url || undefined,
          model: llmForm.model || undefined,
          api_key: llmForm.api_key || undefined,
        });
        setLlmConfigs((prev) => prev.map((c) => (c.id === response.data.id ? response.data : c)));
      } else {
        const response = await api.post<LlmConfig>('/llm-configs', {
          label: llmForm.label || undefined,
          provider: llmForm.provider,
          base_url: llmForm.base_url || undefined,
          model: llmForm.model || undefined,
          api_key: llmForm.api_key || undefined,
        });
        setLlmConfigs((prev) => [response.data, ...prev.filter((c) => !response.data.is_default || !c.is_default).map((c) => response.data.is_default ? { ...c, is_default: false } : c)]);
      }
      resetLlmForm();
    } catch (err: unknown) {
      setLlmError(apiDetail(err) || 'Failed to save LLM configuration.');
    }
  };

  const handleTestLlm = async (configId?: number) => {
    setLlmTestResult(null);
    setLlmError(null);
    try {
      const saved = configId ? llmConfigs.find((c) => c.id === configId) : undefined;
      const response = await api.post('/llm-configs/test', saved ? {
        provider: saved.provider,
        base_url: saved.base_url,
        model: saved.model_id,
        config_id: saved.id,
      } : {
        provider: llmForm.provider,
        base_url: llmForm.base_url || undefined,
        model: llmForm.model || undefined,
        api_key: llmForm.api_key || undefined,
        config_id: editingLlmId ?? undefined,
      });
      const data = response.data;
      setLlmTestResult({
        configId: configId ?? 'form',
        ok: !!data.ok,
        text: data.ok ? `Connected (${data.latency_ms} ms) — ${data.model}` : `Failed: ${data.error || 'provider unreachable'}`,
      });
    } catch (err: unknown) {
      setLlmTestResult({ configId: configId ?? 'form', ok: false, text: apiDetail(err) || 'Connection test failed.' });
    }
  };

  const handleEditLlm = (config: LlmConfig) => {
    setEditingLlmId(config.id);
    setLlmTestResult(null);
    setLlmForm({ label: config.label, provider: config.provider, base_url: config.base_url, model: config.model_id, api_key: '' });
  };

  const handleDeleteLlm = async (config: LlmConfig) => {
    if (!window.confirm(`Delete LLM configuration "${config.label}"?`)) return;
    setLlmError(null);
    try {
      await api.delete(`/llm-configs/${config.id}`);
      if (editingLlmId === config.id) resetLlmForm();
      await fetchLlmConfigs();
    } catch (err: unknown) {
      setLlmError(apiDetail(err) || 'Failed to delete LLM configuration.');
    }
  };

  const handleSetDefaultLlm = async (config: LlmConfig) => {
    setLlmError(null);
    try {
      const response = await api.post<LlmConfig>(`/llm-configs/${config.id}/default`);
      setLlmConfigs((prev) => prev.map((c) => ({ ...c, is_default: c.id === response.data.id })));
    } catch (err: unknown) {
      setLlmError(apiDetail(err) || 'Failed to set default LLM.');
    }
  };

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

          {/* Custom LLM Provider configuration */}
          <div className="glass p-6 rounded-2xl border border-slate-200/50 dark:border-slate-800/40 space-y-4">
            <div className="flex items-center gap-2">
              <Bot size={18} className="text-primary" />
              <h3 className="text-base font-bold">LLM Providers (bring your own key)</h3>
            </div>
            <p className="text-xs text-slate-400 dark:text-slate-400 leading-relaxed font-semibold">
              Connect your own LLM provider and model. API keys are encrypted at rest and never shown again —
              only a last-4 mask. The default configuration powers AI review features for your account;
              without one, the server environment (or labelled demo mode) applies.
            </p>

            {llmError && (
              <div className="p-3 text-xs font-semibold border border-rose-200 dark:border-rose-900 bg-rose-500/10 text-rose-500 rounded-xl">
                {llmError}
              </div>
            )}

            <form onSubmit={handleSaveLlmConfig} className="space-y-3">
              <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
                <input
                  type="text"
                  value={llmForm.label}
                  onChange={(e) => setLlmForm((p) => ({ ...p, label: e.target.value }))}
                  placeholder="Label (optional), e.g. My Groq"
                  className="px-3 py-2 rounded-xl border border-slate-200 dark:border-slate-800 bg-white/50 dark:bg-slate-900/50 text-xs font-semibold outline-none focus:border-primary"
                />
                <select
                  value={llmForm.provider}
                  onChange={(e) => handleLlmProviderChange(e.target.value)}
                  className="px-3 py-2 rounded-xl border border-slate-200 dark:border-slate-800 bg-white/50 dark:bg-slate-900/50 text-xs font-semibold outline-none focus:border-primary"
                  aria-label="LLM provider"
                >
                  {Object.entries(LLM_PRESETS).map(([value, preset]) => (
                    <option key={value} value={value}>{preset.label}</option>
                  ))}
                </select>
              </div>
              <input
                type="url"
                value={llmForm.base_url}
                onChange={(e) => setLlmForm((p) => ({ ...p, base_url: e.target.value }))}
                placeholder="Base URL, e.g. https://api.groq.com/openai/v1"
                className="w-full px-3 py-2 rounded-xl border border-slate-200 dark:border-slate-800 bg-white/50 dark:bg-slate-900/50 text-xs font-mono outline-none focus:border-primary"
              />
              <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
                <input
                  type="text"
                  value={llmForm.model}
                  onChange={(e) => setLlmForm((p) => ({ ...p, model: e.target.value }))}
                  placeholder="Model ID, e.g. openai/gpt-oss-120b"
                  className="px-3 py-2 rounded-xl border border-slate-200 dark:border-slate-800 bg-white/50 dark:bg-slate-900/50 text-xs font-mono outline-none focus:border-primary"
                />
                <input
                  type="password"
                  value={llmForm.api_key}
                  onChange={(e) => setLlmForm((p) => ({ ...p, api_key: e.target.value }))}
                  placeholder={editingLlmId ? 'Leave blank to keep saved key' : 'API key (stored encrypted)'}
                  autoComplete="off"
                  className="px-3 py-2 rounded-xl border border-slate-200 dark:border-slate-800 bg-white/50 dark:bg-slate-900/50 text-xs font-mono outline-none focus:border-primary"
                />
              </div>
              <div className="flex gap-2 flex-wrap">
                <button
                  type="submit"
                  className="px-4 py-2 bg-primary hover:bg-primary/95 text-white font-bold rounded-xl flex items-center gap-1.5 shadow-lg shadow-primary/20 transition-all text-xs"
                >
                  <PlusCircle size={14} />
                  {editingLlmId ? 'Save changes' : 'Add LLM configuration'}
                </button>
                <button
                  type="button"
                  onClick={() => void handleTestLlm()}
                  className="px-4 py-2 rounded-xl border border-slate-200 dark:border-slate-700 hover:bg-slate-100 dark:hover:bg-slate-800 font-bold flex items-center gap-1.5 text-xs"
                >
                  <PlugZap size={14} />
                  Test connection
                </button>
                {editingLlmId && (
                  <button
                    type="button"
                    onClick={resetLlmForm}
                    className="px-4 py-2 rounded-xl border border-slate-200 dark:border-slate-700 hover:bg-slate-100 dark:hover:bg-slate-800 font-bold text-xs"
                  >
                    Cancel edit
                  </button>
                )}
              </div>
              {llmTestResult && llmTestResult.configId === 'form' && (
                <p className={`text-xs font-semibold ${llmTestResult.ok ? 'text-emerald-600 dark:text-emerald-400' : 'text-rose-500'}`}>
                  {llmTestResult.text}
                </p>
              )}
            </form>

            <div className="divide-y divide-slate-100 dark:divide-slate-800/60 pt-2">
              {llmLoading ? (
                <div className="py-4 text-center text-xs text-slate-400">Loading LLM configurations...</div>
              ) : llmConfigs.length === 0 ? (
                <div className="py-4 text-center text-xs text-slate-400 font-semibold">
                  No custom LLM yet — the server environment (or demo mode) is in use.
                </div>
              ) : (
                llmConfigs.map((config) => (
                  <div key={config.id} className="py-3 flex items-start justify-between gap-3">
                    <div className="min-w-0">
                      <h4 className="text-xs font-bold text-slate-800 dark:text-slate-200 flex items-center gap-2 flex-wrap">
                        {config.label}
                        {config.is_default && (
                          <span className="inline-flex items-center gap-1 px-2 py-0.5 rounded-full bg-emerald-100 dark:bg-emerald-950/40 text-emerald-700 dark:text-emerald-300 text-[10px] font-bold">
                            <Star size={10} /> Default
                          </span>
                        )}
                      </h4>
                      <p className="text-[10px] text-slate-400 font-semibold mt-0.5 break-all">
                        {config.provider} · <span className="font-mono">{config.model_id}</span> · <span className="font-mono">{config.base_url}</span>
                        <br />
                        {config.has_api_key ? `Key: ${config.masked_key ?? '••••'}` : 'No key stored (local/keyless endpoint)'}
                      </p>
                      {llmTestResult?.configId === config.id && (
                        <p className={`text-[11px] font-semibold mt-1 ${llmTestResult.ok ? 'text-emerald-600 dark:text-emerald-400' : 'text-rose-500'}`}>
                          {llmTestResult.text}
                        </p>
                      )}
                    </div>
                    <div className="flex gap-1 shrink-0">
                      <button onClick={() => void handleTestLlm(config.id)} className="p-1.5 rounded-lg hover:bg-slate-100 dark:hover:bg-slate-800 text-slate-400 hover:text-primary" title="Test connection">
                        <PlugZap size={14} />
                      </button>
                      {!config.is_default && (
                        <button onClick={() => void handleSetDefaultLlm(config)} className="p-1.5 rounded-lg hover:bg-slate-100 dark:hover:bg-slate-800 text-slate-400 hover:text-primary" title="Set as default">
                          <Star size={14} />
                        </button>
                      )}
                      <button onClick={() => handleEditLlm(config)} className="p-1.5 rounded-lg hover:bg-slate-100 dark:hover:bg-slate-800 text-slate-400 hover:text-primary" title="Edit">
                        <Pencil size={14} />
                      </button>
                      <button onClick={() => void handleDeleteLlm(config)} className="p-1.5 rounded-lg hover:bg-rose-500/10 text-slate-400 hover:text-rose-500" title="Delete">
                        <Trash2 size={14} />
                      </button>
                    </div>
                  </div>
                ))
              )}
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
