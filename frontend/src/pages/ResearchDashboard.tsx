import React, { useEffect, useState } from 'react';
import api from '../lib/api';
import MonacoEditor from '../components/MonacoEditor';
import { 
  Sliders, 
  HelpCircle, 
  Layers, 
  Compass, 
  Flame, 
  Cpu, 
  Lightbulb, 
  ArrowRight,
  TrendingUp,
  FileSpreadsheet
} from 'lucide-react';
import { 
  LineChart, 
  Line, 
  XAxis, 
  YAxis, 
  CartesianGrid, 
  Tooltip, 
  ResponsiveContainer,
  ReferenceLine
} from 'recharts';

interface SweepData {
  threshold: number;
  precision: number;
  recall: number;
  f1: number;
}

interface HeatmapFile {
  file_path: string;
  security: number;
  performance: number;
  style: number;
  debt_score: number;
}

const ResearchDashboard: React.FC = () => {
  const [sweepData, setSweepData] = useState<SweepData[]>([]);
  const [heatmap, setHeatmap] = useState<HeatmapFile[]>([]);
  const [deducedData, setDeducedData] = useState<any>(null);
  
  // Interactive slider threshold state
  const [sliderThreshold, setSliderThreshold] = useState(0.5);
  
  // Refactoring hypothesis states
  const [problemStatement, setProblemStatement] = useState('Dynamic runtime exceptions when executing concurrent third-party connection pipelines.');
  const [contextCode, setContextCode] = useState(`import asyncio\n\nasync def connect_client(endpoint):\n    # Connection payload\n    print("Connecting to:", endpoint)\n    await asyncio.sleep(1.0)\n    raise ConnectionError("Timeout contacting downstream gateway")\n`);
  const [isSolving, setIsSolving] = useState(false);
  const [solutionHypothesis, setSolutionHypothesis] = useState<string | null>(null);
  const [solutionSteps, setSolutionSteps] = useState<string[]>([]);
  const [solutionConfidence, setSolutionConfidence] = useState<number | null>(null);
  
  const [isLoading, setIsLoading] = useState(true);

  const fetchResearchData = async () => {
    try {
      const [sweepRes, heatmapRes, deducedRes] = await Promise.all([
        api.get('/research/threshold-sweep'),
        api.get('/research/heatmap'),
        api.get('/research/deduced-patterns')
      ]);
      setSweepData(sweepRes.data);
      setHeatmap(heatmapRes.data);
      setDeducedData(deducedRes.data);
    } catch (err) {
      console.error(err);
    } finally {
      setIsLoading(false);
    }
  };

  useEffect(() => {
    fetchResearchData();
  }, []);

  const handleSolveHypothesis = async () => {
    setIsSolving(true);
    setSolutionHypothesis(null);
    setSolutionSteps([]);
    setSolutionConfidence(null);
    try {
      const response = await api.post('/research/hypothesize-fix', {
        problem_statement: problemStatement,
        context_code: contextCode
      });
      setSolutionHypothesis(response.data.hypothesis);
      setSolutionSteps(response.data.suggested_steps || []);
      setSolutionConfidence(typeof response.data.confidence === 'number' ? response.data.confidence : null);
    } catch (err) {
      alert('Hypothesis generation failed.');
    } finally {
      setIsSolving(false);
    }
  };

  if (isLoading) {
    return (
      <div className="flex h-96 items-center justify-center">
        <div className="flex flex-col items-center gap-2">
          <div className="h-8 w-8 animate-spin rounded-full border-4 border-primary border-t-transparent"></div>
          <p className="text-sm text-slate-500 dark:text-slate-400">Loading AI hypothesis research panel...</p>
        </div>
      </div>
    );
  }

  // Find the closest step on the threshold sweep for visual metrics.
  // No fabricated fallback point when the sweep is empty.
  const activeSweep = sweepData.length
    ? sweepData.reduce((prev, curr) =>
        Math.abs(curr.threshold - sliderThreshold) < Math.abs(prev.threshold - sliderThreshold) ? curr : prev
      , sweepData[0])
    : null;

  return (
    <div className="space-y-6">
      {/* Title Header */}
      <div>
        <h2 className="text-3xl font-extrabold tracking-tight bg-gradient-to-r from-slate-900 via-slate-800 to-slate-700 dark:from-white dark:via-slate-200 dark:to-slate-400 bg-clip-text text-transparent">
          ML Research Laboratory
        </h2>
        <p className="text-sm text-slate-500 dark:text-slate-400">
          Calibrate dynamic confidence gates, inspect localized technical debt spots, and model abstract repair hypotheses.
        </p>
      </div>

      {/* Threshold and Deduced Pattern Grid */}
      <div className="grid grid-cols-1 lg:grid-cols-12 gap-6">
        {/* Threshold sweeping precision-recall curve */}
        <div className="lg:col-span-8 glass p-6 rounded-2xl border border-slate-200/50 dark:border-slate-800/40 space-y-4">
          <div className="flex justify-between items-center">
            <div>
              <h3 className="text-lg font-bold">Confidence Gate Threshold Sweep</h3>
              <p className="text-xs text-slate-400">Tune the sliding gate to optimize Precision (fewer false warnings) vs Recall (catch more bugs). Exploration only — the slider is not saved and does not change live analysis.</p>
            </div>
            
            <div className="text-right">
              <span className="text-xs font-semibold text-slate-400 dark:text-slate-400">Active Gate</span>
              <p className="text-lg font-extrabold text-primary">T = {sliderThreshold.toFixed(1)}</p>
            </div>
          </div>

          <div className="h-64 w-full">
            <ResponsiveContainer width="100%" height="100%">
              <LineChart data={sweepData} margin={{ top: 10, right: 10, left: -25, bottom: 0 }}>
                <CartesianGrid strokeDasharray="3 3" stroke="rgba(255,255,255,0.05)" />
                <XAxis dataKey="threshold" stroke="#64748b" fontSize={11} tickLine={false} axisLine={false} />
                <YAxis stroke="#64748b" fontSize={11} tickLine={false} axisLine={false} domain={[0, 1.0]} />
                <Tooltip 
                  contentStyle={{ 
                    backgroundColor: 'rgba(15, 23, 42, 0.9)', 
                    borderColor: 'rgba(255,255,255,0.1)',
                    borderRadius: '8px',
                    color: '#fff',
                    fontSize: '11px'
                  }}
                />
                <ReferenceLine x={sliderThreshold} stroke="#8b5cf6" strokeWidth={1.5} strokeDasharray="3 3" />
                <Line type="monotone" dataKey="precision" stroke="#3b82f6" strokeWidth={2} dot={false} name="Precision" />
                <Line type="monotone" dataKey="recall" stroke="#f43f5e" strokeWidth={2} dot={false} name="Recall" />
                <Line type="monotone" dataKey="f1" stroke="#10b981" strokeWidth={2} dot={false} name="F1 Score" />
              </LineChart>
            </ResponsiveContainer>
          </div>

          {/* Precision Recall Tuner Slider */}
          <div className="pt-4 border-t border-slate-100 dark:border-slate-800/50 flex flex-col md:flex-row items-center gap-6 justify-between">
            <div className="flex-1 w-full space-y-1.5">
              <div className="flex justify-between text-xs font-bold text-slate-400 dark:text-slate-400">
                <span>Maximum Sensitivity (Low Gate)</span>
                <span>Maximum Accuracy (High Gate)</span>
              </div>
              <input
                type="range"
                min="0.0"
                max="1.0"
                step="0.1"
                value={sliderThreshold}
                onChange={(e) => setSliderThreshold(Number(e.target.value))}
                className="w-full h-1.5 bg-slate-200 dark:bg-slate-800 rounded-lg appearance-none cursor-pointer accent-primary"
              />
            </div>

            <div className="flex gap-4 items-center bg-slate-100/50 dark:bg-slate-900/60 p-3.5 rounded-xl border border-slate-200/50 dark:border-slate-800 shrink-0">
              <div className="text-center px-1">
                <span className="text-[10px] font-bold text-slate-400">Precision</span>
                <p className="text-sm font-extrabold text-blue-500">{activeSweep ? `${Math.round(activeSweep.precision * 100)}%` : '—'}</p>
              </div>
              <span className="text-slate-300 dark:text-slate-800 font-bold">|</span>
              <div className="text-center px-1">
                <span className="text-[10px] font-bold text-slate-400">Recall</span>
                <p className="text-sm font-extrabold text-rose-500">{activeSweep ? `${Math.round(activeSweep.recall * 100)}%` : '—'}</p>
              </div>
              <span className="text-slate-300 dark:text-slate-800 font-bold">|</span>
              <div className="text-center px-1">
                <span className="text-[10px] font-bold text-slate-400">F1 Score</span>
                <p className="text-sm font-extrabold text-emerald-500">{activeSweep ? `${Math.round(activeSweep.f1 * 100)}%` : '—'}</p>
              </div>
            </div>
          </div>
        </div>

        {/* Learner & Telemetry Insights */}
        <div className="lg:col-span-4 glass p-6 rounded-2xl border border-slate-200/50 dark:border-slate-800/40 flex flex-col justify-between">
          <div className="space-y-4">
            <div className="flex items-center gap-2">
              <Cpu size={16} className="text-primary" />
              <h3 className="text-sm font-extrabold">Active Pattern Learner</h3>
            </div>
            
            <p className="text-xs text-slate-400 dark:text-slate-400 leading-relaxed font-semibold">
              The feedback learner inspects your accept/reject rates per rule and demotes or ignores rules you keep rejecting.
            </p>

            <div className="p-3.5 rounded-xl bg-slate-50 dark:bg-slate-950/60 border border-slate-100 dark:border-slate-900 text-xs text-slate-600 dark:text-slate-300 leading-relaxed">
              {deducedData?.summary || "Analyzing historical telemetry feedback to deduce automatic rule demotions..."}
            </div>

            <div className="space-y-2">
              <span className="text-[10px] font-extrabold text-slate-400 uppercase tracking-wider">Your Rule Acceptance (from your feedback)</span>

              <div className="space-y-1.5 text-xs font-semibold max-h-44 overflow-y-auto pr-1">
                {(deducedData?.statistics || []).length === 0 ? (
                  <p className="text-slate-400 font-medium">No feedback recorded yet — accept or reject findings to calibrate your rules.</p>
                ) : (
                  (deducedData.statistics as any[]).slice(0, 12).map((s: any) => (
                    <div key={s.rule_id} className="flex justify-between gap-2">
                      <span className="font-mono truncate">{s.rule_id}</span>
                      <span className="text-slate-500 shrink-0">
                        {Math.round((s.acceptance_rate ?? 0) * 100)}% accepted ({s.total_reviews}) · {s.status}
                      </span>
                    </div>
                  ))
                )}
              </div>
            </div>
          </div>

          <div className="pt-4 border-t border-slate-100 dark:border-slate-800/60 text-xs text-slate-400 font-semibold">
            Statistics are computed from your own feedback only.
          </div>
        </div>
      </div>

      {/* Technical Debt Spot File Heatmap */}
      <div className="glass p-6 rounded-2xl border border-slate-200/50 dark:border-slate-800/40 space-y-4">
        <div>
          <h3 className="text-lg font-bold flex items-center gap-1.5">
            <Flame size={18} className="text-red-500" />
            Vulnerability hotspots & Technical Debt Heatmap
          </h3>
          <p className="text-xs text-slate-400">Identifies files with high concentrations of critical violations needing urgent attention.</p>
        </div>

        <div className="overflow-x-auto">
          <table className="w-full text-left border-collapse">
            <thead>
              <tr className="border-b border-slate-100 dark:border-slate-800 text-xs font-bold text-slate-400 dark:text-slate-400">
                <th className="pb-3 pl-2">File Path</th>
                <th className="pb-3 text-center">Security Violations</th>
                <th className="pb-3 text-center">Performance Violations</th>
                <th className="pb-3 text-center">Style Violations</th>
                <th className="pb-3 text-right pr-2">Overall Debt Index</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-100 dark:divide-slate-800 text-xs font-semibold">
              {heatmap.map((item, index) => (
                <tr key={index} className="hover:bg-slate-50/40 dark:hover:bg-slate-900/10">
                  <td className="py-3 pl-2 font-mono text-slate-700 dark:text-slate-300">{item.file_path}</td>
                  <td className="py-3 text-center text-red-500">{item.security}</td>
                  <td className="py-3 text-center text-orange-500">{item.performance}</td>
                  <td className="py-3 text-center text-blue-500">{item.style}</td>
                  <td className="py-3 text-right pr-2 font-bold text-slate-800 dark:text-white">
                    <span className={`px-2 py-0.5 rounded ${
                      item.debt_score > 50 
                        ? 'bg-rose-500/10 text-rose-500 border border-rose-500/20' 
                        : 'bg-emerald-500/10 text-emerald-500 border border-emerald-500/20'
                    }`}>
                      {item.debt_score}
                    </span>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </div>

      {/* Interactive Refactoring Hypothesis Solver */}
      <div className="glass p-6 rounded-2xl border border-slate-200/50 dark:border-slate-800/40 space-y-4">
        <div className="flex items-center gap-2">
          <Lightbulb size={18} className="text-purple-500 animate-pulse" />
          <div>
            <h3 className="text-lg font-bold">Refactoring Hypothesis Solver</h3>
            <p className="text-xs text-slate-400">Describe systemic repository failures or architecture limits, and let the AI reviewer draft a resolution plan.</p>
          </div>
        </div>

        <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
          <div className="space-y-4">
            <div className="space-y-1">
              <label className="text-xs font-semibold text-slate-500">Problem Statement</label>
              <textarea
                value={problemStatement}
                onChange={(e) => setProblemStatement(e.target.value)}
                className="w-full px-3 py-2 rounded-xl border border-slate-200 dark:border-slate-800 bg-white/50 dark:bg-slate-900/50 outline-none focus:border-primary text-xs h-20 resize-none"
              />
            </div>

            <div className="space-y-1.5 flex-1">
              <label className="text-xs font-semibold text-slate-500">Context Code Snippet</label>
              <div className="h-48 rounded-xl overflow-hidden border border-slate-200 dark:border-slate-800">
                <MonacoEditor
                  value={contextCode}
                  onChange={(val) => setContextCode(val || '')}
                  language="python"
                />
              </div>
            </div>

            <button
              onClick={handleSolveHypothesis}
              disabled={isSolving || !problemStatement}
              className="w-full py-2.5 bg-primary hover:bg-primary/95 text-white font-semibold rounded-xl flex items-center justify-center gap-1.5 shadow-lg shadow-primary/20 transition-all text-xs disabled:opacity-50"
            >
              {isSolving ? 'Analyzing architectural layout...' : 'Formulate Refactoring Hypothesis'}
              <ArrowRight size={14} />
            </button>
          </div>

          <div className="glass p-5 rounded-2xl border border-slate-200/60 dark:border-slate-800/60 flex flex-col justify-between bg-slate-50/50 dark:bg-slate-950/20 min-h-[300px]">
            <div>
              <span className="text-[10px] font-extrabold uppercase text-purple-500 bg-purple-500/10 px-2 py-0.5 rounded border border-purple-500/20">
                Deductive Hypothesis Fix
              </span>
              
              {solutionHypothesis ? (
                <div className="mt-4 space-y-4">
                  <p className="text-xs text-slate-700 dark:text-slate-300 leading-relaxed font-mono whitespace-pre-wrap">
                    {solutionHypothesis}
                  </p>
                  
                  {solutionSteps.length > 0 && (
                    <div className="space-y-2">
                      <span className="text-[10px] font-extrabold text-slate-400 uppercase">Suggested Architectural Steps</span>
                      <ul className="space-y-1">
                        {solutionSteps.map((step, idx) => (
                          <li key={idx} className="text-xs font-semibold text-slate-600 dark:text-slate-400 flex items-start gap-1.5">
                            <span className="text-purple-500 mt-0.5">•</span>
                            {step}
                          </li>
                        ))}
                      </ul>
                    </div>
                  )}
                </div>
              ) : (
                <div className="mt-16 flex flex-col items-center justify-center text-slate-400 text-center gap-2">
                  <Compass className="animate-spin text-slate-300 dark:text-slate-700" size={32} />
                  <p className="text-xs font-bold">Laboratory idle</p>
                  <p className="text-[10px] text-slate-500">Formulate a hypothesis to trigger Gemini deductive suggestions.</p>
                </div>
              )}
            </div>

            {solutionHypothesis && (
              <p className="text-[10px] font-semibold text-slate-500 pt-4 border-t border-slate-200 dark:border-slate-900 mt-4">
                {solutionConfidence != null && solutionConfidence > 0
                  ? `Backend-reported confidence: ${Math.round(solutionConfidence * 100)}% (unverified model output).`
                  : 'Demo mode: no LLM key configured — the text above is canned example output, not a generated hypothesis.'}
              </p>
            )}
          </div>
        </div>
      </div>
    </div>
  );
};

export default ResearchDashboard;
