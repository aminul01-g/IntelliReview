import React, { useMemo, useState } from 'react';
import api from '../lib/api';
import {
  AlertTriangle, ArrowRight, CheckCircle2, FileCode2, FolderGit2, Gauge,
  GitBranch, Layers, Loader2, Play, ShieldAlert, Trash2, UploadCloud,
} from 'lucide-react';

const MAX_FILES = 60;
const MAX_FILE_BYTES = 400_000;
const MAX_TOTAL_BYTES = 2_000_000;
const TEXT_EXTENSIONS = ['.py', '.ts', '.tsx', '.js', '.jsx', '.mjs', '.cjs', '.json'];
const IGNORED_SEGMENTS = ['node_modules', '.git', 'dist', 'build', '__pycache__', '.venv', 'venv', 'coverage'];

interface RepoFile { path: string; content: string }
interface ArchitectureFinding {
  kind: string; severity: 'high' | 'medium' | 'low'; message: string;
  paths: string[]; evidence: string;
}
interface DebtFile {
  path: string; loc: number; complexity: number; fanIn: number; fanOut: number;
  inCycle: boolean; duplicateGroup: string | null; debtScore: number; factors: string[];
}
interface AnalyzeResponse {
  summary: {
    files: number; totalLoc: number; importEdges: number; cycles: number;
    architectureFindings: number; architectureBySeverity: Record<string, number>;
  };
  impact: {
    changed: string[]; unknownChanged: string[]; impactedModules: string[];
    impactedTests: string[]; directDependents: number; transitiveDependents: number;
    riskScore: number; riskBand: 'low' | 'medium' | 'high'; riskFactors: string[];
  };
  architecture: ArchitectureFinding[];
  debt: { files: DebtFile[]; hotspots: DebtFile[]; totalLoc: number; averageScore: number; duplicateGroups: number };
  unresolvedImports: Record<string, string[]>;
}

const severityStyles: Record<string, string> = {
  high: 'bg-rose-100 text-rose-700 dark:bg-rose-950/40 dark:text-rose-300 border-rose-200 dark:border-rose-900',
  medium: 'bg-amber-100 text-amber-700 dark:bg-amber-950/40 dark:text-amber-300 border-amber-200 dark:border-amber-900',
  low: 'bg-slate-100 text-slate-600 dark:bg-slate-800 dark:text-slate-300 border-slate-200 dark:border-slate-700',
};

const riskStyles: Record<string, string> = {
  low: 'text-emerald-600 dark:text-emerald-400',
  medium: 'text-amber-600 dark:text-amber-400',
  high: 'text-rose-600 dark:text-rose-400',
};

const SAMPLE_FILES: RepoFile[] = [
  { path: 'app/main.py', content: 'from app.api import routes\nfrom app.core import config\n' },
  { path: 'app/api/routes.py', content: 'from app.services import matcher\nfrom app.core import config\n' },
  { path: 'app/services/matcher.py', content: 'from app.ml import ranker\nimport app.core.config\n' },
  { path: 'app/ml/ranker.py', content: 'from app.ml import signals\n' },
  { path: 'app/ml/signals.py', content: 'VALUE = 1\n' },
  { path: 'app/core/config.py', content: 'SECRET = "demo"\n' },
  { path: 'tests/test_matcher.py', content: 'from app.services import matcher\n' },
];

const fileIsText = (file: File): boolean =>
  TEXT_EXTENSIONS.some((extension) => file.name.toLowerCase().endsWith(extension));

const formatBytes = (bytes: number): string =>
  bytes > 1024 * 1024 ? `${(bytes / 1024 / 1024).toFixed(1)} MB` : `${Math.max(1, Math.round(bytes / 1024))} KB`;

const RepoIntelligence: React.FC = () => {
  const [files, setFiles] = useState<RepoFile[]>([]);
  const [changed, setChanged] = useState<string[]>([]);
  const [layerFrom, setLayerFrom] = useState('');
  const [layerTo, setLayerTo] = useState('');
  const [result, setResult] = useState<AnalyzeResponse | null>(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [notice, setNotice] = useState<string | null>(null);

  const totalBytes = useMemo(
    () => files.reduce((sum, file) => sum + new Blob([file.content]).size, 0),
    [files],
  );

  const ingest = async (incoming: FileList | null) => {
    if (!incoming) return;
    setError(null);
    const accepted: RepoFile[] = [];
    let skipped = 0;
    let total = totalBytes;
    for (const file of Array.from(incoming)) {
      const relative = (file as File & { webkitRelativePath?: string }).webkitRelativePath || file.name;
      if (relative.split('/').some((segment) => IGNORED_SEGMENTS.includes(segment))) { skipped += 1; continue; }
      if (!fileIsText(file) || file.size > MAX_FILE_BYTES) { skipped += 1; continue; }
      if (files.length + accepted.length >= MAX_FILES || total + file.size > MAX_TOTAL_BYTES) { skipped += 1; continue; }
      accepted.push({ path: relative, content: await file.text() });
      total += file.size;
    }
    if (accepted.length) setFiles((current) => [...current, ...accepted]);
    setNotice(skipped ? `${skipped} file(s) skipped (binary, ignored folder, or over the size/count limit).` : null);
  };

  const toggleChanged = (path: string) => {
    setChanged((current) => (current.includes(path) ? current.filter((item) => item !== path) : [...current, path]));
  };

  const loadSample = () => {
    setFiles(SAMPLE_FILES);
    setChanged(['app/ml/signals.py']);
    setResult(null);
    setNotice('Sample repository loaded.');
  };

  const clearAll = () => {
    setFiles([]); setChanged([]); setResult(null); setError(null); setNotice(null);
  };

  const analyze = async () => {
    if (!files.length) { setError('Add at least one source file first.'); return; }
    setLoading(true); setError(null); setResult(null);
    try {
      const forbiddenLayers = layerFrom.trim() && layerTo.trim() ? [[layerFrom.trim(), layerTo.trim()]] : [];
      const { data } = await api.post<AnalyzeResponse>('/repo-intel/analyze', {
        files,
        changed_paths: changed,
        forbidden_layers: forbiddenLayers,
      });
      setResult(data);
    } catch (err: unknown) {
      const detail = (err as { response?: { data?: { detail?: string } } })?.response?.data?.detail;
      setError(detail || 'Analysis failed. Check the snapshot and try again.');
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className="space-y-6">
      <div className="flex items-start justify-between gap-4">
        <div>
          <h1 className="text-2xl font-bold flex items-center gap-2"><Layers className="text-primary" /> Repository Intelligence</h1>
          <p className="text-sm text-slate-500 dark:text-slate-400 mt-1">
            Whole-repository analysis: change impact, architecture smells and technical debt. Deterministic findings only.
          </p>
        </div>
        <div className="flex gap-2">
          <button onClick={loadSample} className="px-3 py-2 rounded-xl text-sm border border-slate-200 dark:border-slate-700 hover:bg-slate-100 dark:hover:bg-slate-800 flex items-center gap-2">
            <FolderGit2 size={16} /> Load sample
          </button>
          <button onClick={clearAll} className="px-3 py-2 rounded-xl text-sm border border-slate-200 dark:border-slate-700 hover:bg-slate-100 dark:hover:bg-slate-800 flex items-center gap-2">
            <Trash2 size={16} /> Clear
          </button>
        </div>
      </div>

      <div className="grid grid-cols-1 xl:grid-cols-5 gap-6">
        {/* Snapshot input */}
        <div className="xl:col-span-2 space-y-4">
          <div className="rounded-2xl border border-slate-200/80 dark:border-slate-800/80 bg-white/70 dark:bg-slate-900/70 backdrop-blur-md p-5 space-y-4">
            <h2 className="font-semibold flex items-center gap-2"><UploadCloud size={17} /> Repository snapshot</h2>
            <label className="flex flex-col items-center justify-center border-2 border-dashed border-slate-300 dark:border-slate-700 rounded-xl p-6 text-center cursor-pointer hover:border-primary/60 transition-colors">
              <UploadCloud className="text-slate-400 mb-2" size={26} />
              <span className="text-sm font-medium">Choose source files or a folder</span>
              <span className="text-xs text-slate-400 mt-1">Python, JS/TS · max {MAX_FILES} files · 2 MB total</span>
              <input type="file" multiple className="hidden" onChange={(event) => { void ingest(event.target.files); event.target.value = ''; }} />
            </label>

            {files.length > 0 && (
              <div className="space-y-2">
                <div className="flex justify-between text-xs text-slate-500 dark:text-slate-400">
                  <span>{files.length} file(s) · {formatBytes(totalBytes)}</span>
                  <span>Check a file to mark it changed</span>
                </div>
                <div className="max-h-56 overflow-y-auto rounded-xl border border-slate-200 dark:border-slate-800 divide-y divide-slate-100 dark:divide-slate-800">
                  {files.map((file) => (
                    <label key={file.path} className="flex items-center gap-2 px-3 py-2 text-xs cursor-pointer hover:bg-slate-50 dark:hover:bg-slate-800/50">
                      <input type="checkbox" checked={changed.includes(file.path)} onChange={() => toggleChanged(file.path)} className="accent-primary" />
                      <FileCode2 size={13} className="text-slate-400 shrink-0" />
                      <span className="truncate font-mono">{file.path}</span>
                    </label>
                  ))}
                </div>
              </div>
            )}

            <details className="text-sm">
              <summary className="cursor-pointer text-slate-500 dark:text-slate-400">Optional: forbidden layer boundary</summary>
              <div className="flex items-center gap-2 mt-2">
                <input value={layerFrom} onChange={(event) => setLayerFrom(event.target.value)} placeholder="api" className="w-full rounded-lg border border-slate-200 dark:border-slate-700 bg-transparent px-3 py-1.5 text-sm" />
                <ArrowRight size={14} className="text-slate-400 shrink-0" />
                <input value={layerTo} onChange={(event) => setLayerTo(event.target.value)} placeholder="analyzer" className="w-full rounded-lg border border-slate-200 dark:border-slate-700 bg-transparent px-3 py-1.5 text-sm" />
              </div>
            </details>

            <button onClick={() => { void analyze(); }} disabled={loading || !files.length}
              className="w-full py-2.5 rounded-xl bg-primary text-white font-semibold text-sm flex items-center justify-center gap-2 disabled:opacity-50 hover:opacity-90 transition-opacity">
              {loading ? <Loader2 size={16} className="animate-spin" /> : <Play size={16} />}
              {loading ? 'Analysing repository…' : 'Run repository analysis'}
            </button>
            {notice && <p className="text-xs text-amber-600 dark:text-amber-400">{notice}</p>}
            {error && <p className="text-xs text-rose-600 dark:text-rose-400">{error}</p>}
          </div>

          <div className="rounded-2xl border border-slate-200/80 dark:border-slate-800/80 bg-white/70 dark:bg-slate-900/70 backdrop-blur-md p-4 text-xs text-slate-500 dark:text-slate-400 space-y-1.5">
            <p className="font-semibold text-slate-700 dark:text-slate-200 text-sm">What this does</p>
            <p>Builds the internal import graph, then reports what a change could break, where the architecture is risky, and which files carry the most debt.</p>
            <p>Every number is rule-based and reproducible. AI commentary is intentionally not mixed in.</p>
          </div>
        </div>

        {/* Results */}
        <div className="xl:col-span-3 space-y-5">
          {!result && !loading && (
            <div className="h-full min-h-72 flex flex-col items-center justify-center rounded-2xl border border-dashed border-slate-300 dark:border-slate-700 text-center p-8">
              <Gauge className="text-slate-300 dark:text-slate-600 mb-3" size={38} />
              <p className="font-medium text-slate-500 dark:text-slate-400">No analysis yet</p>
              <p className="text-xs text-slate-400 mt-1">Load the sample or upload your own snapshot to see the report.</p>
            </div>
          )}

          {result && (
            <>
              <div className="grid grid-cols-2 md:grid-cols-3 gap-3">
                {[
                  { label: 'Files', value: result.summary.files },
                  { label: 'Lines', value: result.summary.totalLoc.toLocaleString() },
                  { label: 'Import edges', value: result.summary.importEdges },
                  { label: 'Cycles', value: result.summary.cycles },
                  { label: 'Findings', value: result.summary.architectureFindings },
                  { label: 'Avg debt', value: result.debt.averageScore },
                ].map((card) => (
                  <div key={card.label} className="rounded-xl border border-slate-200/80 dark:border-slate-800/80 bg-white/70 dark:bg-slate-900/70 p-3">
                    <p className="text-[11px] uppercase tracking-wide text-slate-400">{card.label}</p>
                    <p className="text-xl font-bold">{card.value}</p>
                  </div>
                ))}
              </div>

              <section className="rounded-2xl border border-slate-200/80 dark:border-slate-800/80 bg-white/70 dark:bg-slate-900/70 backdrop-blur-md p-5 space-y-3">
                <div className="flex items-center justify-between">
                  <h2 className="font-semibold flex items-center gap-2"><GitBranch size={17} /> Change impact</h2>
                  <div className="text-right">
                    <span className={`text-2xl font-bold ${riskStyles[result.impact.riskBand]}`}>{result.impact.riskScore}</span>
                    <span className="text-xs text-slate-400"> / 100 risk · {result.impact.riskBand}</span>
                  </div>
                </div>
                {result.impact.changed.length === 0 ? (
                  <p className="text-sm text-slate-500 dark:text-slate-400">No changed files selected, so no impact was computed. Tick files in the snapshot list to model a change.</p>
                ) : (
                  <>
                    <div className="flex flex-wrap gap-1.5">
                      {result.impact.changed.map((path) => (
                        <span key={path} className="px-2 py-0.5 rounded-md bg-indigo-100 dark:bg-indigo-950/50 text-indigo-700 dark:text-indigo-300 text-xs font-mono">{path}</span>
                      ))}
                    </div>
                    <ul className="text-sm space-y-1">
                      {result.impact.riskFactors.map((factor) => (
                        <li key={factor} className="flex gap-2 text-slate-600 dark:text-slate-300"><AlertTriangle size={14} className="mt-0.5 shrink-0 text-amber-500" /> {factor}</li>
                      ))}
                    </ul>
                    <div className="grid md:grid-cols-2 gap-4 pt-1">
                      <div>
                        <p className="text-xs font-semibold text-slate-500 mb-1">Impacted modules ({result.impact.impactedModules.length})</p>
                        <div className="flex flex-wrap gap-1 max-h-28 overflow-y-auto">
                          {result.impact.impactedModules.map((path) => (
                            <span key={path} className="px-2 py-0.5 rounded bg-slate-100 dark:bg-slate-800 text-[11px] font-mono">{path}</span>
                          ))}
                          {result.impact.impactedModules.length === 0 && <span className="text-xs text-slate-400">none</span>}
                        </div>
                      </div>
                      <div>
                        <p className="text-xs font-semibold text-slate-500 mb-1">Affected tests ({result.impact.impactedTests.length})</p>
                        <div className="flex flex-wrap gap-1 max-h-28 overflow-y-auto">
                          {result.impact.impactedTests.map((path) => (
                            <span key={path} className="px-2 py-0.5 rounded bg-emerald-100 dark:bg-emerald-950/40 text-emerald-700 dark:text-emerald-300 text-[11px] font-mono">{path}</span>
                          ))}
                          {result.impact.impactedTests.length === 0 && <span className="text-xs text-rose-500">no tests reach the change</span>}
                        </div>
                      </div>
                    </div>
                  </>
                )}
              </section>

              <section className="rounded-2xl border border-slate-200/80 dark:border-slate-800/80 bg-white/70 dark:bg-slate-900/70 backdrop-blur-md p-5 space-y-3">
                <h2 className="font-semibold flex items-center gap-2"><ShieldAlert size={17} /> Architecture findings</h2>
                {result.architecture.length === 0 ? (
                  <p className="text-sm text-emerald-600 dark:text-emerald-400 flex items-center gap-2"><CheckCircle2 size={15} /> No architecture smells detected.</p>
                ) : (
                  <div className="space-y-2 max-h-80 overflow-y-auto pr-1">
                    {result.architecture.map((finding, index) => (
                      <div key={`${finding.kind}-${index}`} className="rounded-xl border border-slate-200 dark:border-slate-800 p-3">
                        <div className="flex items-center gap-2 mb-1">
                          <span className={`px-2 py-0.5 rounded-md border text-[10px] font-bold uppercase ${severityStyles[finding.severity]}`}>{finding.severity}</span>
                          <span className="text-[11px] font-mono text-slate-400">{finding.kind}</span>
                        </div>
                        <p className="text-sm font-medium">{finding.message}</p>
                        <p className="text-xs text-slate-500 dark:text-slate-400 font-mono mt-1 break-all">{finding.evidence}</p>
                      </div>
                    ))}
                  </div>
                )}
              </section>

              <section className="rounded-2xl border border-slate-200/80 dark:border-slate-800/80 bg-white/70 dark:bg-slate-900/70 backdrop-blur-md p-5 space-y-3">
                <h2 className="font-semibold flex items-center gap-2"><Gauge size={17} /> Technical-debt hotspots</h2>
                <div className="overflow-x-auto">
                  <table className="w-full text-sm">
                    <thead>
                      <tr className="text-left text-xs text-slate-400 border-b border-slate-200 dark:border-slate-800">
                        <th className="py-2 pr-3">File</th><th className="py-2 pr-3">LOC</th><th className="py-2 pr-3">Complexity</th>
                        <th className="py-2 pr-3">Fan-in</th><th className="py-2">Debt</th>
                      </tr>
                    </thead>
                    <tbody>
                      {result.debt.hotspots.map((file) => (
                        <tr key={file.path} className="border-b border-slate-100 dark:border-slate-800/60 last:border-0">
                          <td className="py-2 pr-3 font-mono text-xs truncate max-w-52">{file.path}</td>
                          <td className="py-2 pr-3">{file.loc}</td>
                          <td className="py-2 pr-3">{file.complexity}</td>
                          <td className="py-2 pr-3">{file.fanIn}</td>
                          <td className="py-2">
                            <div className="flex items-center gap-2">
                              <div className="h-1.5 w-16 rounded-full bg-slate-200 dark:bg-slate-700 overflow-hidden">
                                <div className="h-full rounded-full bg-gradient-to-r from-amber-400 to-rose-500" style={{ width: `${file.debtScore}%` }} />
                              </div>
                              <span className="text-xs font-semibold">{file.debtScore}</span>
                            </div>
                          </td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
                {Object.keys(result.unresolvedImports).length > 0 && (
                  <details className="text-xs text-slate-500">
                    <summary className="cursor-pointer">Unresolved external imports ({Object.keys(result.unresolvedImports).length} file(s))</summary>
                    <div className="mt-2 space-y-1 max-h-32 overflow-y-auto font-mono">
                      {Object.entries(result.unresolvedImports).map(([path, specifiers]) => (
                        <p key={path}><span className="text-slate-400">{path}:</span> {specifiers.join(', ')}</p>
                      ))}
                    </div>
                  </details>
                )}
              </section>
            </>
          )}
        </div>
      </div>
    </div>
  );
};

export default RepoIntelligence;
