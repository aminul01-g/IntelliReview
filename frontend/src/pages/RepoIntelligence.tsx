import React, { useEffect, useMemo, useState } from 'react';
import api from '../lib/api';
import {
  AlertTriangle, ArrowRight, CheckCircle2, Copy, Download, FileCode2, FlaskConical,
  FolderGit2, Gauge, GitBranch, GitPullRequest, History, Layers, Loader2, Play,
  Save, Search, ShieldAlert, ShieldCheck, Trash2, UploadCloud,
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

interface SymbolHit {
  path: string; name: string; kind: string; line: number; signature: string;
  docstring: string | null; score: number; matchedOn: string[];
}
interface DiffFinding { type: string; severity: string; line: number; message: string; verification?: { status: string; method?: string } }
interface XfileFinding {
  type: string; severity: string; line: number; message: string;
  verification?: { status: string; method?: string; explanation?: string; evidence_chain?: string[]; evidence_strength?: string };
}
interface DiffResponse {
  verdict: 'block' | 'warn' | 'pass'; reasons: string[];
  summary: { filesChanged: number; additions: number; deletions: number; findingsBySeverity: Record<string, number>; confirmedSecurityFindings: number };
  files: { path: string; status: string; additions: number; deletions: number; findings: DiffFinding[] }[];
  skippedPaths: { path: string; reason: string }[];
}
interface GateCheck { name: string; threshold: number | boolean; actual: number; passed: boolean; message: string }
interface GateResponse { gate: { passed: boolean; verdict: string; checks: GateCheck[] } }
interface SnapshotRow {
  id: number; label: string | null; fileCount: number; averageDebt: number;
  riskScore: number; cycles: number; createdAt: string | null;
  averageDebtDelta?: number; riskDelta?: number;
}
interface SuggestResponse {
  path: string; suggestedFilename: string; generatedCode: string;
  suggestions: { symbol: string; kind: string; line: number; rationale: string }[]; notes: string[];
}
interface GitHotspot {
  path: string; commits: number; additions: number; deletions: number; churn: number;
  binaryTouches: number; authors: string[]; authorCount: number;
  firstTouchedAt: string | null; lastTouchedAt: string | null; inSnapshot: boolean | null;
}
interface GitHistoryResponse {
  summary: {
    commits: number; filesTouched: number; additions: number; deletions: number; churn: number;
    authors: number; firstCommitAt: string | null; lastCommitAt: string | null; binaryTouches: number;
    snapshotProvided: boolean; snapshotFilesPresent: number | null;
  };
  hotspots: GitHotspot[];
  authors: { name: string; email: string; commits: number; churn: number; filesTouched: number; commitSharePercent: number }[];
  concentration: { topAuthorCommitSharePercent: number; topFiveFilesChurnSharePercent: number; singleAuthorFiles: number };
  skippedPaths: { path: string; reason: string }[];
}
interface BriefResponse {
  summary: { files: number; importEdges: number; cycles: number; entryPoints: number; probableOrphans: number; testFiles: number; unresolvedImportFiles: number };
  entryPoints: { path: string; reasons: string[]; fanIn: number; publicSymbols: string[] }[];
  modules: { name: string; files: number; paths: string[] }[];
  hubs: { path: string; fanIn: number; fanOut: number }[];
  cycles: string[][];
  debtHotspots: { path: string; debtScore: number; loc: number }[];
  testMap: { testFile: string; imports: string[] }[];
  orphanCandidates: { path: string; evidence: string; caveat: string; lines: number }[];
}
interface AttackFile {
  path: string; language: string;
  routes: { line: number; verb: string; handler: string }[];
  inputSources: { line: number; kind: string }[];
  sinkTypes: Record<string, number>; parseError: string | null;
}
interface AttackResponse { summary: { files: number; routeHandlers: number; inputSources: number; filesWithRoutes: number; filesWithSources: number }; files: AttackFile[] }
interface ApiChange { symbol: string; kind: string; change: string; breaking: boolean; reasons: string[]; callers: string[] }
interface ApiSurfaceResponse {
  path: string; parseErrors: { before: string | null; after: string | null };
  summary: { beforeSymbols: number; afterSymbols: number; breakingChanges: number; nonBreakingChanges: number; callersInSnapshot: number };
  changes: ApiChange[]; notes: string;
}
interface ReviewerResponse {
  changedPaths: string[]; unknownChangedPaths: string[];
  suggestions: { name: string; email: string; changedFileCommits: number; neighbourCommits: number; touchedChanged: string[] }[];
  notes: string;
}
interface ManifestResponse {
  manifest: string; scope: string; notes: string;
  summary: { dependencies: number; bySpecifierClass: Record<string, number>; findings: number };
  entries: { name: string; specifierClass: string; specifier?: string }[];
  findings: { line: number; kind: string; message: string }[];
}
interface ChangelogResponse { unparseable: boolean; emptyInput: boolean; markdown: string; notes: string }

const SAMPLE_DIFF = `diff --git a/app/core/config.py b/app/core/config.py
--- a/app/core/config.py
+++ b/app/core/config.py
@@ -1 +1,2 @@
 SECRET = "demo"
+api_key = "sk-live-9f8e7d6c5b4a39281706"`;

const SAMPLE_GIT_LOG = [
  'COMMIT\taaaa1111\tAda Lovelace\tada@example.com\t2026-01-05T10:00:00+01:00\tadd matcher',
  '',
  '12\t3\tapp/services/matcher.py',
  'COMMIT\tbbbb2222\tGrace Hopper\tgrace@example.com\t2026-02-03T08:00:00+01:00\ttune ranking',
  '',
  '4\t1\tapp/services/matcher.py',
  '2\t0\tapp/ml.py',
].join('\n');

const SAMPLE_API_BEFORE = `def greet(name, greeting='hi'):
    return greeting + name


def legacy(x):
    return x`;

const SAMPLE_API_AFTER = `def greet(name, greeting='hi', punct='!'):
    return greeting + name + punct


def fresh():
    return 0`;

const verdictStyles: Record<string, string> = {
  block: 'bg-rose-100 text-rose-700 dark:bg-rose-950/40 dark:text-rose-300 border-rose-200 dark:border-rose-900',
  warn: 'bg-amber-100 text-amber-700 dark:bg-amber-950/40 dark:text-amber-300 border-amber-200 dark:border-amber-900',
  pass: 'bg-emerald-100 text-emerald-700 dark:bg-emerald-950/40 dark:text-emerald-300 border-emerald-200 dark:border-emerald-900',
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
  const [exploreQuery, setExploreQuery] = useState('');
  const [exploreSymbols, setExploreSymbols] = useState<SymbolHit[]>([]);
  const [explorePaths, setExplorePaths] = useState<string[]>([]);
  const [neighbors, setNeighbors] = useState<{ path: string; imports: string[]; importedBy: string[] } | null>(null);
  const [diffText, setDiffText] = useState('');
  const [diffResult, setDiffResult] = useState<DiffResponse | null>(null);
  const [gitLogText, setGitLogText] = useState('');
  const [gitHistoryResult, setGitHistoryResult] = useState<GitHistoryResponse | null>(null);
  const [briefResult, setBriefResult] = useState<BriefResponse | null>(null);
  const [attackResult, setAttackResult] = useState<AttackResponse | null>(null);
  const [apiPath, setApiPath] = useState('app/api.py');
  const [apiBefore, setApiBefore] = useState('');
  const [apiAfter, setApiAfter] = useState('');
  const [apiResult, setApiResult] = useState<ApiSurfaceResponse | null>(null);
  const [reviewersResult, setReviewersResult] = useState<ReviewerResponse | null>(null);
  const [manifestName, setManifestName] = useState('requirements.txt');
  const [manifestText, setManifestText] = useState('');
  const [manifestResult, setManifestResult] = useState<ManifestResponse | null>(null);
  const [changelogResult, setChangelogResult] = useState<ChangelogResponse | null>(null);
  const [xfilePath, setXfilePath] = useState('');
  const [xfileFindings, setXfileFindings] = useState<XfileFinding[] | null>(null);
  const [suggestPath, setSuggestPath] = useState('');
  const [suggestResult, setSuggestResult] = useState<SuggestResponse | null>(null);
  const [gateResult, setGateResult] = useState<GateResponse | null>(null);
  const [snapshots, setSnapshots] = useState<SnapshotRow[]>([]);
  const [snapshotLabel, setSnapshotLabel] = useState('');
  const [sectionBusy, setSectionBusy] = useState<string | null>(null);
  const [sectionError, setSectionError] = useState<string | null>(null);

  const fetchSnapshots = async () => {
    try {
      const { data } = await api.get<SnapshotRow[]>('/repo-intel/snapshots');
      setSnapshots(data);
    } catch { /* snapshot history is optional context; stay quiet if unavailable */ }
  };

  useEffect(() => { void fetchSnapshots(); }, []);

  const sectionCall = async (name: string, action: () => Promise<void>) => {
    setSectionBusy(name); setSectionError(null);
    try { await action(); } catch (err: unknown) {
      const detail = (err as { response?: { data?: { detail?: string } } })?.response?.data?.detail;
      setSectionError(detail || 'Request failed. Check the snapshot and try again.');
    } finally { setSectionBusy(null); }
  };

  const runExplore = () => { void sectionCall('explore', async () => {
    const { data } = await api.post('/repo-intel/explore', { files, query: exploreQuery || null, limit: 20 });
    setExploreSymbols(data.symbolResults || []);
    setExplorePaths((data.fileResults || []).map((f: { path: string }) => f.path));
    setNeighbors(null);
  }); };

  const runNeighbors = (path: string) => { void sectionCall('neighbors', async () => {
    const { data } = await api.post('/repo-intel/explore', { files, path });
    setNeighbors(data.neighbors || null);
  }); };

  const runDiffReview = () => { void sectionCall('diff', async () => {
    const { data } = await api.post<DiffResponse>('/repo-intel/diff-review', { files, diff: diffText });
    setDiffResult(data);
  }); };

  const runGitHistory = () => { void sectionCall('git-history', async () => {
    const { data } = await api.post<GitHistoryResponse>('/repo-intel/git-history', { files, log: gitLogText });
    setGitHistoryResult(data);
  }); };

  const runBrief = () => { void sectionCall('brief', async () => {
    const { data } = await api.post<BriefResponse>('/repo-intel/onboarding-brief', { files });
    setBriefResult(data);
  }); };

  const runAttack = () => { void sectionCall('attack', async () => {
    const { data } = await api.post<AttackResponse>('/repo-intel/attack-surface', { files });
    setAttackResult(data);
  }); };

  const runApiSurface = () => { void sectionCall('api-surface', async () => {
    const { data } = await api.post<ApiSurfaceResponse>('/repo-intel/api-surface', { path: apiPath, before: apiBefore, after: apiAfter, files });
    setApiResult(data);
  }); };

  const runReviewers = () => { void sectionCall('reviewers', async () => {
    const { data } = await api.post<ReviewerResponse>('/repo-intel/reviewer-suggestions', { log: gitLogText, changed_paths: changed, files });
    setReviewersResult(data);
  }); };

  const runManifest = () => { void sectionCall('manifest', async () => {
    const { data } = await api.post<ManifestResponse>('/repo-intel/manifest', { filename: manifestName, content: manifestText });
    setManifestResult(data);
  }); };

  const runChangelog = () => { void sectionCall('changelog', async () => {
    const { data } = await api.post<ChangelogResponse>('/repo-intel/changelog', { diff: diffText });
    setChangelogResult(data);
  }); };

  const runXfile = () => { void sectionCall('xfile', async () => {
    if (!xfilePath) { setSectionError('Pick a Python file from the snapshot first.'); return; }
    const { data } = await api.post('/repo-intel/crossfile-verify', { files, path: xfilePath });
    setXfileFindings(data.findings || []);
  }); };

  const runSuggest = () => { void sectionCall('suggest', async () => {
    if (!suggestPath) { setSectionError('Pick a file from the snapshot first.'); return; }
    const { data } = await api.post<SuggestResponse>('/repo-intel/test-suggestions', { files, path: suggestPath });
    setSuggestResult(data);
  }); };

  const runGate = () => { void sectionCall('gate', async () => {
    const { data } = await api.post<GateResponse>('/repo-intel/gate', { files, changed_paths: changed });
    setGateResult(data);
  }); };

  const saveSnapshot = () => { void sectionCall('snapshot', async () => {
    await api.post('/repo-intel/snapshots', { files, changed_paths: changed, label: snapshotLabel || null });
    setSnapshotLabel('');
    await fetchSnapshots();
  }); };

  const deleteSnapshot = (id: number) => { void sectionCall('snapshot', async () => {
    await api.delete(`/repo-intel/snapshots/${id}`);
    await fetchSnapshots();
  }); };

  const downloadSuggestions = () => {
    if (!suggestResult) return;
    const blob = new Blob([suggestResult.generatedCode], { type: 'text/plain' });
    const url = URL.createObjectURL(blob);
    const link = document.createElement('a');
    link.href = url;
    link.download = suggestResult.suggestedFilename.split('/').pop() || 'suggested_tests.py';
    link.click();
    URL.revokeObjectURL(url);
  };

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

      {sectionError && (
        <p className="text-sm text-rose-600 dark:text-rose-400 rounded-xl border border-rose-200 dark:border-rose-900 bg-rose-50 dark:bg-rose-950/30 px-4 py-3">{sectionError}</p>
      )}

      {/* Knowledge Explorer */}
      <section className="rounded-2xl border border-slate-200/80 dark:border-slate-800/80 bg-white/70 dark:bg-slate-900/70 backdrop-blur-md p-5 space-y-3">
        <h2 className="font-semibold flex items-center gap-2"><Search size={17} /> Knowledge explorer</h2>
        <p className="text-xs text-slate-500 dark:text-slate-400">
          Lexical symbol search over the snapshot above (transparent token-overlap scoring, shown per hit). Click a hit to see its import neighbours.
        </p>
        <div className="flex gap-2">
          <input value={exploreQuery} onChange={(e) => setExploreQuery(e.target.value)}
            onKeyDown={(e) => { if (e.key === 'Enter') runExplore(); }}
            placeholder="Search symbols, e.g. rank items"
            className="flex-1 rounded-lg border border-slate-200 dark:border-slate-700 bg-transparent px-3 py-2 text-sm" />
          <button onClick={runExplore} disabled={!files.length || sectionBusy === 'explore'}
            className="px-4 py-2 rounded-xl bg-primary text-white text-sm font-semibold flex items-center gap-2 disabled:opacity-50 hover:opacity-90">
            {sectionBusy === 'explore' ? <Loader2 size={15} className="animate-spin" /> : <Search size={15} />} Search
          </button>
        </div>
        {exploreSymbols.length > 0 && (
          <div className="space-y-1.5 max-h-64 overflow-y-auto">
            {exploreSymbols.map((hit) => (
              <button key={`${hit.path}:${hit.line}:${hit.name}`} onClick={() => runNeighbors(hit.path)}
                className="w-full text-left rounded-lg border border-slate-200 dark:border-slate-800 px-3 py-2 text-sm hover:bg-slate-50 dark:hover:bg-slate-800/60">
                <span className="font-mono font-semibold">{hit.name}</span>
                <span className="text-slate-400 text-xs font-mono"> · {hit.path}:{hit.line} · score {hit.score}</span>
                <span className="block text-xs text-slate-500">{hit.matchedOn.join('; ')}</span>
              </button>
            ))}
          </div>
        )}
        {explorePaths.length > 0 && <p className="text-xs text-slate-500">Matching files: {explorePaths.join(', ')}</p>}
        {neighbors && (
          <div className="text-sm rounded-lg bg-slate-50 dark:bg-slate-800/60 px-3 py-2 space-y-1">
            <p className="font-mono text-xs">{neighbors.path}</p>
            <p className="text-xs text-slate-500">Imports: {neighbors.imports.join(', ') || 'none'}</p>
            <p className="text-xs text-slate-500">Imported by: {neighbors.importedBy.join(', ') || 'none'}</p>
          </div>
        )}
      </section>

      {/* Diff review */}
      <section className="rounded-2xl border border-slate-200/80 dark:border-slate-800/80 bg-white/70 dark:bg-slate-900/70 backdrop-blur-md p-5 space-y-3">
        <div className="flex items-center justify-between gap-3 flex-wrap">
          <h2 className="font-semibold flex items-center gap-2"><GitPullRequest size={17} /> Diff review</h2>
          <button onClick={() => setDiffText(SAMPLE_DIFF)} className="px-3 py-1.5 rounded-lg text-xs border border-slate-200 dark:border-slate-700 hover:bg-slate-100 dark:hover:bg-slate-800">
            Load sample diff
          </button>
        </div>
        <p className="text-xs text-slate-500 dark:text-slate-400">
          Paste a git unified diff. Findings are attributed only to added lines, verified where possible, and combined with snapshot blast radius for a block/warn/pass verdict.
        </p>
        <textarea value={diffText} onChange={(e) => setDiffText(e.target.value)} rows={7}
          placeholder="diff --git a/app/core/config.py b/app/core/config.py&#10;--- a/app/core/config.py&#10;+++ b/app/core/config.py&#10;@@ -1 +1,2 @@&#10; ..."
          className="w-full rounded-lg border border-slate-200 dark:border-slate-700 bg-transparent px-3 py-2 text-xs font-mono" />
        <div className="flex gap-2 flex-wrap">
          <button onClick={runDiffReview} disabled={!diffText.trim() || sectionBusy === 'diff'}
            className="px-4 py-2 rounded-xl bg-primary text-white text-sm font-semibold flex items-center gap-2 disabled:opacity-50 hover:opacity-90">
            {sectionBusy === 'diff' ? <Loader2 size={15} className="animate-spin" /> : <GitPullRequest size={15} />} Review diff
          </button>
          <button onClick={runChangelog} disabled={!diffText.trim() || sectionBusy === 'changelog'}
            className="px-4 py-2 rounded-xl border border-slate-200 dark:border-slate-700 text-sm flex items-center gap-2 disabled:opacity-50 hover:bg-slate-100 dark:hover:bg-slate-800">
            {sectionBusy === 'changelog' ? <Loader2 size={15} className="animate-spin" /> : <GitPullRequest size={15} />} Draft changelog from this diff
          </button>
        </div>
        {changelogResult && (
          <div className="space-y-2">
            <p className="text-xs font-semibold text-slate-500">Changelog draft (template-only, traceable to hunks — review before publishing)</p>
            <pre className="max-h-56 overflow-auto rounded-lg bg-slate-50 dark:bg-slate-800/60 text-[11px] p-3 whitespace-pre">{changelogResult.markdown}</pre>
          </div>
        )}
        {diffResult && (
          <div className="space-y-2">
            <span className={`inline-block px-2.5 py-1 rounded-md border text-xs font-bold uppercase ${verdictStyles[diffResult.verdict]}`}>
              Verdict: {diffResult.verdict}
            </span>
            <ul className="text-sm space-y-1">
              {diffResult.reasons.map((reason) => <li key={reason} className="text-slate-600 dark:text-slate-300">{reason}</li>)}
            </ul>
            <p className="text-xs text-slate-500">
              {diffResult.summary.filesChanged} file(s) · +{diffResult.summary.additions} / −{diffResult.summary.deletions} ·{' '}
              {diffResult.summary.confirmedSecurityFindings} dataflow-confirmed finding(s)
            </p>
            {diffResult.files.filter((f) => f.findings.length > 0).map((file) => (
              <div key={file.path} className="rounded-lg border border-slate-200 dark:border-slate-800 px-3 py-2 text-sm">
                <p className="font-mono text-xs">{file.path} <span className="text-slate-400">({file.status})</span></p>
                {file.findings.map((finding, idx) => (
                  <p key={idx} className="text-xs text-slate-600 dark:text-slate-300 mt-1">
                    <span className="font-semibold uppercase">{finding.severity}</span> line {finding.line}: {finding.type} — {finding.message}
                    {finding.verification?.status === 'confirmed' && <span className="text-rose-600 dark:text-rose-400 font-semibold"> · dataflow confirmed{finding.verification.method === 'crossfile-taint' ? ' (cross-file)' : ''}</span>}
                  </p>
                ))}
              </div>
            ))}
            {diffResult.skippedPaths.length > 0 && (
              <p className="text-xs text-amber-600 dark:text-amber-400">Skipped invalid diff paths: {diffResult.skippedPaths.map((s) => s.path).join(', ')}</p>
            )}
          </div>
        )}
      </section>

      {/* Git-history churn (pasted git log text) */}
      <section className="rounded-2xl border border-slate-200/80 dark:border-slate-800/80 bg-white/70 dark:bg-slate-900/70 backdrop-blur-md p-5 space-y-3">
        <div className="flex items-center justify-between gap-3 flex-wrap">
          <h2 className="font-semibold flex items-center gap-2"><History size={17} /> Git-history churn</h2>
          <button onClick={() => setGitLogText(SAMPLE_GIT_LOG)} className="px-3 py-1.5 rounded-lg text-xs border border-slate-200 dark:border-slate-700 hover:bg-slate-100 dark:hover:bg-slate-800">
            Load sample log
          </button>
        </div>
        <p className="text-xs text-slate-500 dark:text-slate-400">
          Paste output from <span className="font-mono">git log --numstat --pretty=format:'COMMIT%x09%H%x09%an%x09%ae%x09%aI%x09%s' -n 500</span>.
          Text only — no archive is extracted or executed. Results are descriptive churn (most-changed files
          and author concentration), <strong>not</strong> defect prediction.
        </p>
        <textarea value={gitLogText} onChange={(e) => setGitLogText(e.target.value)} rows={6}
          placeholder="COMMIT&#9;<sha>&#9;<author>&#9;<email>&#9;<date>&#9;<subject>&#10;12&#9;3&#9;app/example.py"
          className="w-full rounded-lg border border-slate-200 dark:border-slate-700 bg-transparent px-3 py-2 text-xs font-mono" />
        <div className="flex gap-2 flex-wrap">
          <button onClick={runGitHistory} disabled={!gitLogText.trim() || sectionBusy === 'git-history'}
            className="px-4 py-2 rounded-xl bg-primary text-white text-sm font-semibold flex items-center gap-2 disabled:opacity-50 hover:opacity-90">
            {sectionBusy === 'git-history' ? <Loader2 size={15} className="animate-spin" /> : <History size={15} />} Analyse git log
          </button>
          <button onClick={runReviewers} disabled={!gitLogText.trim() || sectionBusy === 'reviewers'}
            className="px-4 py-2 rounded-xl border border-slate-200 dark:border-slate-700 text-sm flex items-center gap-2 disabled:opacity-50 hover:bg-slate-100 dark:hover:bg-slate-800">
            {sectionBusy === 'reviewers' ? <Loader2 size={15} className="animate-spin" /> : <GitBranch size={15} />} Suggest reviewers for ticked changed files
          </button>
        </div>
        {reviewersResult && (
          <div className="space-y-1.5 text-sm">
            {reviewersResult.suggestions.length === 0 ? (
              <p className="text-slate-500 dark:text-slate-400">{reviewersResult.notes}</p>
            ) : (
              reviewersResult.suggestions.map((s) => (
                <p key={`${s.email}:${s.name}`} className="text-slate-600 dark:text-slate-300">
                  <span className="font-semibold">{s.name}</span> &lt;{s.email}&gt; — {s.changedFileCommits} commit(s) on changed files
                  {s.neighbourCommits > 0 ? `, ${s.neighbourCommits} on importing neighbours` : ''} ({s.touchedChanged.join(', ')})
                </p>
              ))
            )}
            <p className="text-xs text-slate-400">Suggestion with evidence counts, not an assignment.</p>
          </div>
        )}
        {gitHistoryResult && (
          <div className="space-y-3">
            <p className="text-sm text-slate-600 dark:text-slate-300">
              {gitHistoryResult.summary.commits} commit(s) · {gitHistoryResult.summary.filesTouched} file(s) touched ·{' '}
              +{gitHistoryResult.summary.additions} / −{gitHistoryResult.summary.deletions} lines ·{' '}
              {gitHistoryResult.summary.authors} author(s)
              {gitHistoryResult.summary.snapshotProvided && gitHistoryResult.summary.snapshotFilesPresent != null
                ? ` · ${gitHistoryResult.summary.snapshotFilesPresent} hotspot(s) present in the snapshot above`
                : ''}
            </p>
            <p className="text-xs text-slate-500 dark:text-slate-400">
              Top author wrote {gitHistoryResult.concentration.topAuthorCommitSharePercent}% of commits · top 5 files account for{' '}
              {gitHistoryResult.concentration.topFiveFilesChurnSharePercent}% of churn ·{' '}
              {gitHistoryResult.concentration.singleAuthorFiles} file(s) touched by a single author.
            </p>
            {gitHistoryResult.hotspots.length === 0 ? (
              <p className="text-sm text-slate-500 dark:text-slate-400">No file changes were parsed from this log (merge-only or empty commits).</p>
            ) : (
              <div className="overflow-x-auto">
                <table className="w-full text-sm">
                  <thead>
                    <tr className="text-left text-xs text-slate-400 border-b border-slate-200 dark:border-slate-800">
                      <th className="py-2 pr-3">File (most churned first)</th><th className="py-2 pr-3">Commits</th>
                      <th className="py-2 pr-3">Churn (+/−)</th><th className="py-2 pr-3">Authors</th><th className="py-2">Last touched</th>
                    </tr>
                  </thead>
                  <tbody>
                    {gitHistoryResult.hotspots.slice(0, 10).map((hotspot) => (
                      <tr key={hotspot.path} className="border-b border-slate-100 dark:border-slate-800/60 last:border-0">
                        <td className="py-2 pr-3 font-mono text-xs truncate max-w-64">{hotspot.path}{hotspot.inSnapshot === false ? <span className="text-slate-400"> (not in snapshot)</span> : null}</td>
                        <td className="py-2 pr-3">{hotspot.commits}</td>
                        <td className="py-2 pr-3">{hotspot.churn} (+{hotspot.additions}/−{hotspot.deletions})</td>
                        <td className="py-2 pr-3">{hotspot.authorCount}</td>
                        <td className="py-2 text-xs">{hotspot.lastTouchedAt ? hotspot.lastTouchedAt.slice(0, 10) : '—'}</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            )}
            {gitHistoryResult.skippedPaths.length > 0 && (
              <p className="text-xs text-amber-600 dark:text-amber-400">Skipped invalid log paths: {gitHistoryResult.skippedPaths.map((s) => s.path).join(', ')}</p>
            )}
            {gitHistoryResult.authors.length > 0 && (
              <details className="text-xs text-slate-500">
                <summary className="cursor-pointer">Authors ({gitHistoryResult.authors.length})</summary>
                <div className="mt-2 space-y-1">
                  {gitHistoryResult.authors.map((author) => (
                    <p key={`${author.email}:${author.name}`}>{author.name} &lt;{author.email}&gt; — {author.commits} commit(s), churn {author.churn}, {author.filesTouched} file(s)</p>
                  ))}
                </div>
              </details>
            )}
          </div>
        )}
      </section>

      {/* Cross-file flow check */}
      <section className="rounded-2xl border border-slate-200/80 dark:border-slate-800/80 bg-white/70 dark:bg-slate-900/70 backdrop-blur-md p-5 space-y-3">
        <h2 className="font-semibold flex items-center gap-2"><GitBranch size={17} /> Cross-file flow check</h2>
        <p className="text-xs text-slate-500 dark:text-slate-400">
          Trace whether untrusted data crosses function boundaries into a sink (Python snapshots): caller parameters → callee sink, using call-graph summaries. Findings without a cross-function hop keep their single-file verdict.
        </p>
        <div className="flex gap-2">
          <select value={xfilePath} onChange={(e) => setXfilePath(e.target.value)}
            className="flex-1 rounded-lg border border-slate-200 dark:border-slate-700 bg-transparent px-3 py-2 text-sm">
            <option value="">Select a Python file from the snapshot…</option>
            {files.filter((f) => f.path.endsWith('.py')).map((f) => <option key={f.path} value={f.path}>{f.path}</option>)}
          </select>
          <button onClick={runXfile} disabled={!files.length || sectionBusy === 'xfile'}
            className="px-4 py-2 rounded-xl bg-primary text-white text-sm font-semibold flex items-center gap-2 disabled:opacity-50 hover:opacity-90">
            {sectionBusy === 'xfile' ? <Loader2 size={15} className="animate-spin" /> : <GitBranch size={15} />} Trace flows
          </button>
        </div>
        {xfileFindings !== null && xfileFindings.length === 0 && (
          <p className="text-sm text-slate-500 dark:text-slate-400">No security findings in this file.</p>
        )}
        {xfileFindings !== null && xfileFindings.length > 0 && (
          <div className="space-y-2">
            {xfileFindings.map((finding, idx) => (
              <div key={`${finding.type}-${finding.line}-${idx}`} className="rounded-lg border border-slate-200 dark:border-slate-800 px-3 py-2 text-sm">
                <p>
                  <span className="font-semibold uppercase">{finding.severity}</span>{' '}
                  <span className="font-mono text-xs">{finding.type} · line {finding.line}</span>
                  {finding.verification?.method === 'crossfile-taint' && (
                    <span className="text-rose-600 dark:text-rose-400 font-semibold"> · cross-file confirmed</span>
                  )}
                  {finding.verification && finding.verification.method !== 'crossfile-taint' && (
                    <span className="text-slate-400"> · {finding.verification.status}</span>
                  )}
                  {finding.verification?.evidence_strength && (
                    <span className="text-slate-400"> · evidence: {finding.verification.evidence_strength}</span>
                  )}
                </p>
                {finding.verification?.explanation && (
                  <p className="text-xs text-slate-500 dark:text-slate-400 mt-1">{finding.verification.explanation}</p>
                )}
              </div>
            ))}
          </div>
        )}
      </section>

      {/* Onboarding brief + probable orphans */}
      <section className="rounded-2xl border border-slate-200/80 dark:border-slate-800/80 bg-white/70 dark:bg-slate-900/70 backdrop-blur-md p-5 space-y-3">
        <div className="flex items-center justify-between gap-3 flex-wrap">
          <h2 className="font-semibold flex items-center gap-2"><FolderGit2 size={17} /> Onboarding brief</h2>
          <button onClick={runBrief} disabled={!files.length || sectionBusy === 'brief'}
            className="px-4 py-2 rounded-xl bg-primary text-white text-sm font-semibold flex items-center gap-2 disabled:opacity-50 hover:opacity-90">
            {sectionBusy === 'brief' ? <Loader2 size={15} className="animate-spin" /> : <Play size={15} />} Generate brief from snapshot
          </button>
        </div>
        <p className="text-xs text-slate-500 dark:text-slate-400">
          Entry points, module map, hubs, cycles, debt hotspots and test coverage — every line from import-graph
          facts. Probable orphans are zero-importer files that are not entry points, tests or package inits;
          they may still be scripts or framework-discovered modules.
        </p>
        {briefResult && (
          <div className="space-y-3 text-sm">
            <p className="text-slate-600 dark:text-slate-300">
              {briefResult.summary.files} files · {briefResult.summary.importEdges} import edges ·{' '}
              {briefResult.summary.cycles} cycle(s) · {briefResult.summary.entryPoints} entry point(s) ·{' '}
              {briefResult.summary.probableOrphans} probable orphan(s) · {briefResult.summary.testFiles} test file(s)
            </p>
            {briefResult.entryPoints.length > 0 && (
              <div>
                <p className="text-xs font-semibold text-slate-500 mb-1">Start here (entry points)</p>
                {briefResult.entryPoints.map((e) => (
                  <p key={e.path} className="text-xs text-slate-600 dark:text-slate-300">
                    <span className="font-mono">{e.path}</span> — {e.reasons.join('; ')}
                    {e.publicSymbols.length > 0 ? ` · ${e.publicSymbols.join(', ')}` : ''}
                  </p>
                ))}
              </div>
            )}
            {briefResult.orphanCandidates.length > 0 && (
              <div>
                <p className="text-xs font-semibold text-slate-500 mb-1">Probable orphans (verify before deleting)</p>
                {briefResult.orphanCandidates.map((o) => (
                  <p key={o.path} className="text-xs text-amber-600 dark:text-amber-400">
                    <span className="font-mono">{o.path}</span> — {o.evidence}
                  </p>
                ))}
              </div>
            )}
            {briefResult.cycles.length > 0 && (
              <p className="text-xs text-rose-600 dark:text-rose-400">Cycles: {briefResult.cycles.map((c) => c.join(' → ')).join(' · ')}</p>
            )}
            {briefResult.hubs.length > 0 && (
              <p className="text-xs text-slate-500">Most-imported: {briefResult.hubs.slice(0, 5).map((h) => `${h.path} (fan-in ${h.fanIn})`).join(', ')}</p>
            )}
          </div>
        )}
      </section>

      {/* Attack surface */}
      <section className="rounded-2xl border border-slate-200/80 dark:border-slate-800/80 bg-white/70 dark:bg-slate-900/70 backdrop-blur-md p-5 space-y-3">
        <div className="flex items-center justify-between gap-3 flex-wrap">
          <h2 className="font-semibold flex items-center gap-2"><ShieldAlert size={17} /> Attack surface</h2>
          <button onClick={runAttack} disabled={!files.length || sectionBusy === 'attack'}
            className="px-4 py-2 rounded-xl bg-primary text-white text-sm font-semibold flex items-center gap-2 disabled:opacity-50 hover:opacity-90">
            {sectionBusy === 'attack' ? <Loader2 size={15} className="animate-spin" /> : <ShieldAlert size={15} />} Map entry points
          </button>
        </div>
        <p className="text-xs text-slate-500 dark:text-slate-400">
          Route handlers, untrusted-input reads and scanner sink types per file (heuristic markers with lines —
          presence proves registration/read, not reachability).
        </p>
        {attackResult && (
          <div className="space-y-2 text-sm">
            <p className="text-slate-600 dark:text-slate-300">
              {attackResult.summary.routeHandlers} route handler(s) · {attackResult.summary.inputSources} input source read(s) across{' '}
              {attackResult.summary.files} file(s)
            </p>
            {attackResult.files.filter((f) => f.routes.length > 0 || f.inputSources.length > 0).map((f) => (
              <div key={f.path} className="rounded-lg border border-slate-200 dark:border-slate-800 px-3 py-2">
                <p className="font-mono text-xs">{f.path}</p>
                {f.routes.map((r, idx) => (
                  <p key={idx} className="text-xs text-slate-600 dark:text-slate-300">{r.verb.toUpperCase()} · line {r.line}: {r.handler}</p>
                ))}
                {f.inputSources.map((s, idx) => (
                  <p key={idx} className="text-xs text-slate-500">input: {s.kind} (line {s.line})</p>
                ))}
                {Object.keys(f.sinkTypes).length > 0 && (
                  <p className="text-xs text-rose-500">sinks: {Object.entries(f.sinkTypes).map(([cwe, n]) => `${cwe} ×${n}`).join(', ')}</p>
                )}
              </div>
            ))}
            {attackResult.summary.routeHandlers === 0 && attackResult.summary.inputSources === 0 && (
              <p className="text-slate-500 dark:text-slate-400">No route handlers or entry input reads found in this snapshot.</p>
            )}
          </div>
        )}
      </section>

      <div className="grid grid-cols-1 xl:grid-cols-2 gap-6">
        {/* API surface */}
        <section className="rounded-2xl border border-slate-200/80 dark:border-slate-800/80 bg-white/70 dark:bg-slate-900/70 backdrop-blur-md p-5 space-y-3">
          <div className="flex items-center justify-between gap-3 flex-wrap">
            <h2 className="font-semibold flex items-center gap-2"><GitBranch size={17} /> API surface changes</h2>
            <button onClick={() => { setApiBefore(SAMPLE_API_BEFORE); setApiAfter(SAMPLE_API_AFTER); }}
              className="px-3 py-1.5 rounded-lg text-xs border border-slate-200 dark:border-slate-700 hover:bg-slate-100 dark:hover:bg-slate-800">
              Load sample
            </button>
          </div>
          <p className="text-xs text-slate-500 dark:text-slate-400">
            Paste a Python module before/after. Public signature breaks are flagged with reasons; snapshot
            importers are listed as callers. Python only.
          </p>
          <input value={apiPath} onChange={(e) => setApiPath(e.target.value)} placeholder="Module path, e.g. app/api.py"
            className="w-full rounded-lg border border-slate-200 dark:border-slate-700 bg-transparent px-3 py-1.5 text-sm font-mono" />
          <div className="grid md:grid-cols-2 gap-3">
            <textarea value={apiBefore} onChange={(e) => setApiBefore(e.target.value)} rows={6} placeholder="Before…"
              className="w-full rounded-lg border border-slate-200 dark:border-slate-700 bg-transparent px-3 py-2 text-xs font-mono" />
            <textarea value={apiAfter} onChange={(e) => setApiAfter(e.target.value)} rows={6} placeholder="After…"
              className="w-full rounded-lg border border-slate-200 dark:border-slate-700 bg-transparent px-3 py-2 text-xs font-mono" />
          </div>
          <button onClick={runApiSurface} disabled={!apiAfter.trim() || sectionBusy === 'api-surface'}
            className="px-4 py-2 rounded-xl bg-primary text-white text-sm font-semibold flex items-center gap-2 disabled:opacity-50 hover:opacity-90">
            {sectionBusy === 'api-surface' ? <Loader2 size={15} className="animate-spin" /> : <GitBranch size={15} />} Compare API surface
          </button>
          {apiResult && (
            <div className="space-y-1.5 text-sm">
              <p className="text-slate-600 dark:text-slate-300">
                {apiResult.summary.breakingChanges} breaking · {apiResult.summary.nonBreakingChanges} non-breaking change(s)
                {apiResult.parseErrors.before || apiResult.parseErrors.after
                  ? ` · parse errors: ${apiResult.parseErrors.before ?? ''} ${apiResult.parseErrors.after ?? ''}`
                  : ''}
              </p>
              {apiResult.changes.length === 0 && (
                <p className="text-slate-500 dark:text-slate-400">No public API changes detected between these versions.</p>
              )}
              {apiResult.changes.map((c) => (
                <p key={c.symbol} className="text-xs text-slate-600 dark:text-slate-300">
                  <span className={`font-bold uppercase ${c.breaking ? 'text-rose-500' : 'text-emerald-500'}`}>{c.breaking ? 'breaking' : 'non-breaking'}</span>{' '}
                  <span className="font-mono">{c.symbol}</span> ({c.change}) — {c.reasons.join('; ')}
                  {c.callers.length > 0 ? ` · callers: ${c.callers.join(', ')}` : ''}
                </p>
              ))}
            </div>
          )}
        </section>

        {/* Manifest hygiene */}
        <section className="rounded-2xl border border-slate-200/80 dark:border-slate-800/80 bg-white/70 dark:bg-slate-900/70 backdrop-blur-md p-5 space-y-3">
          <h2 className="font-semibold flex items-center gap-2"><Layers size={17} /> Dependency manifest hygiene</h2>
          <p className="text-xs text-slate-500 dark:text-slate-400">
            Paste a manifest to classify pinning (pinned / range / unpinned / VCS-URL) and spot duplicates.
            Hygiene only — no vulnerability database is consulted.
          </p>
          <div className="flex gap-2">
            <select value={manifestName} onChange={(e) => setManifestName(e.target.value)}
              className="rounded-lg border border-slate-200 dark:border-slate-700 bg-transparent px-3 py-2 text-sm">
              <option value="requirements.txt">requirements.txt</option>
              <option value="package.json">package.json</option>
            </select>
            <button onClick={runManifest} disabled={!manifestText.trim() || sectionBusy === 'manifest'}
              className="px-4 py-2 rounded-xl bg-primary text-white text-sm font-semibold flex items-center gap-2 disabled:opacity-50 hover:opacity-90">
              {sectionBusy === 'manifest' ? <Loader2 size={15} className="animate-spin" /> : <ShieldCheck size={15} />} Analyse manifest
            </button>
          </div>
          <textarea value={manifestText} onChange={(e) => setManifestText(e.target.value)} rows={6}
            placeholder={manifestName === 'package.json' ? '{"dependencies": {"react": "^18.2.0"}}' : 'flask==3.0.0'}
            className="w-full rounded-lg border border-slate-200 dark:border-slate-700 bg-transparent px-3 py-2 text-xs font-mono" />
          {manifestResult && (
            <div className="space-y-1.5 text-sm">
              <p className="text-slate-600 dark:text-slate-300">
                {manifestResult.summary.dependencies} dependencies — {Object.entries(manifestResult.summary.bySpecifierClass).map(([k, v]) => `${k}: ${v}`).join(' · ')}
              </p>
              {manifestResult.findings.map((finding, idx) => (
                <p key={idx} className="text-xs text-amber-600 dark:text-amber-400">{finding.kind}: {finding.message}</p>
              ))}
              {manifestResult.findings.length === 0 && (
                <p className="text-sm text-slate-500 dark:text-slate-400">No hygiene findings (duplicates/editables) in this manifest.</p>
              )}
              <p className="text-xs text-slate-400">{manifestResult.notes}</p>
            </div>
          )}
        </section>
      </div>

      <div className="grid grid-cols-1 xl:grid-cols-2 gap-6">
        {/* Test suggestions */}
        <section className="rounded-2xl border border-slate-200/80 dark:border-slate-800/80 bg-white/70 dark:bg-slate-900/70 backdrop-blur-md p-5 space-y-3">
          <h2 className="font-semibold flex items-center gap-2"><FlaskConical size={17} /> Test suggestions</h2>
          <p className="text-xs text-slate-500 dark:text-slate-400">Skeleton tests from parsed symbols — TODOs need your real inputs and assertions. Nothing is written to your project.</p>
          <div className="flex gap-2">
            <select value={suggestPath} onChange={(e) => setSuggestPath(e.target.value)}
              className="flex-1 rounded-lg border border-slate-200 dark:border-slate-700 bg-transparent px-3 py-2 text-sm">
              <option value="">Select a snapshot file…</option>
              {files.map((f) => <option key={f.path} value={f.path}>{f.path}</option>)}
            </select>
            <button onClick={runSuggest} disabled={sectionBusy === 'suggest'}
              className="px-4 py-2 rounded-xl bg-primary text-white text-sm font-semibold flex items-center gap-2 disabled:opacity-50 hover:opacity-90">
              {sectionBusy === 'suggest' ? <Loader2 size={15} className="animate-spin" /> : <FlaskConical size={15} />} Generate
            </button>
          </div>
          {suggestResult && suggestResult.suggestions.length === 0 && (
            <p className="text-sm text-slate-500 dark:text-slate-400">
              No public functions or classes were found in <span className="font-mono">{suggestResult.path}</span>, so no test skeletons were generated. Pick a file that defines functions.
            </p>
          )}
          {suggestResult && suggestResult.suggestions.length > 0 && (
            <div className="space-y-2">
              <p className="text-xs text-slate-500">Suggested file: <span className="font-mono">{suggestResult.suggestedFilename}</span></p>
              <div className="flex gap-2">
                <button onClick={() => { void navigator.clipboard?.writeText(suggestResult.generatedCode); }}
                  className="px-3 py-1.5 rounded-lg text-xs border border-slate-200 dark:border-slate-700 hover:bg-slate-100 dark:hover:bg-slate-800 flex items-center gap-1.5">
                  <Copy size={13} /> Copy
                </button>
                <button onClick={downloadSuggestions}
                  className="px-3 py-1.5 rounded-lg text-xs border border-slate-200 dark:border-slate-700 hover:bg-slate-100 dark:hover:bg-slate-800 flex items-center gap-1.5">
                  <Download size={13} /> Download
                </button>
              </div>
              <pre className="max-h-64 overflow-auto rounded-lg bg-slate-950 text-slate-100 text-[11px] p-3 whitespace-pre">{suggestResult.generatedCode}</pre>
            </div>
          )}
        </section>

        {/* CI gate */}
        <section className="rounded-2xl border border-slate-200/80 dark:border-slate-800/80 bg-white/70 dark:bg-slate-900/70 backdrop-blur-md p-5 space-y-3">
          <div className="flex items-center justify-between gap-3 flex-wrap">
            <h2 className="font-semibold flex items-center gap-2"><ShieldCheck size={17} /> CI quality gate</h2>
            <button onClick={runGate} disabled={!files.length || sectionBusy === 'gate'}
              className="px-4 py-2 rounded-xl bg-primary text-white text-sm font-semibold flex items-center gap-2 disabled:opacity-50 hover:opacity-90">
              {sectionBusy === 'gate' ? <Loader2 size={15} className="animate-spin" /> : <ShieldCheck size={15} />} Evaluate (defaults)
            </button>
          </div>
          <p className="text-xs text-slate-500 dark:text-slate-400">Default policy: risk ≤ 70, zero cycles, average debt ≤ 40, no high architecture findings. Pin thresholds in your pipeline via the gate API.</p>
          {gateResult && (
            <div className="space-y-1.5">
              <span className={`inline-block px-2.5 py-1 rounded-md border text-xs font-bold uppercase ${gateResult.gate.passed ? verdictStyles.pass : verdictStyles.block}`}>
                {gateResult.gate.passed ? 'Gate passed' : 'Gate failed'}
              </span>
              {gateResult.gate.checks.map((check) => (
                <p key={check.name} className="text-xs text-slate-600 dark:text-slate-300 flex items-center gap-2">
                  {check.passed
                    ? <CheckCircle2 size={13} className="text-emerald-500 shrink-0" />
                    : <AlertTriangle size={13} className="text-rose-500 shrink-0" />}
                  {check.message}
                </p>
              ))}
            </div>
          )}
        </section>
      </div>

      {/* Snapshot trend */}
      <section className="rounded-2xl border border-slate-200/80 dark:border-slate-800/80 bg-white/70 dark:bg-slate-900/70 backdrop-blur-md p-5 space-y-3">
        <div className="flex items-center justify-between gap-3 flex-wrap">
          <h2 className="font-semibold flex items-center gap-2"><History size={17} /> Snapshot trend</h2>
          <div className="flex gap-2">
            <input value={snapshotLabel} onChange={(e) => setSnapshotLabel(e.target.value)} placeholder="Label (optional)"
              className="rounded-lg border border-slate-200 dark:border-slate-700 bg-transparent px-3 py-1.5 text-sm" />
            <button onClick={saveSnapshot} disabled={!files.length || sectionBusy === 'snapshot'}
              className="px-3 py-1.5 rounded-lg text-xs bg-primary text-white font-semibold flex items-center gap-1.5 disabled:opacity-50 hover:opacity-90">
              {sectionBusy === 'snapshot' ? <Loader2 size={13} className="animate-spin" /> : <Save size={13} />} Save snapshot
            </button>
          </div>
        </div>
        {snapshots.length === 0 ? (
          <p className="text-sm text-slate-500 dark:text-slate-400">No snapshots yet. Run an analysis, then save one to start tracking debt and risk over time.</p>
        ) : (
          <div className="overflow-x-auto">
            <table className="w-full text-sm">
              <thead>
                <tr className="text-left text-xs text-slate-400 border-b border-slate-200 dark:border-slate-800">
                  <th className="py-2 pr-3">Label</th><th className="py-2 pr-3">When</th><th className="py-2 pr-3">Files</th>
                  <th className="py-2 pr-3">Avg debt</th><th className="py-2 pr-3">Risk</th><th className="py-2 pr-3">Cycles</th><th className="py-2" />
                </tr>
              </thead>
              <tbody>
                {snapshots.map((row) => (
                  <tr key={row.id} className="border-b border-slate-100 dark:border-slate-800/60 last:border-0">
                    <td className="py-2 pr-3">{row.label || '—'}</td>
                    <td className="py-2 pr-3 text-xs">{row.createdAt ? new Date(row.createdAt).toLocaleString() : 'unknown'}</td>
                    <td className="py-2 pr-3">{row.fileCount}</td>
                    <td className="py-2 pr-3">{row.averageDebt}{row.averageDebtDelta != null && row.averageDebtDelta !== 0 ? ` (${row.averageDebtDelta > 0 ? '+' : ''}${row.averageDebtDelta})` : ''}</td>
                    <td className="py-2 pr-3">{row.riskScore}{row.riskDelta != null && row.riskDelta !== 0 ? ` (${row.riskDelta > 0 ? '+' : ''}${row.riskDelta})` : ''}</td>
                    <td className="py-2 pr-3">{row.cycles}</td>
                    <td className="py-2"><button onClick={() => deleteSnapshot(row.id)} className="text-slate-400 hover:text-rose-500" title="Delete snapshot"><Trash2 size={14} /></button></td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </section>
    </div>
  );
};

export default RepoIntelligence;
