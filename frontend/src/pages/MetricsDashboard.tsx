import React, { useEffect, useState } from 'react';
import api from '../lib/api';
import { 
  BarChart3, 
  TrendingDown, 
  TrendingUp, 
  Code2, 
  AlertTriangle,
  FolderGit2
} from 'lucide-react';
import { 
  BarChart, 
  Bar, 
  Cell, 
  XAxis, 
  YAxis, 
  CartesianGrid, 
  Tooltip, 
  ResponsiveContainer,
  PieChart,
  Pie,
  Legend,
  AreaChart,
  Area
} from 'recharts';

interface Project {
  id: number;
  name: string;
}

interface MetricsData {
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

const COLORS = ['#8b5cf6', '#6366f1', '#3b82f6', '#10b981', '#f59e0b', '#ef4444'];

const MetricsDashboard: React.FC = () => {
  const [projects, setProjects] = useState<Project[]>([]);
  const [selectedProjectId, setSelectedProjectId] = useState<number | ''>('');
  const [metrics, setMetrics] = useState<MetricsData | null>(null);
  const [historyItems, setHistoryItems] = useState<any[]>([]);
  const [isLoading, setIsLoading] = useState(true);

  useEffect(() => {
    const fetchProjects = async () => {
      try {
        const response = await api.get('/projects');
        setProjects(response.data);
      } catch (err) {
        console.error(err);
      }
    };
    fetchProjects();
  }, []);

  const fetchMetrics = async () => {
    setIsLoading(true);
    try {
      const url = selectedProjectId 
        ? `/metrics/dashboard?project_id=${selectedProjectId}`
        : '/metrics/dashboard';
      const response = await api.get(url);
      setMetrics(response.data);
      const histUrl = selectedProjectId
        ? `/history?project_id=${selectedProjectId}&limit=50`
        : '/history?limit=50';
      const histRes = await api.get(histUrl);
      setHistoryItems(Array.isArray(histRes.data) ? histRes.data : []);
    } catch (err) {
      console.error(err);
    } finally {
      setIsLoading(false);
    }
  };

  useEffect(() => {
    fetchMetrics();
  }, [selectedProjectId]);

  if (isLoading) {
    return (
      <div className="flex h-96 items-center justify-center">
        <div className="flex flex-col items-center gap-2">
          <div className="h-8 w-8 animate-spin rounded-full border-4 border-primary border-t-transparent"></div>
          <p className="text-sm text-slate-500 dark:text-slate-400">Computing analytics graphs...</p>
        </div>
      </div>
    );
  }

  // Prep Recharts Pie Chart data for languages
  const languageData = Object.entries(metrics?.language_usage || {}).map(([lang, count]) => ({
    name: lang.toUpperCase(),
    value: count
  }));

  // Prep Recharts Bar Chart data for severities
  const severityData = [
    { name: 'Critical', value: metrics?.severity_spread.critical || 0, color: '#ef4444' },
    { name: 'High', value: metrics?.severity_spread.high || 0, color: '#f97316' },
    { name: 'Medium', value: metrics?.severity_spread.medium || 0, color: '#f59e0b' },
    { name: 'Low', value: metrics?.severity_spread.low || 0, color: '#3b82f6' },
    { name: 'Info', value: metrics?.severity_spread.info || 0, color: '#64748b' }
  ];

  // Real per-scan trend from history metrics (complexity + maintainability
  // as recorded at scan time). No scans -> empty chart with empty state.
  const trendData = [...historyItems].reverse().map((item: any) => ({
    name: item.date ? new Date(item.date).toLocaleDateString([], { month: 'short', day: 'numeric' }) : 'scan',
    complexity: Number(item.metrics?.cyclomatic_complexity ?? item.metrics?.complexity ?? 0),
    quality: Number(item.metrics?.maintainability_index ?? 0),
  }));

  return (
    <div className="space-y-6">
      {/* Title Header */}
      <div className="flex flex-col md:flex-row md:items-center justify-between gap-4">
        <div>
          <h2 className="text-3xl font-extrabold tracking-tight bg-gradient-to-r from-slate-900 via-slate-800 to-slate-700 dark:from-white dark:via-slate-200 dark:to-slate-400 bg-clip-text text-transparent">
            Telemetry Insights
          </h2>
          <p className="text-sm text-slate-500 dark:text-slate-400">
            Deeper quality metric trends, cyclomatic complexity index, and technical debt multipliers.
          </p>
        </div>

        <div className="flex items-center gap-2">
          <FolderGit2 size={15} className="text-slate-400" />
          <select
            value={selectedProjectId}
            onChange={(e) => setSelectedProjectId(e.target.value ? Number(e.target.value) : '')}
            className="px-3 py-2 rounded-xl border border-slate-200 dark:border-slate-800 bg-white/50 dark:bg-slate-900/50 text-xs font-bold outline-none focus:border-primary"
          >
            <option value="">All Projects Combined</option>
            {projects.map((p) => (
              <option key={p.id} value={p.id}>{p.name}</option>
            ))}
          </select>
        </div>
      </div>

      {/* Numerical Metrics Summary */}
      <div className="grid grid-cols-1 md:grid-cols-3 gap-5">
        <div className="glass p-5 rounded-2xl border border-slate-200/50 dark:border-slate-800/40 relative overflow-hidden group">
          <span className="text-sm font-semibold text-slate-400 dark:text-slate-400">Remediation Effort</span>
          <div className="mt-4 flex items-baseline gap-2">
            <span className="text-4xl font-extrabold tracking-tight">{metrics?.remediation_hours || 0} Hrs</span>
          </div>
          <p className="text-xs text-slate-400 mt-2 font-medium">Estimated hours to clear technical debt</p>
        </div>

        <div className="glass p-5 rounded-2xl border border-slate-200/50 dark:border-slate-800/40 relative overflow-hidden group">
          <span className="text-sm font-semibold text-slate-400 dark:text-slate-400">Average Debt Ratio</span>
          <div className="mt-4 flex items-baseline gap-2">
            <span className="text-4xl font-extrabold tracking-tight">{metrics?.tech_debt_ratio || 0}</span>
          </div>
          <p className="text-xs text-slate-400 mt-2 font-medium">Remediation hours per thousand lines of code</p>
        </div>

        <div className="glass p-5 rounded-2xl border border-slate-200/50 dark:border-slate-800/40 relative overflow-hidden group">
          <span className="text-sm font-semibold text-slate-400 dark:text-slate-400">Compliance Files Scanned</span>
          <div className="mt-4 flex items-baseline gap-2">
            <span className="text-4xl font-extrabold tracking-tight">{metrics?.total_scanned || 0} Files</span>
          </div>
          <p className="text-xs text-slate-400 mt-2 font-medium">Successful analyses registered in workspace</p>
        </div>
      </div>

      {/* Main Charts Grid */}
      <div className="grid grid-cols-1 md:grid-cols-2 gap-6">
        {/* Severity Spread Bar Chart */}
        <div className="glass p-6 rounded-2xl border border-slate-200/50 dark:border-slate-800/40 space-y-4">
          <div>
            <h3 className="text-lg font-bold">Priority Issue Spread</h3>
            <p className="text-xs text-slate-400">Volume distribution of security & logic vulnerabilities</p>
          </div>
          
          <div className="h-64 w-full">
            <ResponsiveContainer width="100%" height="100%">
              <BarChart data={severityData} margin={{ top: 10, right: 10, left: -25, bottom: 0 }}>
                <CartesianGrid strokeDasharray="3 3" vertical={false} stroke="rgba(255,255,255,0.05)" />
                <XAxis dataKey="name" stroke="#64748b" fontSize={11} tickLine={false} axisLine={false} />
                <YAxis stroke="#64748b" fontSize={11} tickLine={false} axisLine={false} />
                <Tooltip
                  contentStyle={{ 
                    backgroundColor: 'rgba(15, 23, 42, 0.9)', 
                    borderColor: 'rgba(255,255,255,0.1)',
                    borderRadius: '8px',
                    color: '#fff',
                    fontSize: '11px'
                  }}
                  cursor={{ fill: 'rgba(255,255,255,0.02)' }}
                />
                <Bar dataKey="value" radius={[4, 4, 0, 0]}>
                  {severityData.map((entry, index) => (
                    <Cell key={`cell-${index}`} fill={entry.color} />
                  ))}
                </Bar>
              </BarChart>
            </ResponsiveContainer>
          </div>
        </div>

        {/* Languages Usage Pie Chart */}
        <div className="glass p-6 rounded-2xl border border-slate-200/50 dark:border-slate-800/40 space-y-4 flex flex-col justify-between">
          <div>
            <h3 className="text-lg font-bold">Language Composition</h3>
            <p className="text-xs text-slate-400">Breakdown of codebase languages parsed by engines</p>
          </div>
          
          <div className="h-60 w-full flex items-center justify-center">
            {languageData.length === 0 ? (
              <div className="text-xs text-slate-400">No language statistics compiled yet.</div>
            ) : (
              <ResponsiveContainer width="100%" height="100%">
                <PieChart>
                  <Pie
                    data={languageData}
                    cx="50%"
                    cy="50%"
                    innerRadius={60}
                    outerRadius={80}
                    paddingAngle={5}
                    dataKey="value"
                  >
                    {languageData.map((entry, index) => (
                      <Cell key={`cell-${index}`} fill={COLORS[index % COLORS.length]} />
                    ))}
                  </Pie>
                  <Tooltip 
                    contentStyle={{ 
                      backgroundColor: 'rgba(15, 23, 42, 0.9)', 
                      borderColor: 'rgba(255,255,255,0.1)',
                      borderRadius: '8px',
                      color: '#fff',
                      fontSize: '11px'
                    }}
                  />
                  <Legend verticalAlign="bottom" height={36} iconType="circle" wrapperStyle={{ fontSize: '10px' }} />
                </PieChart>
              </ResponsiveContainer>
            )}
          </div>
        </div>
      </div>

      {/* Historical Complexities Area Chart (real scan history) */}
      <div className="glass p-6 rounded-2xl border border-slate-200/50 dark:border-slate-800/40 space-y-4">
        <div>
          <h3 className="text-lg font-bold">Complexity & Maintainability per Scan</h3>
          <p className="text-xs text-slate-400">Recorded at scan time from the analysis metrics — run analyses to populate</p>
        </div>

        <div className="h-64 w-full">
          {trendData.length === 0 ? (
            <div className="h-full flex items-center justify-center text-sm text-slate-400">
              No scans recorded yet for this selection.
            </div>
          ) : (
          <ResponsiveContainer width="100%" height="100%">
            <AreaChart data={trendData} margin={{ top: 10, right: 10, left: -25, bottom: 0 }}>
              <defs>
                <linearGradient id="colorQuality" x1="0" y1="0" x2="0" y2="1">
                  <stop offset="5%" stopColor="#10b981" stopOpacity={0.15}/>
                  <stop offset="95%" stopColor="#10b981" stopOpacity={0}/>
                </linearGradient>
                <linearGradient id="colorComplexity" x1="0" y1="0" x2="0" y2="1">
                  <stop offset="5%" stopColor="#3b82f6" stopOpacity={0.15}/>
                  <stop offset="95%" stopColor="#3b82f6" stopOpacity={0}/>
                </linearGradient>
              </defs>
              <CartesianGrid strokeDasharray="3 3" vertical={false} stroke="rgba(255,255,255,0.05)" />
              <XAxis dataKey="name" stroke="#64748b" fontSize={11} tickLine={false} axisLine={false} />
              <YAxis stroke="#64748b" fontSize={11} tickLine={false} axisLine={false} />
              <Tooltip 
                contentStyle={{ 
                  backgroundColor: 'rgba(15, 23, 42, 0.9)', 
                  borderColor: 'rgba(255,255,255,0.1)',
                  borderRadius: '8px',
                  color: '#fff',
                  fontSize: '11px'
                }}
              />
              <Area type="monotone" dataKey="quality" stroke="#10b981" fillOpacity={1} strokeWidth={2} fill="url(#colorQuality)" name="Quality Score" />
              <Area type="monotone" dataKey="complexity" stroke="#3b82f6" fillOpacity={1} strokeWidth={2} fill="url(#colorComplexity)" name="Complexity Index" />
            </AreaChart>
          </ResponsiveContainer>
          )}
        </div>
      </div>
    </div>
  );
};

export default MetricsDashboard;
