import React, { useState, useMemo } from 'react'
import {
  LineChart, Line, BarChart, Bar, AreaChart, Area,
  XAxis, YAxis, CartesianGrid, Tooltip, Legend,
  ResponsiveContainer, Cell,
} from 'recharts'
import * as RechartAll from 'recharts'
const ReferenceLine = (RechartAll as any).ReferenceLine
import { useQuery, useMutation } from '@tanstack/react-query'
import { api } from '@/lib/api'
import * as LucideIcons from 'lucide-react'

const { Activity, Shield, GitBranch, TrendingUp, Layers, Zap, Target, ArrowRight, Brain, Grid3X3, Lightbulb, Send, Info, LayoutGrid, List, Search, ShieldAlert, CheckCircle } = LucideIcons as any

// ── Threshold Sweep Visualization ──────────────────────────────────────

const ThresholdSweepChart = () => {
  const { data, isLoading } = useQuery({
    queryKey: ['thresholdSweep'],
    queryFn: async () => {
      const res = await api.get('/research/threshold-sweep')
      return res.data
    },
  })

  const [selectedThreshold, setSelectedThreshold] = useState(0.85)

  const selectedPoint = useMemo(() => {
    if (!data?.sweep_data || data.sweep_data.length === 0) return null
    return data.sweep_data.reduce((closest: any, point: any) =>
      Math.abs(point.threshold - selectedThreshold) < Math.abs(closest.threshold - selectedThreshold)
        ? point : closest
    , data.sweep_data[0])
  }, [data, selectedThreshold])

  if (isLoading) {
    return (
      <div className="bg-card border border-border rounded-xl p-6 shadow-sm">
        <div className="h-[400px] flex items-center justify-center text-muted-foreground animate-pulse">
          <Activity className="h-6 w-6 mr-2" /> Loading threshold sweep data...
        </div>
      </div>
    )
  }

  const sweepData = data?.sweep_data || []

  return (
    <div className="bg-card border border-border rounded-xl p-6 shadow-sm">
      <div className="flex items-center justify-between mb-6">
        <div>
          <h3 className="text-lg font-semibold tracking-tight flex items-center gap-2">
            <Target className="h-5 w-5 text-primary" />
            Confidence Router — Threshold Sweep
          </h3>
          <p className="text-sm text-muted-foreground mt-1">
            Precision / Recall / F1 as a function of the conclusive threshold
          </p>
        </div>
        <div className="text-right">
          <div className="text-xs text-muted-foreground">Optimal F1</div>
          <div className="text-lg font-bold text-primary">
            τ = {data?.optimal_threshold ?? '—'} <span className="text-sm font-normal text-muted-foreground">(F1 = {typeof data?.optimal_f1 === 'number' ? data.optimal_f1.toFixed(4) : (data?.optimal_f1 ?? '—')})</span>
          </div>
        </div>
      </div>

      {/* Interactive slider */}
      <div className="mb-6 p-4 bg-muted/30 rounded-lg border border-border/50">
        <div className="flex items-center justify-between mb-2">
          <label className="text-sm font-medium text-foreground">Threshold: <span className="text-primary font-bold">{selectedThreshold.toFixed(2)}</span></label>
          <div className="flex items-center gap-4 text-xs text-muted-foreground">
            {selectedPoint && (
              <>
                <span>Precision: <strong className="text-foreground">{typeof selectedPoint.precision === 'number' ? (selectedPoint.precision * 100).toFixed(1) : '0'}%</strong></span>
                <span>Recall: <strong className="text-foreground">{typeof selectedPoint.recall === 'number' ? (selectedPoint.recall * 100).toFixed(1) : '0'}%</strong></span>
                <span>F1: <strong className="text-primary">{typeof selectedPoint.f1 === 'number' ? (selectedPoint.f1 * 100).toFixed(1) : '0'}%</strong></span>
                <span>Conclusive: <strong className="text-green-500">{selectedPoint.conclusive_count ?? 0}</strong></span>
                <span>→ LLM: <strong className="text-orange-400">{selectedPoint.llm_count ?? 0}</strong></span>
              </>
            )}
          </div>
        </div>
        <input
          type="range"
          min="0"
          max="1"
          step="0.05"
          value={selectedThreshold}
          onChange={(e) => setSelectedThreshold(parseFloat(e.target.value))}
          className="w-full h-2 bg-muted rounded-lg appearance-none cursor-pointer accent-primary"
        />
        <div className="flex justify-between text-[10px] text-muted-foreground mt-1">
          <span>0.0 (all → LLM)</span>
          <span>1.0 (all conclusive)</span>
        </div>
      </div>

      {/* Chart */}
      <div className="h-[300px] w-full">
        <ResponsiveContainer width="100%" height="100%">
          <LineChart data={sweepData} margin={{ top: 5, right: 20, left: -10, bottom: 5 }}>
            <CartesianGrid strokeDasharray="3 3" vertical={false} stroke="hsl(var(--border))" opacity={0.4} />
            <XAxis
              dataKey="threshold"
              axisLine={false}
              tickLine={false}
              tick={{ fill: 'hsl(var(--muted-foreground))', fontSize: 11 }}
              label={{ value: 'Conclusive Threshold (τ)', position: 'insideBottom', offset: -5, style: { fill: 'hsl(var(--muted-foreground))', fontSize: 11 } }}
            />
            <YAxis
              domain={[0, 1]}
              axisLine={false}
              tickLine={false}
              tick={{ fill: 'hsl(var(--muted-foreground))', fontSize: 11 }}
              tickFormatter={(v: number) => `${(v * 100).toFixed(0)}%`}
            />
            <Tooltip
              contentStyle={{ backgroundColor: 'hsl(var(--card))', borderColor: 'hsl(var(--border))', borderRadius: '0.5rem' }}
              formatter={(value: number, name: string) => [`${(value * 100).toFixed(1)}%`, name]}
              labelFormatter={(label: number) => `Threshold: ${label}`}
            />
            <Legend wrapperStyle={{ paddingTop: '12px', fontSize: '12px' }} />
            <ReferenceLine x={selectedThreshold} stroke="hsl(var(--primary))" strokeDasharray="3 3" strokeWidth={2} />
            <ReferenceLine x={data?.optimal_threshold} stroke="#10b981" strokeDasharray="5 5" strokeWidth={1} />
            <Line type="monotone" name="Precision" dataKey="precision" stroke="#3b82f6" strokeWidth={2.5} dot={false} activeDot={{ r: 5 }} />
            <Line type="monotone" name="Recall" dataKey="recall" stroke="#f97316" strokeWidth={2.5} dot={false} activeDot={{ r: 5 }} />
            <Line type="monotone" name="F1 Score" dataKey="f1" stroke="#10b981" strokeWidth={3} dot={false} activeDot={{ r: 6 }} />
          </LineChart>
        </ResponsiveContainer>
      </div>

      {/* Stats row */}
      <div className="grid grid-cols-3 gap-4 mt-6">
        <div className="p-3 bg-muted/30 rounded-lg border border-border/50 text-center">
          <p className="text-xs text-muted-foreground">Total Findings</p>
          <p className="text-xl font-bold text-foreground">{String(data?.total_findings ?? 0)}</p>
        </div>
        <div className="p-3 bg-muted/30 rounded-lg border border-border/50 text-center">
          <p className="text-xs text-muted-foreground">Labeled Valid</p>
          <p className="text-xl font-bold text-green-500">{String(data?.labeled_count ?? 0)}</p>
        </div>
        <div className="p-3 bg-muted/30 rounded-lg border border-border/50 text-center">
          <p className="text-xs text-muted-foreground">Cost Savings at τ={selectedThreshold}</p>
          <p className="text-xl font-bold text-primary">
            {selectedPoint ? `$${selectedPoint.simulated_cost.toFixed(2)}` : '—'}
          </p>
        </div>
      </div>
    </div>
  )
}

// ── Ablation Study Chart ───────────────────────────────────────────────

const AblationStudyChart = () => {
  const { data, isLoading } = useQuery({
    queryKey: ['ablationStudy'],
    queryFn: async () => {
      const res = await api.get('/research/ablation-study')
      return res.data
    },
  })

  if (isLoading) {
    return (
      <div className="bg-card border border-border rounded-xl p-6 shadow-sm">
        <div className="h-[350px] flex items-center justify-center text-muted-foreground animate-pulse">
          <Layers className="h-6 w-6 mr-2" /> Loading ablation data...
        </div>
      </div>
    )
  }

  const ablationData = data?.ablation_data || []
  const COLORS = ['#6366f1', '#8b5cf6', '#ef4444', '#f97316', '#10b981']

  return (
    <div className="bg-card border border-border rounded-xl p-6 shadow-sm">
      <div className="flex items-center justify-between mb-6">
        <div>
          <h3 className="text-lg font-semibold tracking-tight flex items-center gap-2">
            <Layers className="h-5 w-5 text-primary" />
            Ablation Study — Component Contribution
          </h3>
          <p className="text-sm text-muted-foreground mt-1">
            Marginal contribution of each pipeline stage to total issue detection
          </p>
        </div>
        <div className="text-right">
          <div className="text-xs text-muted-foreground">Total Issues</div>
          <div className="text-lg font-bold text-foreground">{data?.total_issues ?? 0}</div>
        </div>
      </div>

      <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
        {/* Cumulative bar chart */}
        <div className="h-[300px]">
          <ResponsiveContainer width="100%" height="100%">
            <BarChart data={ablationData} margin={{ top: 10, right: 10, left: -10, bottom: 40 }}>
              <CartesianGrid strokeDasharray="3 3" vertical={false} stroke="hsl(var(--border))" opacity={0.4} />
              <XAxis
                dataKey="component"
                axisLine={false}
                tickLine={false}
                tick={{ fill: 'hsl(var(--muted-foreground))', fontSize: 9 }}
                angle={-20}
                textAnchor="end"
              />
              <YAxis axisLine={false} tickLine={false} tick={{ fill: 'hsl(var(--muted-foreground))', fontSize: 11 }} />
              <Tooltip
                contentStyle={{ backgroundColor: 'hsl(var(--card))', borderColor: 'hsl(var(--border))', borderRadius: '0.5rem' }}
              />
              <Bar dataKey="cumulative_issues" name="Cumulative Issues" radius={[4, 4, 0, 0]}>
                {ablationData.map((_: any, index: number) => (
                  <Cell key={`cell-${index}`} fill={COLORS[index % COLORS.length]} />
                ))}
              </Bar>
            </BarChart>
          </ResponsiveContainer>
        </div>

        {/* Component details */}
        <div className="space-y-3">
          {ablationData.map((item: any, idx: number) => (
            <div key={idx} className="p-3 rounded-lg border border-border/50 bg-muted/20 hover:bg-muted/30 transition-colors">
              <div className="flex items-center justify-between mb-1">
                <div className="flex items-center gap-2">
                  <div className="h-3 w-3 rounded-full" style={{ backgroundColor: COLORS[idx % COLORS.length] }} />
                  <span className="text-sm font-medium text-foreground">{String(item.component)}</span>
                </div>
                <div className="flex items-center gap-3 text-xs">
                  <span className="text-muted-foreground">+{item.marginal_issues} issues</span>
                  {item.unique_cwes > 0 && (
                    <span className="text-primary font-medium">{item.unique_cwes} CWEs</span>
                  )}
                  <span className="text-muted-foreground font-mono">conf: {String(item.avg_confidence)}</span>
                </div>
              </div>
              <p className="text-xs text-muted-foreground">{item.description}</p>
              {item.examples?.length > 0 && (
                <div className="mt-1.5 flex flex-wrap gap-1">
                  {item.examples.map((ex: string, i: number) => (
                    <span key={i} className="text-[10px] px-1.5 py-0.5 rounded bg-muted border border-border/50 text-muted-foreground">
                      {ex}
                    </span>
                  ))}
                </div>
              )}
            </div>
          ))}
        </div>
      </div>
    </div>
  )
}

// ── Pattern Analysis Visualization ──────────────────────────────────────

const PatternAnalysis = () => {
  const { data, isLoading } = useQuery({
    queryKey: ['patternAnalysis'],
    queryFn: async () => {
      const res = await api.get('/research/pattern-analysis')
      return res.data
    },
  })

  if (isLoading) return null

  return (
    <div className="bg-card border border-border rounded-xl p-6 shadow-sm">
      <div className="flex items-center justify-between mb-6">
        <div className="flex items-center gap-2">
          <Brain className="h-5 w-5 text-primary" />
          <h3 className="text-lg font-semibold tracking-tight">Pattern Analysis & AI Rules</h3>
        </div>
        <div className="text-right">
          <span className="text-xs font-mono bg-primary/10 text-primary px-2 py-1 rounded border border-primary/20">
            Model: {data?.model_used || 'N/A'}
          </span>
        </div>
      </div>

      <div className="grid grid-cols-1 lg:grid-cols-3 gap-6">
        <div className="lg:col-span-2">
          <div className="prose prose-invert max-w-none p-4 bg-muted/30 rounded-lg border border-border/50 text-sm leading-relaxed">
            <div className="whitespace-pre-wrap text-foreground/90">{typeof data?.deduced_rules === 'string' ? data.deduced_rules : JSON.stringify(data?.deduced_rules)}</div>
          </div>
        </div>
        <div className="space-y-4">
          <h4 className="text-xs font-bold text-muted-foreground uppercase tracking-wider">Telemetry Statistics</h4>
          <div className="space-y-2">
            {Object.entries(data?.raw_telemetry || {}).map(([key, value]: [string, any]) => (
              <div key={key} className="flex items-center justify-between p-2 rounded-md bg-muted/20 border border-border/40">
                <span className="text-xs text-muted-foreground capitalize">{key.replace(/_/g, ' ')}</span>
                <span className="text-xs font-mono font-bold text-foreground">
                  {typeof value === 'object' && value !== null ? JSON.stringify(value) : String(value)}
                </span>
              </div>
            ))}
          </div>
        </div>
      </div>
    </div>
  )
}

// ── Tech Debt Heatmap Visualization ──────────────────────────────────────

const TechDebtHeatmap = () => {
  const { data, isLoading, error } = useQuery({
    queryKey: ['techDebtHeatmap'],
    queryFn: async () => {
      const res = await api.get('/research/tech-debt-heatmap')
      return res.data
    },
  })

  const [searchTerm, setSearchTerm] = useState('')
  const [viewMode, setViewMode] = useState<'grid' | 'list'>('grid')
  const [selectedFile, setSelectedFile] = useState<string | null>(null)

  // Loading skeleton state
  if (isLoading) {
    return (
      <div className="bg-card/40 backdrop-blur-xl border border-border/50 rounded-2xl p-6 shadow-xl animate-pulse">
        <div className="flex items-center justify-between mb-8">
          <div className="flex items-center gap-3">
            <div className="h-6 w-6 rounded-lg bg-muted animate-pulse" />
            <div className="space-y-2">
              <div className="h-5 w-40 bg-muted rounded animate-pulse" />
              <div className="h-3 w-64 bg-muted rounded animate-pulse" />
            </div>
          </div>
          <div className="h-8 w-24 bg-muted rounded animate-pulse" />
        </div>
        <div className="grid grid-cols-2 sm:grid-cols-3 md:grid-cols-4 lg:grid-cols-5 gap-3">
          {Array.from({ length: 10 }).map((_, i) => (
            <div key={i} className="h-20 bg-muted/60 rounded-xl border border-border/20" />
          ))}
        </div>
      </div>
    )
  }

  if (error) {
    const AlertTriangle = LucideIcons.AlertTriangle || Activity
    return (
      <div className="bg-card border border-destructive/20 rounded-2xl p-6 shadow-md text-center">
        <AlertTriangle className="h-10 w-10 text-destructive mx-auto mb-3" />
        <h3 className="text-lg font-semibold text-foreground">Failed to load heatmap</h3>
        <p className="text-sm text-muted-foreground mt-1">Please check your connection and try again.</p>
      </div>
    )
  }

  const heatmapEntries = Object.entries(data?.heatmap || {})
  const totalDebt = data?.total_debt_score || 0
  const maxScore = heatmapEntries.length > 0 ? Math.max(...heatmapEntries.map(([_, s]: any) => s)) : 1

  // Filter entries based on search
  const filteredEntries = heatmapEntries.filter(([filePath]) =>
    filePath.toLowerCase().includes(searchTerm.toLowerCase())
  )

  // Auto-select the first file on initial load if none is selected
  const activeFile = selectedFile || (filteredEntries.length > 0 ? filteredEntries[0][0] : null)
  const activeScore = activeFile ? (data?.heatmap[activeFile] || 0) : 0

  // Severity categorization helper
  const getSeverityTier = (score: number) => {
    if (score >= 35) return { label: 'Critical', color: 'text-rose-400 bg-rose-500/10 border-rose-500/20', fill: 'rgba(244, 63, 94, 0.25)', border: 'border-rose-500/50', glow: 'shadow-[0_0_15px_rgba(244,63,94,0.15)] hover:shadow-[0_0_20px_rgba(244,63,94,0.35)] hover:scale-[1.02] cursor-pointer' }
    if (score >= 20) return { label: 'High', color: 'text-orange-400 bg-orange-500/10 border-orange-500/20', fill: 'rgba(249, 115, 22, 0.2)', border: 'border-orange-500/40', glow: 'shadow-[0_0_10px_rgba(249,115,22,0.1)] hover:shadow-[0_0_15px_rgba(249,115,22,0.25)] hover:scale-[1.02] cursor-pointer' }
    if (score >= 10) return { label: 'Medium', color: 'text-amber-400 bg-amber-500/10 border-amber-500/20', fill: 'rgba(245, 158, 11, 0.15)', border: 'border-amber-500/30', glow: 'hover:shadow-[0_0_10px_rgba(245,158,11,0.15)] hover:scale-[1.02] cursor-pointer' }
    return { label: 'Low', color: 'text-emerald-400 bg-emerald-500/10 border-emerald-500/20', fill: 'rgba(16, 185, 129, 0.1)', border: 'border-emerald-500/20', glow: 'hover:scale-[1.02] cursor-pointer' }
  }

  // Action suggestions based on file type and debt score
  const getRefactoringRecommendations = (file: string, score: number) => {
    const list = []
    if (score >= 35) {
      list.push("⚠️ Critical architectural bottleneck. Immediate split recommended.")
      list.push("🔥 Extract complex logical branches into smaller utility methods.")
      list.push("🎯 Implement comprehensive integration unit tests to secure refactoring.")
    } else if (score >= 20) {
      list.push("⚡ High complexity score. Decouple nested helper functions.")
      list.push("📝 Refactor magic numbers and duplicate conditional flows.")
    } else {
      list.push("🌱 Code is healthy. Minor style updates or docstring additions.")
    }
    
    if (file.endsWith('.tsx') || file.endsWith('.js')) {
      list.push("⚛️ Split massive React sub-sections into dedicated standalone components.")
    } else if (file.endsWith('.py')) {
      list.push("🐍 Optimize database queries and prevent nested block statements.")
    }
    return list
  }

  const SearchIcon = Search || Activity
  const LayoutGridIcon = LayoutGrid || Grid3X3
  const ListIcon = List || Grid3X3
  const ShieldAlertIcon = ShieldAlert || Shield
  const CheckCircleIcon = CheckCircle || Zap

  return (
    <div className="bg-card/40 backdrop-blur-xl border border-border/50 rounded-2xl p-6 shadow-xl space-y-6">
      
      {/* Title Header */}
      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-4 pb-4 border-b border-border/30">
        <div className="flex items-center gap-3">
          <div className="p-2 rounded-xl bg-destructive/10 border border-destructive/20 text-destructive shadow-inner">
            <Grid3X3 className="h-5 w-5" />
          </div>
          <div>
            <h3 className="text-lg font-bold tracking-tight text-foreground">Technical Debt Heatmap</h3>
            <p className="text-xs text-muted-foreground mt-0.5">
              Visualizing file-level complexity weights and AI refactoring hotspots.
            </p>
          </div>
        </div>
        <div className="flex items-center gap-3 self-end sm:self-center">
          <div className="text-right">
            <div className="text-[10px] text-muted-foreground uppercase tracking-wider font-semibold">Total Debt Weight</div>
            <div className="text-xl font-black text-destructive tracking-tight filter drop-shadow-[0_0_8px_rgba(239,68,68,0.2)]">
              {totalDebt}
            </div>
          </div>
        </div>
      </div>

      {/* Control Bar */}
      <div className="flex flex-col md:flex-row gap-3 justify-between items-center bg-muted/20 p-3 rounded-xl border border-border/30">
        <div className="relative w-full md:w-80">
          <SearchIcon className="absolute left-3 top-2.5 h-4 w-4 text-muted-foreground" />
          <input
            type="text"
            placeholder="Filter files by path..."
            value={searchTerm}
            onChange={(e) => setSearchTerm(e.target.value)}
            className="w-full bg-card/50 border border-border/50 rounded-lg pl-9 pr-4 py-1.5 text-xs text-foreground placeholder-muted-foreground focus:ring-1 focus:ring-primary focus:border-primary outline-none transition-all"
          />
        </div>
        <div className="flex items-center gap-2 w-full md:w-auto justify-end">
          <div className="flex bg-card/60 p-1 rounded-lg border border-border/50">
            <button
              onClick={() => setViewMode('grid')}
              className={`p-1.5 rounded-md transition-all ${viewMode === 'grid' ? 'bg-primary text-primary-foreground shadow-sm' : 'text-muted-foreground hover:text-foreground'}`}
              title="Grid Heatmap"
            >
              <LayoutGridIcon className="h-3.5 w-3.5" />
            </button>
            <button
              onClick={() => setViewMode('list')}
              className={`p-1.5 rounded-md transition-all ${viewMode === 'list' ? 'bg-primary text-primary-foreground shadow-sm' : 'text-muted-foreground hover:text-foreground'}`}
              title="Rank List"
            >
              <ListIcon className="h-3.5 w-3.5" />
            </button>
          </div>
        </div>
      </div>

      {/* Heatmap Main Content */}
      <div className="grid grid-cols-1 xl:grid-cols-3 gap-6">
        
        {/* Heatmap Visual Matrix */}
        <div className="xl:col-span-2 space-y-4">
          {filteredEntries.length === 0 ? (
            <div className="flex flex-col items-center justify-center py-16 text-center border border-dashed border-border/40 rounded-xl bg-muted/5">
              <CheckCircleIcon className="h-10 w-10 text-muted-foreground/40 mb-3" />
              <p className="text-sm font-semibold text-muted-foreground">No matching hotspots found</p>
              <p className="text-xs text-muted-foreground/60 mt-1">Try refining your search term.</p>
            </div>
          ) : viewMode === 'grid' ? (
            <div className="grid grid-cols-2 sm:grid-cols-3 md:grid-cols-4 lg:grid-cols-5 gap-3 max-h-[360px] overflow-y-auto pr-1">
              {filteredEntries.map(([filePath, score]: [string, any]) => {
                const tier = getSeverityTier(score)
                const isActive = activeFile === filePath

                return (
                  <div
                    key={filePath}
                    onClick={() => setSelectedFile(filePath)}
                    className={`p-3.5 rounded-xl border flex flex-col justify-between h-[100px] transition-all relative overflow-hidden group ${tier.border} ${tier.glow} ${isActive ? 'ring-2 ring-primary border-primary bg-card scale-[1.02] shadow-[0_0_20px_rgba(99,102,241,0.15)]' : 'bg-muted/10'}`}
                    style={{
                      background: isActive ? undefined : `linear-gradient(135deg, hsl(var(--card)) 30%, ${tier.fill} 100%)`
                    }}
                  >
                    {/* Top Path Badge */}
                    <div className="text-[10px] font-bold font-mono text-foreground/90 truncate pr-1" title={filePath}>
                      {filePath.split('/').pop()}
                    </div>
                    
                    {/* Hover tooltip for relative path */}
                    <div className="absolute inset-x-0 bottom-0 bg-card/90 border-t border-border/40 p-1.5 translate-y-full group-hover:translate-y-0 transition-transform duration-200 text-[8px] font-mono text-muted-foreground truncate px-3">
                      {filePath}
                    </div>

                    {/* Bottom Status Info */}
                    <div className="flex items-end justify-between mt-2 z-10">
                      <span className={`text-[8px] font-semibold uppercase tracking-wider px-1.5 py-0.5 rounded border ${tier.color}`}>
                        {tier.label}
                      </span>
                      <span className="text-base font-black text-foreground font-mono tracking-tight leading-none">
                        {score}
                      </span>
                    </div>
                  </div>
                )
              })}
            </div>
          ) : (
            <div className="space-y-2 max-h-[360px] overflow-y-auto pr-1">
              {filteredEntries.map(([filePath, score]: [string, any], idx) => {
                const ratio = score / maxScore
                const tier = getSeverityTier(score)
                const isActive = activeFile === filePath

                return (
                  <div
                    key={filePath}
                    onClick={() => setSelectedFile(filePath)}
                    className={`p-3 rounded-xl border flex items-center justify-between gap-4 transition-all cursor-pointer ${isActive ? 'bg-card border-primary ring-1 ring-primary' : 'bg-muted/10 border-border/50 hover:bg-muted/20'}`}
                  >
                    <div className="flex items-center gap-3 min-w-0 flex-1">
                      <span className="text-xs font-bold font-mono text-muted-foreground w-6">
                        #{idx + 1}
                      </span>
                      <div className="min-w-0 flex-1">
                        <div className="text-xs font-mono text-foreground truncate font-medium" title={filePath}>
                          {filePath}
                        </div>
                        <div className="w-full bg-muted/40 h-1.5 rounded-full mt-1.5 overflow-hidden border border-border/20">
                          <div
                            className={`h-full rounded-full transition-all duration-500 ${score >= 35 ? 'bg-rose-500' : score >= 20 ? 'bg-orange-500' : score >= 10 ? 'bg-amber-500' : 'bg-emerald-500'}`}
                            style={{ width: `${ratio * 100}%` }}
                          />
                        </div>
                      </div>
                    </div>
                    <div className="flex items-center gap-3 shrink-0">
                      <span className={`text-[9px] font-semibold uppercase px-2 py-0.5 rounded-full border ${tier.color}`}>
                        {tier.label}
                      </span>
                      <span className="text-sm font-black text-foreground font-mono w-8 text-right">
                        {score}
                      </span>
                    </div>
                  </div>
                )
              })}
            </div>
          )}
        </div>

        {/* Dynamic Refactoring Inspector Pane */}
        <div className="xl:col-span-1">
          {activeFile ? (
            <div className="bg-card/60 border border-border/40 rounded-xl p-5 shadow-inner space-y-4 h-full flex flex-col justify-between animate-in fade-in slide-in-from-right duration-300">
              <div className="space-y-3">
                <div className="flex items-start justify-between gap-3">
                  <div>
                    <h4 className="text-xs font-bold text-muted-foreground uppercase tracking-widest">Selected Hotspot</h4>
                    <p className="text-sm font-bold font-mono text-foreground break-all mt-1 bg-muted/30 p-2 rounded border border-border/40 leading-relaxed shadow-sm">
                      {activeFile}
                    </p>
                  </div>
                </div>

                <div className="grid grid-cols-2 gap-3 pt-2">
                  <div className="p-3 bg-muted/20 border border-border/30 rounded-lg text-center">
                    <span className="text-[10px] text-muted-foreground block uppercase">Debt Score</span>
                    <span className="text-lg font-black text-foreground font-mono">{activeScore}</span>
                  </div>
                  <div className="p-3 bg-muted/20 border border-border/30 rounded-lg text-center flex flex-col justify-center items-center">
                    <span className="text-[10px] text-muted-foreground block uppercase mb-1">Debt Share</span>
                    <span className="text-xs font-bold text-destructive font-mono">
                      {totalDebt > 0 ? ((activeScore / totalDebt) * 100).toFixed(1) : 0}%
                    </span>
                  </div>
                </div>

                <div className="space-y-2 pt-2">
                  <span className="text-[10px] font-bold text-muted-foreground uppercase tracking-wider block">AI Remediation Plan</span>
                  <div className="space-y-2">
                    {getRefactoringRecommendations(activeFile, activeScore).map((rec, i) => (
                      <div key={i} className="flex gap-2 text-xs text-foreground/80 leading-relaxed p-2 rounded bg-muted/10 border border-border/30">
                        <span className="text-primary mt-0.5">•</span>
                        <span>{rec}</span>
                      </div>
                    ))}
                  </div>
                </div>
              </div>

              <div className="pt-4 border-t border-border/30 text-[10px] text-muted-foreground/60 flex items-center justify-between mt-auto">
                <span className="flex items-center gap-1">
                  <ShieldAlertIcon className="h-3 w-3 text-primary" /> Active Monitoring
                </span>
                <span>Refactor Priority: <strong className="text-destructive font-extrabold">{activeScore >= 35 ? 'CRITICAL' : activeScore >= 20 ? 'HIGH' : activeScore >= 10 ? 'MEDIUM' : 'LOW'}</strong></span>
              </div>
            </div>
          ) : (
            <div className="bg-card/20 border border-border/30 rounded-xl p-6 h-full flex flex-col items-center justify-center text-center text-muted-foreground italic">
              <Info className="h-8 w-8 text-muted-foreground/40 mb-2" />
              Select a file or grid block to view detailed telemetry metrics and AI refactoring advice.
            </div>
          )}
        </div>

      </div>

    </div>
  )
}

// ── Hypothesis Generator ───────────────────────────────────────────────

const HypothesisGenerator = () => {
  const [problem, setProblem] = useState('')
  const [context, setContext] = useState('')

  const hypothesisMutation = useMutation({
    mutationFn: async (payload: any) => {
      const res = await api.post('/research/hypothesize-fix', payload)
      return res.data
    },
  })

  const { data, isLoading, isSuccess } = hypothesisMutation

  return (
    <div className="bg-card border border-border rounded-xl p-6 shadow-sm">
      <div className="flex items-center gap-2 mb-6">
        <Lightbulb className="h-5 w-5 text-primary" />
        <h3 className="text-lg font-semibold tracking-tight">Architectural Hypothesis Generator</h3>
      </div>

      <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
        <div className="space-y-4">
          <div>
            <label className="text-xs font-medium text-muted-foreground mb-1 block">Problem Statement</label>
            <textarea
              className="w-full h-24 p-3 rounded-lg border border-border bg-muted/30 text-sm focus:ring-1 focus:ring-primary outline-none transition-all"
              placeholder="e.g. The database layer is tightly coupled with the API controllers..."
              value={problem}
              onChange={e => setProblem(e.target.value)}
            />
          </div>
          <div>
            <label className="text-xs font-medium text-muted-foreground mb-1 block">Code Context (Optional)</label>
            <textarea
              className="w-full h-32 p-3 rounded-lg border border-border bg-muted/30 text-sm focus:ring-1 focus:ring-primary outline-none transition-all"
              placeholder="Paste relevant snippets..."
              value={context}
              onChange={e => setContext(e.target.value)}
            />
          </div>
          <button
            onClick={() => {
              if (!problem) return alert('Problem statement is required');
              hypothesisMutation.mutate({ problem_statement: problem, context_code: context });
            }}
            className="w-full flex items-center justify-center gap-2 bg-primary text-primary-foreground hover:bg-primary/90 h-10 px-4 py-2 rounded-md font-medium text-sm transition-all"
          >
            <Send className="h-4 w-4" /> Generate Hypothesis
          </button>
        </div>

        <div className="p-4 rounded-lg bg-muted/30 border border-border/50 min-h-[300px]">
          {isLoading ? (
            <div className="flex items-center justify-center h-full text-muted-foreground animate-pulse text-sm">
              AI is hypothesizing a fix...
            </div>
          ) : isSuccess && data ? (
            <div className="space-y-6">
              <div>
                <h4 className="text-sm font-bold text-foreground mb-2 flex items-center gap-2">
                  <Zap className="h-4 w-4 text-primary" /> Proposed Change
                </h4>
                <div className="text-sm text-foreground/90 leading-relaxed italic p-3 rounded bg-card border border-border shadow-sm">
                  "{typeof data.hypothesis === 'string' ? data.hypothesis : JSON.stringify(data.hypothesis)}"
                </div>
              </div>
              <div>
                <h4 className="text-sm font-bold text-foreground mb-2">Suggested Implementation Steps</h4>
                <div className="space-y-2">
                  { (Array.isArray(data.suggested_steps) ? data.suggested_steps : []).map((step: string, i: number) => (
                    <div key={i} className="flex items-start gap-3 p-2 rounded bg-card border border-border/50 text-xs text-foreground/80">
                      <div className="flex-shrink-0 w-4 h-4 rounded-full bg-primary/20 text-primary flex items-center justify-center font-bold text-[8px]">{i+1}</div>
                      <span>{step}</span>
                    </div>
                  ))}
                </div>
              </div>
              <div className="flex justify-between items-center pt-4 border-t border-border/50">
                <span className="text-[10px] text-muted-foreground">Confidence: {data.confidence * 100}%</span>
                <span className="text-xs font-bold text-primary">High Probability</span>
              </div>
            </div>
          ) : (
            <div className="flex items-center justify-center h-full text-muted-foreground text-sm italic text-center p-6">
              Submit a problem statement to generate an AI-powered architectural hypothesis.
            </div>
          )}
        </div>
      </div>
    </div>
  )
}

const PipelineArchitecture = () => {
  const { data, isLoading } = useQuery({
    queryKey: ['pipelineArchitecture'],
    queryFn: async () => {
      const res = await api.get('/research/pipeline-architecture')
      return res.data
    },
  })

  if (isLoading) return null

  const stages = data?.stages || []
  const typeColors: Record<string, string> = {
    source: 'border-blue-500/30 bg-blue-500/5',
    processor: 'border-purple-500/30 bg-purple-500/5',
    detector: 'border-orange-500/30 bg-orange-500/5',
    decision: 'border-yellow-500/30 bg-yellow-500/5',
    output: 'border-green-500/30 bg-green-500/5',
    learning: 'border-primary/30 bg-primary/5',
  }
  const typeIcons: Record<string, any> = {
    source: LucideIcons.FileCode || Zap,
    processor: Zap,
    detector: Shield,
    decision: GitBranch,
    output: Target,
    learning: TrendingUp,
  }

  return (
    <div className="bg-card border border-border rounded-xl p-6 shadow-sm">
      <h3 className="text-lg font-semibold tracking-tight flex items-center gap-2 mb-2">
        <Zap className="h-5 w-5 text-primary" />
        Analysis Pipeline Architecture
      </h3>
      <p className="text-sm text-muted-foreground mb-6">
        End-to-end flow from code input to reviewed output with feedback loop
      </p>

      <div className="flex flex-wrap items-start gap-3 justify-center">
        {stages.map((stage: any, idx: number) => {
          const Icon = typeIcons[stage.type] || Zap
          const colorClass = typeColors[stage.type] || 'border-border bg-muted/10'
          return (
            <React.Fragment key={stage.id}>
              <div className={`relative p-4 rounded-xl border-2 ${colorClass} min-w-[140px] max-w-[180px] text-center transition-all hover:scale-105 hover:shadow-md`}>
                <div className="flex justify-center mb-2">
                  {Icon && <Icon className="h-5 w-5 text-foreground/70" />}
                </div>
                <h4 className="text-xs font-bold text-foreground mb-1">{String(stage.name)}</h4>
                <p className="text-[10px] text-muted-foreground leading-tight">{String(stage.description)}</p>
                {stage.threshold && (
                  <div className="mt-2 text-[10px] font-mono text-primary">τ = {String(stage.threshold)}</div>
                )}
                {stage.detectors && (
                  <div className="mt-2 flex flex-wrap gap-0.5 justify-center">
                    {stage.detectors.slice(0, 3).map((d: string, i: number) => (
                      <span key={i} className="text-[8px] px-1 py-0.5 rounded bg-muted/50 border border-border/30 text-muted-foreground">{d}</span>
                    ))}
                  </div>
                )}
              </div>
              {idx < stages.length - 1 && (
                <div className="flex items-center self-center text-muted-foreground/40">
                  <ArrowRight className="h-4 w-4" />
                </div>
              )}
            </React.Fragment>
          )
        })}
      </div>
    </div>
  )
}

// ── Main Research Dashboard ────────────────────────────────────────────

export function ResearchDashboard() {
  return (
    <div className="space-y-8 animate-in fade-in duration-500">
      <div className="flex flex-col md:flex-row md:items-end justify-between gap-4">
        <div>
          <h1 className="text-3xl font-bold tracking-tight text-foreground">Research Dashboard</h1>
          <p className="text-muted-foreground text-lg mt-1">
            Thesis-grade visualizations of the confidence routing, ablation study, and pipeline architecture.
          </p>
        </div>
      </div>

      <div className="grid grid-cols-1 gap-8">
        <PipelineArchitecture />
        <div className="grid grid-cols-1 lg:grid-cols-2 gap-8">
          <ThresholdSweepChart />
          <PatternAnalysis />
        </div>
        <div className="grid grid-cols-1 lg:grid-cols-2 gap-8">
          <AblationStudyChart />
          <TechDebtHeatmap />
        </div>
        <HypothesisGenerator />
      </div>
    </div>
  )
}
