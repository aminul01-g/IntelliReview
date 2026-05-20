import React, { useState } from 'react'
import { useNavigate, Link } from 'react-router-dom'
import { LineChart, Line, ResponsiveContainer, Tooltip, CartesianGrid, XAxis, YAxis } from 'recharts'
import { Activity, Clock, ShieldAlert, GitMerge, Zap, Plus, UploadCloud, CheckCircle, AlertTriangle, FileText } from 'lucide-react'
import { useQuery } from '@tanstack/react-query'
import { api } from '@/lib/api'
import { OnboardingWizard } from '@/components/ui/OnboardingWizard'

const MetricCard = ({ title, value, icon: Icon, data, dataKey, color, trend, subtitle }: any) => (
  <div className="bg-card border border-border rounded-xl p-5 flex flex-col gap-4 shadow-sm hover:shadow-md transition-shadow group">
     <div className="flex items-center justify-between">
        <div className="flex items-center gap-2 text-muted-foreground font-medium text-sm tracking-wide bg-muted/30 px-3 py-1.5 rounded-full border border-border/50 group-hover:bg-muted/50 transition-colors">
           <Icon className="h-4 w-4" />
           {title}
        </div>
        {trend !== undefined && (
          <div className={`text-xs font-bold ${trend > 0 ? 'text-green-500 bg-green-500/10' : trend < 0 ? 'text-destructive bg-destructive/10' : 'text-muted-foreground bg-muted'} px-2 py-0.5 rounded-md shrink-0`}>
             {trend > 0 ? '↑' : trend < 0 ? '↓' : ''} {Math.abs(trend)}%
          </div>
        )}
     </div>
     
     <div className="flex items-end justify-between gap-4 mt-2">
        <div className="flex flex-col">
          <div className="text-4xl font-bold tracking-tight text-foreground">
            {value}
          </div>
          {subtitle && <div className="text-xs text-muted-foreground mt-1">{subtitle}</div>}
        </div>
        {data && data.length > 0 && (
          <div className="h-16 w-32 shrink-0">
            <ResponsiveContainer width="100%" height="100%">
              <LineChart data={data}>
                <Line 
                  type="monotone" 
                  dataKey={dataKey} 
                  stroke={color} 
                  strokeWidth={3} 
                  dot={false}
                  isAnimationActive={true}
                />
                <Tooltip 
                  contentStyle={{ backgroundColor: 'hsl(var(--background))', borderColor: 'hsl(var(--border))', borderRadius: '0.5rem', fontSize: '12px' }}
                  itemStyle={{ color: 'hsl(var(--foreground))' }}
                  cursor={{ stroke: 'hsl(var(--border))', strokeWidth: 1, strokeDasharray: '4 4' }}
                  labelStyle={{ display: 'none' }}
                />
              </LineChart>
            </ResponsiveContainer>
          </div>
        )}
     </div>
  </div>
)

export function Dashboard() {
  const navigate = useNavigate()

  // Queries
  const { data: userMetrics, isLoading: loadingUser } = useQuery({
    queryKey: ['userMetrics'],
    queryFn: async () => { const res = await api.get('/metrics/user'); return res.data; }
  });

  const { data: teamMetrics, isLoading: loadingTeam } = useQuery({
    queryKey: ['teamMetrics'],
    queryFn: async () => { const res = await api.get('/metrics/team'); return res.data; }
  });

  const { data: trends, isLoading: loadingTrends } = useQuery({
    queryKey: ['trends'],
    queryFn: async () => { const res = await api.get('/metrics/trends'); return res.data; }
  });

  const { data: queueStatus } = useQuery({
    queryKey: ['queueStatusDashboard'],
    queryFn: async () => { const res = await api.get('/queue_status/status'); return res.data; },
    refetchInterval: 30000
  });

  const { data: recentAnalyses } = useQuery({
    queryKey: ['recentAnalyses'],
    queryFn: async () => { const res = await api.get('/analysis/history?limit=5'); return res.data; }
  });

  const [onboardingDismissed, setOnboardingDismissed] = useState(() => {
    try { return localStorage.getItem('ir_onboarding_done') === '1' } catch { return false }
  })

  const handleDismissOnboarding = () => {
    setOnboardingDismissed(true)
    try { localStorage.setItem('ir_onboarding_done', '1') } catch {}
  }

  if (loadingUser || loadingTeam || loadingTrends) {
    return <div className="p-8 text-center text-muted-foreground animate-pulse">Loading dashboard metrics...</div>;
  }

  // Derived Data
  const healthData = (trends || []).map((t: any) => ({ name: t.date, score: t.count }));
  const totalAnalyses = userMetrics?.total_analyses ?? 0;
  
  // Health Score (0-100)
  const healthScore = totalAnalyses > 0 ? Math.min(100, 50 + totalAnalyses * 5) : null;
  
  // TDR Calculation (simplified mock for now)
  const techDebtHours = userMetrics?.technical_debt_hours ?? 0;
  const techDebtRatio = totalAnalyses > 0 ? Math.min(100, (techDebtHours / (totalAnalyses * 10)) * 100).toFixed(1) : '0';

  const showOnboarding = totalAnalyses === 0 && !onboardingDismissed;

  return (
    <div className="space-y-8 animate-in fade-in duration-500">
      <div className="flex flex-col md:flex-row md:items-center justify-between gap-4">
        <div>
          <h1 className="text-3xl font-bold tracking-tight mb-2 text-foreground">Command Center</h1>
          <p className="text-muted-foreground text-lg">High-level telemetry overview and system health trajectory.</p>
        </div>
        <div className="flex items-center gap-3">
          <button onClick={() => navigate('/review')} className="flex items-center gap-2 bg-primary text-primary-foreground hover:bg-primary/90 px-4 py-2 rounded-lg font-medium text-sm transition-colors">
            <Plus size={16} /> New Analysis
          </button>
          <button onClick={() => navigate('/upload')} className="flex items-center gap-2 bg-muted text-foreground hover:bg-muted/80 px-4 py-2 rounded-lg font-medium text-sm transition-colors">
            <UploadCloud size={16} /> Upload Project
          </button>
          <button onClick={() => navigate('/history')} className="flex items-center gap-2 bg-muted text-foreground hover:bg-muted/80 px-4 py-2 rounded-lg font-medium text-sm transition-colors">
            <FileText size={16} /> View All History
          </button>
        </div>
      </div>

      {showOnboarding && (
        <OnboardingWizard
          onDismiss={handleDismissOnboarding}
          onTryReview={() => {
            handleDismissOnboarding()
            navigate('/review')
          }}
        />
      )}

      {/* 6 Metric Cards */}
      <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-6">
         <MetricCard 
           title="Health Score" 
           value={healthScore !== null ? `${healthScore}/100` : '--/100'}
           icon={Activity} 
           data={healthData} 
           dataKey="score" 
           color="hsl(var(--primary))" 
           trend={totalAnalyses > 0 ? 5 : 0} 
         />
         <MetricCard 
           title="Tech Debt Ratio (TDR)" 
           value={`${techDebtRatio}%`}
           icon={Clock} 
           data={[]} 
           color="hsl(var(--destructive))" 
           subtitle="Estimated effort vs total lines"
         />
         <div className="bg-card border border-border rounded-xl p-5 flex flex-col gap-4 shadow-sm hover:shadow-md transition-shadow group">
            <div className="flex items-center gap-2 text-muted-foreground font-medium text-sm tracking-wide bg-muted/30 px-3 py-1.5 rounded-full border border-border/50 max-w-fit">
               <ShieldAlert className="h-4 w-4" /> Total Issues Found
            </div>
            <div className="text-4xl font-bold tracking-tight text-foreground flex items-center justify-between mt-2">
               {teamMetrics?.issue_distribution ? Number(Object.values(teamMetrics.issue_distribution).reduce((a: any, b: any) => a + b, 0)) : 0}
               <span className="text-sm font-normal text-muted-foreground ml-2 text-right">Last 30 days</span>
            </div>
         </div>
         <div className="bg-card border border-border rounded-xl p-5 flex flex-col gap-4 shadow-sm hover:shadow-md transition-shadow group">
            <div className="flex items-center gap-2 text-muted-foreground font-medium text-sm tracking-wide bg-muted/30 px-3 py-1.5 rounded-full border border-border/50 max-w-fit">
               <FileText className="h-4 w-4" /> Active Projects
            </div>
            <div className="text-4xl font-bold tracking-tight text-foreground flex items-center justify-between mt-2">
               {teamMetrics?.total_members ?? 1}
               <span className="text-sm font-normal text-muted-foreground ml-2 text-right">Last 7 days</span>
            </div>
         </div>
         <div className="bg-card border border-border rounded-xl p-5 flex flex-col gap-4 shadow-sm hover:shadow-md transition-shadow group">
            <div className="flex items-center gap-2 text-muted-foreground font-medium text-sm tracking-wide bg-muted/30 px-3 py-1.5 rounded-full border border-border/50 max-w-fit">
               <Activity className="h-4 w-4" /> Queue Pending
            </div>
            <div className="text-4xl font-bold tracking-tight text-foreground flex items-center justify-between mt-2">
               {queueStatus?.total_pending ?? 0}
               <span className="text-sm font-normal text-muted-foreground ml-2 text-right">Celery Tasks</span>
            </div>
         </div>
         <div className="bg-card border border-border rounded-xl p-5 flex flex-col gap-4 shadow-sm hover:shadow-md transition-shadow group">
            <div className="flex items-center gap-2 text-muted-foreground font-medium text-sm tracking-wide bg-muted/30 px-3 py-1.5 rounded-full border border-border/50 max-w-fit">
               <Zap className="h-4 w-4" /> LLM API Status
            </div>
            <div className="text-xl font-bold tracking-tight text-foreground flex items-center gap-3 mt-2">
               {queueStatus?.health === 'red' ? (
                 <><AlertTriangle className="text-destructive h-8 w-8" /> Degraded</>
               ) : queueStatus?.health === 'yellow' ? (
                 <><AlertTriangle className="text-amber-500 h-8 w-8" /> Slow</>
               ) : (
                 <><CheckCircle className="text-emerald-500 h-8 w-8" /> Operational</>
               )}
            </div>
         </div>
      </div>
      
      <div className="grid grid-cols-1 lg:grid-cols-3 gap-6">
        <div className="lg:col-span-2 border border-border rounded-xl bg-card p-6 shadow-sm hover:shadow-md transition-shadow">
           <h3 className="font-semibold text-lg mb-6 tracking-tight flex items-center gap-3">
             <Activity className="h-5 w-5 text-primary" />
             Health Trend (Last 30 Days)
           </h3>
           {healthData.length > 0 ? (
             <div className="h-[300px] w-full">
               <ResponsiveContainer width="100%" height="100%">
                 <LineChart data={healthData}>
                   <CartesianGrid strokeDasharray="3 3" vertical={false} stroke="hsl(var(--border))" />
                   <XAxis dataKey="name" stroke="hsl(var(--muted-foreground))" fontSize={12} tickLine={false} axisLine={false} />
                   <YAxis stroke="hsl(var(--muted-foreground))" fontSize={12} tickLine={false} axisLine={false} />
                   <Line 
                     type="monotone" 
                     dataKey="score" 
                     stroke="hsl(var(--primary))" 
                     strokeWidth={3} 
                     dot={{ r: 4, strokeWidth: 2 }}
                     activeDot={{ r: 6 }}
                     isAnimationActive={true}
                   />
                   <Tooltip 
                     contentStyle={{ backgroundColor: 'hsl(var(--background))', borderColor: 'hsl(var(--border))', borderRadius: '0.5rem', fontSize: '12px' }}
                     itemStyle={{ color: 'hsl(var(--primary))' }}
                   />
                 </LineChart>
               </ResponsiveContainer>
             </div>
           ) : (
             <div className="h-[300px] w-full flex items-center justify-center border-2 border-dashed border-border/50 rounded-lg bg-muted/5 text-muted-foreground">
                Upload a project or run an analysis to see activity trends.
             </div>
           )}
        </div>
        <div className="border border-border rounded-xl bg-card p-6 shadow-sm hover:shadow-md transition-shadow overflow-hidden flex flex-col">
           <h3 className="font-semibold text-lg mb-4 tracking-tight flex items-center justify-between">
             <div className="flex items-center gap-3">
               <Clock className="h-5 w-5 text-primary" />
               Recent Analyses
             </div>
           </h3>
           <div className="flex-1 overflow-y-auto pr-2 space-y-3">
             {recentAnalyses && recentAnalyses.length > 0 ? (
               recentAnalyses.map((analysis: any) => (
                 <div key={analysis.analysis_id} onClick={() => navigate(`/history`)} className="p-3 rounded-lg border border-border/50 bg-muted/20 hover:bg-muted/50 cursor-pointer transition-colors">
                   <div className="flex justify-between items-center mb-1">
                     <span className="font-medium text-sm truncate">{analysis.file_path || analysis.language}</span>
                     <span className={`text-[10px] px-2 py-0.5 rounded-full ${analysis.status === 'completed' ? 'bg-green-500/10 text-green-500' : 'bg-amber-500/10 text-amber-500'}`}>
                       {analysis.status}
                     </span>
                   </div>
                   <div className="flex justify-between text-xs text-muted-foreground">
                     <span>{new Date(analysis.analyzed_at).toLocaleDateString()}</span>
                     <span>{analysis.suggestions_count} issues</span>
                   </div>
                 </div>
               ))
             ) : (
               <div className="h-full flex items-center justify-center text-sm text-muted-foreground">
                 No recent analyses.
               </div>
             )}
           </div>
           <div className="pt-4 mt-auto border-t border-border/50">
             <button onClick={() => navigate('/history')} className="w-full text-center text-sm text-primary hover:underline">
               View All Activity
             </button>
           </div>
        </div>
      </div>
    </div>
  )
}
