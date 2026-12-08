import React, { useEffect, useState } from 'react';
import { useNavigate } from 'react-router-dom';
import api from '../lib/api';
import { 
  Activity, 
  Clock, 
  Code2, 
  AlertTriangle, 
  Play, 
  PlusCircle, 
  ArrowRight,
  TrendingDown,
  TrendingUp,
  FileCode2
} from 'lucide-react';
import { 
  LineChart, 
  Line, 
  XAxis, 
  YAxis, 
  CartesianGrid, 
  Tooltip, 
  ResponsiveContainer,
  AreaChart,
  Area
} from 'recharts';

interface DashboardMetrics {
  total_scanned: number;
  total_issues: number;
  severity_spread: {
    critical: number;
    high: number;
    medium: number;
    low: number;
    info: number;
  };
  language_usage: Record<string, number>;
  total_loc: number;
  tech_debt_ratio: number;
  remediation_hours: number;
}

interface ScanHistoryItem {
  analysis_id: number;
  project_id: number | null;
  date: string;
  file_path: string;
  language: string;
  status: string;
  lines: number;
  issues_count: number;
  processing_time: number;
}

const Dashboard: React.FC = () => {
  const navigate = useNavigate();
  const [metrics, setMetrics] = useState<DashboardMetrics | null>(null);
  const [history, setHistory] = useState<ScanHistoryItem[]>([]);
  const [isLoading, setIsLoading] = useState(true);

  useEffect(() => {
    const fetchData = async () => {
      try {
        const [metricsRes, historyRes] = await Promise.all([
          api.get('/metrics/dashboard'),
          api.get('/history?limit=5')
        ]);
        setMetrics(metricsRes.data);
        setHistory(historyRes.data);
      } catch (err) {
        console.error('Failed to fetch dashboard data', err);
      } finally {
        setIsLoading(false);
      }
    };
    fetchData();
  }, []);

  if (isLoading) {
    return (
      <div className="flex h-96 items-center justify-center">
        <div className="flex flex-col items-center gap-2">
          <div className="h-8 w-8 animate-spin rounded-full border-4 border-primary border-t-transparent"></div>
          <p className="text-sm text-slate-500 dark:text-slate-400">Loading metrics dashboard...</p>
        </div>
      </div>
    );
  }

  // Health score derived from the backend tech-debt ratio (minutes of
  // remediation per line). The ratio explodes on tiny files, so use a
  // log scale: health = clamp(100 - 25 * log10(1 + tdr), 0, 100).
  // (The previous linear formula pinned every small scan at 0%.)
  const tdr = metrics?.tech_debt_ratio || 0;
  const healthScore = Math.max(0, Math.min(100, Math.round(100 - 25 * Math.log10(1 + tdr))));

  // Chart data comes only from real scan history. With fewer than two
  // scans there is no trend to show — render an honest empty state
  // instead of invented \"Scan 1..5\" values.
  const chartData = history.length >= 2
    ? [...history].reverse().map((item) => ({
        name: new Date(item.date).toLocaleDateString([], { month: 'short', day: 'numeric' }),
        HealthScore: Math.max(20, Math.min(100, Math.round(100 - (item.issues_count / Math.max(item.lines, 1)) * 300))),
        DebtRatio: Number(((item.issues_count * 2) / Math.max(item.lines, 1)).toFixed(2))
      }))
    : [];
  const healthDelta = chartData.length >= 2
    ? chartData[chartData.length - 1].HealthScore - chartData[0].HealthScore
    : null;

  const criticalIssues = metrics?.severity_spread.critical || 0;
  const highIssues = metrics?.severity_spread.high || 0;
  const warningIssues = (metrics?.severity_spread.medium || 0) + (metrics?.severity_spread.low || 0);

  return (
    <div className="space-y-6">
      {/* Title Header */}
      <div className="flex justify-between items-center">
        <div>
          <h2 className="text-3xl font-extrabold tracking-tight bg-gradient-to-r from-slate-900 via-slate-800 to-slate-700 dark:from-white dark:via-slate-200 dark:to-slate-400 bg-clip-text text-transparent">
            Workspace Overview
          </h2>
          <p className="text-sm text-slate-500 dark:text-slate-400">
            Real-time quality gate compliance metrics and repository health.
          </p>
        </div>
        <div className="flex gap-3">
          <button
            onClick={() => navigate('/projects')}
            className="flex items-center gap-1.5 px-4 py-2 rounded-xl border border-slate-200 dark:border-slate-800 hover:bg-slate-50 dark:hover:bg-slate-900 text-sm font-semibold transition-all shadow-sm"
          >
            <PlusCircle size={16} />
            New Project
          </button>
          <button
            onClick={() => navigate('/upload')}
            className="flex items-center gap-1.5 px-4 py-2 rounded-xl bg-primary hover:bg-primary/95 text-white text-sm font-semibold transition-all shadow-lg shadow-primary/25"
          >
            <Play size={16} />
            Start Analysis
          </button>
        </div>
      </div>

      {/* Main Stats Grid */}
      <div className="grid grid-cols-1 md:grid-cols-4 gap-5">
        {/* Health Score Card */}
        <div className="glass p-5 rounded-2xl border border-slate-200/50 dark:border-slate-800/40 relative overflow-hidden group">
          <div className="flex justify-between items-start">
            <span className="text-sm font-semibold text-slate-400 dark:text-slate-400">Health Score</span>
            <div className="p-2 rounded-lg bg-emerald-500/10 text-emerald-600 dark:text-emerald-400">
              <Activity size={18} />
            </div>
          </div>
          <div className="mt-4 flex items-baseline gap-2">
            <span className="text-4xl font-extrabold tracking-tight">{healthScore}%</span>
            {healthDelta != null && (
              <span className={`text-xs font-semibold flex items-center gap-0.5 ${healthDelta >= 0 ? 'text-emerald-500' : 'text-rose-500'}`}>
                <TrendingUp size={12} />
                {healthDelta >= 0 ? '+' : ''}{healthDelta} pts vs first scan
              </span>
            )}
          </div>
          <p className="text-xs text-slate-400 mt-2 font-medium">Weighted repository stability score</p>
        </div>

        {/* Debt Ratio Card */}
        <div className="glass p-5 rounded-2xl border border-slate-200/50 dark:border-slate-800/40 relative overflow-hidden group">
          <div className="flex justify-between items-start">
            <span className="text-sm font-semibold text-slate-400 dark:text-slate-400">Technical Debt Ratio</span>
            <div className="p-2 rounded-lg bg-purple-500/10 text-purple-600 dark:text-purple-400">
              <TrendingDown size={18} />
            </div>
          </div>
          <div className="mt-4 flex items-baseline gap-2">
            <span className="text-4xl font-extrabold tracking-tight">{tdr}</span>
            <span className="text-xs font-medium text-slate-400">
              {metrics?.remediation_hours != null ? `${metrics.remediation_hours}h estimated remediation` : ''}
            </span>
          </div>
          <p className="text-xs text-slate-400 mt-2 font-medium">Remediation weight per line of code</p>
        </div>

        {/* Total Issues Card */}
        <div className="glass p-5 rounded-2xl border border-slate-200/50 dark:border-slate-800/40 relative overflow-hidden group">
          <div className="flex justify-between items-start">
            <span className="text-sm font-semibold text-slate-400 dark:text-slate-400">Total Open Issues</span>
            <div className="p-2 rounded-lg bg-rose-500/10 text-rose-600 dark:text-rose-450">
              <AlertTriangle size={18} />
            </div>
          </div>
          <div className="mt-4 flex items-baseline gap-2">
            <span className="text-4xl font-extrabold tracking-tight">{metrics?.total_issues || 0}</span>
            <div className="flex items-center gap-1.5 text-xs font-medium">
              <span className="text-rose-500 font-bold">{criticalIssues} Critical</span>
            </div>
          </div>
          <p className="text-xs text-slate-400 mt-2 font-medium">Security, quality and style violations</p>
        </div>

        {/* Total Lines Scanned Card */}
        <div className="glass p-5 rounded-2xl border border-slate-200/50 dark:border-slate-800/40 relative overflow-hidden group">
          <div className="flex justify-between items-start">
            <span className="text-sm font-semibold text-slate-400 dark:text-slate-400">Lines Scanned</span>
            <div className="p-2 rounded-lg bg-indigo-500/10 text-indigo-600 dark:text-indigo-400">
              <Code2 size={18} />
            </div>
          </div>
          <div className="mt-4 flex items-baseline gap-2">
            <span className="text-4xl font-extrabold tracking-tight">{(metrics?.total_loc || 0).toLocaleString()}</span>
          </div>
          <p className="text-xs text-slate-400 mt-2 font-medium">Lines of code parsed by quality gates</p>
        </div>
      </div>

      {/* Charts Grid */}
      <div className="grid grid-cols-1 md:grid-cols-3 gap-6">
        {/* Trend Area Chart */}
        <div className="glass p-6 rounded-2xl border border-slate-200/50 dark:border-slate-800/40 md:col-span-2 space-y-4">
          <div className="flex justify-between items-center">
            <div>
              <h3 className="text-lg font-bold">Health & Debt Trend</h3>
              <p className="text-xs text-slate-400">Quality progression across previous scan operations</p>
            </div>
          </div>
          <div className="h-64 w-full">
            {chartData.length === 0 ? (
              <div className="h-full flex items-center justify-center text-sm text-slate-400">
                No trend yet — run at least two analyses to see health progression.
              </div>
            ) : (
            <ResponsiveContainer width="100%" height="100%">
              <AreaChart data={chartData} margin={{ top: 10, right: 10, left: -20, bottom: 0 }}>
                <defs>
                  <linearGradient id="colorHealth" x1="0" y1="0" x2="0" y2="1">
                    <stop offset="5%" stopColor="#8b5cf6" stopOpacity={0.2}/>
                    <stop offset="95%" stopColor="#8b5cf6" stopOpacity={0}/>
                  </linearGradient>
                </defs>
                <CartesianGrid strokeDasharray="3 3" vertical={false} stroke="rgba(255,255,255,0.05)" />
                <XAxis dataKey="name" stroke="#64748b" fontSize={11} tickLine={false} axisLine={false} />
                <YAxis stroke="#64748b" fontSize={11} tickLine={false} axisLine={false} domain={[0, 100]} />
                <Tooltip 
                  contentStyle={{ 
                    backgroundColor: 'rgba(15, 23, 42, 0.9)', 
                    borderColor: 'rgba(255,255,255,0.1)',
                    borderRadius: '8px',
                    color: '#fff',
                    fontSize: '12px'
                  }}
                />
                <Area type="monotone" dataKey="HealthScore" stroke="#8b5cf6" strokeWidth={2} fillOpacity={1} fill="url(#colorHealth)" name="Health Score" />
              </AreaChart>
            </ResponsiveContainer>
            )}
          </div>
        </div>

        {/* Severity Overview Panel */}
        <div className="glass p-6 rounded-2xl border border-slate-200/50 dark:border-slate-800/40 flex flex-col justify-between">
          <div>
            <h3 className="text-lg font-bold mb-1">Issue Distribution</h3>
            <p className="text-xs text-slate-400 mb-6">Open alerts sorted by prioritized severity rules</p>
            
            <div className="space-y-4">
              {/* Critical */}
              <div>
                <div className="flex justify-between text-xs font-semibold mb-1">
                  <span className="text-red-500">Critical</span>
                  <span>{criticalIssues}</span>
                </div>
                <div className="h-2 rounded-full bg-slate-100 dark:bg-slate-800 overflow-hidden">
                  <div 
                    className="h-full bg-red-500 transition-all duration-500" 
                    style={{ width: `${metrics?.total_issues ? (criticalIssues / metrics.total_issues) * 100 : 0}%` }}
                  />
                </div>
              </div>

              {/* High */}
              <div>
                <div className="flex justify-between text-xs font-semibold mb-1">
                  <span className="text-orange-500">High Severity</span>
                  <span>{highIssues}</span>
                </div>
                <div className="h-2 rounded-full bg-slate-100 dark:bg-slate-800 overflow-hidden">
                  <div 
                    className="h-full bg-orange-500 transition-all duration-500" 
                    style={{ width: `${metrics?.total_issues ? (highIssues / metrics.total_issues) * 100 : 0}%` }}
                  />
                </div>
              </div>

              {/* Warnings (Medium/Low) */}
              <div>
                <div className="flex justify-between text-xs font-semibold mb-1">
                  <span className="text-amber-500">Warnings & Lints</span>
                  <span>{warningIssues}</span>
                </div>
                <div className="h-2 rounded-full bg-slate-100 dark:bg-slate-800 overflow-hidden">
                  <div 
                    className="h-full bg-amber-500 transition-all duration-500" 
                    style={{ width: `${metrics?.total_issues ? (warningIssues / metrics.total_issues) * 100 : 0}%` }}
                  />
                </div>
              </div>
            </div>
          </div>

          <div className="pt-4 border-t border-slate-200/80 dark:border-slate-800/80 flex items-center justify-between text-xs text-slate-400 dark:text-slate-400 font-semibold">
            <span>Remediation Effort</span>
            <span className="text-slate-800 dark:text-white font-extrabold flex items-center gap-1">
              <Clock size={12} />
              {metrics?.remediation_hours || 0} Hours
            </span>
          </div>
        </div>
      </div>

      {/* Recent Activity Section */}
      <div className="glass p-6 rounded-2xl border border-slate-200/50 dark:border-slate-800/40">
        <div className="flex justify-between items-center mb-6">
          <div>
            <h3 className="text-lg font-bold">Recent Scan Operations</h3>
            <p className="text-xs text-slate-400">Click on any successful snippet scan to view parsed findings in the workspace</p>
          </div>
          <button
            onClick={() => navigate('/history')}
            className="text-xs font-bold text-primary flex items-center gap-1 hover:underline"
          >
            Full Scan History
            <ArrowRight size={14} />
          </button>
        </div>

        {history.length === 0 ? (
          <div className="flex flex-col items-center justify-center p-8 border border-dashed border-slate-200 dark:border-slate-800 rounded-xl">
            <FileCode2 className="text-slate-300 dark:text-slate-600 mb-3" size={32} />
            <p className="text-sm font-medium text-slate-500 dark:text-slate-400">No scans found</p>
            <p className="text-xs text-slate-400 mt-0.5">Upload a code snippet to run static & AI compliance audits.</p>
          </div>
        ) : (
          <div className="divide-y divide-slate-100 dark:divide-slate-800/60">
            {history.map((item) => (
              <div 
                key={item.analysis_id} 
                className="py-4 flex items-center justify-between hover:bg-slate-50/50 dark:hover:bg-slate-900/20 px-2 rounded-xl transition-all cursor-pointer group"
                onClick={() => navigate('/review', { state: { initialAnalysisId: item.analysis_id } })}
              >
                <div className="flex items-center gap-3">
                  <div className="p-2.5 rounded-xl bg-slate-100 dark:bg-slate-800 text-slate-600 dark:text-slate-300">
                    <FileCode2 size={18} />
                  </div>
                  <div>
                    <h4 className="text-sm font-bold text-slate-800 dark:text-slate-200 group-hover:text-primary transition-colors">
                      {item.file_path}
                    </h4>
                    <div className="flex items-center gap-2 text-xs text-slate-400 font-semibold mt-1">
                      <span className="capitalize">{item.language}</span>
                      <span>•</span>
                      <span>{item.lines} lines</span>
                      <span>•</span>
                      <span>{new Date(item.date).toLocaleDateString()}</span>
                    </div>
                  </div>
                </div>

                <div className="flex items-center gap-6">
                  <div className="text-right">
                    <p className="text-sm font-bold text-slate-700 dark:text-slate-300">
                      {item.issues_count} issues
                    </p>
                    <p className="text-[10px] text-slate-400 font-semibold">
                      {item.processing_time}s runtime
                    </p>
                  </div>
                  
                  <span className={`px-2 py-0.5 rounded text-[10px] font-bold ${
                    item.status === 'SUCCESS' 
                      ? 'bg-emerald-500/10 text-emerald-600 dark:text-emerald-400' 
                      : 'bg-rose-500/10 text-rose-600 dark:text-rose-400'
                  }`}>
                    {item.status}
                  </span>
                </div>
              </div>
            ))}
          </div>
        )}
      </div>
    </div>
  );
};

export default Dashboard;
