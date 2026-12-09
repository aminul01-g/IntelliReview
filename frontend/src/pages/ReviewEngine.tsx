import React, { useEffect, useState } from 'react';
import { useLocation } from 'react-router-dom';
import api from '../lib/api';
import MonacoEditor from '../components/MonacoEditor';
import SuggestionCard, { IssueType } from '../components/SuggestionCard';
import { 
  Play, 
  Settings, 
  Sparkles, 
  Code2, 
  AlertTriangle,
  FolderGit2,
  Undo2,
  FileCode2
} from 'lucide-react';

interface Project {
  id: number;
  name: string;
}

const ReviewEngine: React.FC = () => {
  const location = useLocation();
  const initialAnalysisId = location.state?.initialAnalysisId;

  const [projects, setProjects] = useState<Project[]>([]);
  const [selectedProjectId, setSelectedProjectId] = useState<number | ''>('');
  const [code, setCode] = useState(`def calculate_risk(age, balance):\n    # TODO: Refactor hardcoded interest variables\n    interest = 0.05\n    \n    if age < 18:\n        return "error: too young"\n    \n    # Security flaw: unsafe eval\n    score = eval("balance * interest")\n    \n    # Inefficient list comprehension\n    factors = [x * 2 for x in range(10) if x % 2 == 0]\n    \n    return score\n`);
  const [language, setLanguage] = useState('python');
  const [filePath, setFilePath] = useState('snippet.py');
  
  const [analysisId, setAnalysisId] = useState<number | null>(null);
  const [issues, setIssues] = useState<IssueType[]>([]);
  const [autoFixes, setAutoFixes] = useState<any[]>([]);
  const [isAnalyzing, setIsAnalyzing] = useState(false);
  const [analysisMetrics, setAnalysisMetrics] = useState<any>(null);
  const [activeFixMessage, setActiveFixMessage] = useState<string | null>(null);
  const [hideRepeats, setHideRepeats] = useState(false);

  // Keep a history of code revisions to support Undo operations
  const [codeHistory, setCodeHistory] = useState<string[]>([]);

  useEffect(() => {
    const fetchProjects = async () => {
      try {
        const response = await api.get('/projects');
        setProjects(response.data);
        if (response.data.length > 0) {
          setSelectedProjectId(response.data[0].id);
        }
      } catch (err) {
        console.error(err);
      }
    };
    fetchProjects();
  }, []);

  // Hydrate from initial analysis redirect if any
  useEffect(() => {
    if (initialAnalysisId) {
      const loadAnalysis = async () => {
        try {
          setIsAnalyzing(true);
          const historyRes = await api.get('/history');
          const item = historyRes.data.find((h: any) => h.analysis_id === initialAnalysisId);
          if (item) {
            setAnalysisId(item.analysis_id);
            setIssues(item.issues || []);
            setLanguage(item.language);
            setFilePath(item.file_path);
            // The history endpoint returns the scanned code + metrics, so
            // findings render against the code they were produced from —
            // not the placeholder sample snippet.
            if (item.original_code) {
              setCode(item.original_code);
            }
            if (item.metrics) {
              setAnalysisMetrics(item.metrics);
            }
            if (item.project_id) {
              setSelectedProjectId(item.project_id);
            }
          }
        } catch (err) {
          console.error(err);
        } finally {
          setIsAnalyzing(false);
        }
      };
      loadAnalysis();
    }
  }, [initialAnalysisId]);

  const handleCodeChange = (val: string | undefined) => {
    if (val !== undefined) {
      setCode(val);
    }
  };

  const updateCode = (newCode: string) => {
    setCodeHistory(prev => [...prev, code]);
    setCode(newCode);
  };

  const handleUndo = () => {
    if (codeHistory.length === 0) return;
    const previous = codeHistory[codeHistory.length - 1];
    setCode(previous);
    setCodeHistory(prev => prev.slice(0, -1));
  };

  const triggerAnalysis = async () => {
    setIsAnalyzing(true);
    setActiveFixMessage(null);
    try {
      const payload = {
        code,
        language,
        file_path: filePath,
        project_id: selectedProjectId ? Number(selectedProjectId) : null,
        options: hideRepeats ? { suppress_repeats: true } : undefined
      };

      const response = await api.post('/review/analyze', payload);
      setAnalysisId(response.data.analysis_id);
      setIssues(response.data.issues || []);
      setAutoFixes(response.data.auto_fixes || []);
      setAnalysisMetrics(response.data.metrics);
    } catch (err: any) {
      console.error(err);
      alert(err.response?.data?.detail || 'Analysis engine failed to run.');
    } finally {
      setIsAnalyzing(false);
    }
  };

  const handleAcceptFix = async (issue: IssueType) => {
    // Record telemetry feedback 'ACCEPT'
    if (analysisId) {
      try {
        await api.post('/review/feedback', {
          analysis_id: analysisId,
          rule_id: issue.type,
          feedback_type: 'ACCEPT',
          suggested_fix: issue.suggestion || ''
        });
      } catch (err) {
        console.error(err);
      }
    }

    // Try applying auto-fix patch if matching key
    // Otherwise fallback to replace code dynamically based on suggestions
    if (issue.suggestion) {
      // Basic replace pattern or regex helper
      let newCode = code;
      
      // If there's an exact auto-fix matching the issues
      const matchingFix = autoFixes.find(f => f.explanation && f.explanation.includes(issue.message));
      if (matchingFix && matchingFix.fixed_code) {
        newCode = matchingFix.fixed_code;
      } else {
        // Fallback string replacement or simple explanation injection
        // Let's prompt user we applied feedback
        alert(`Rule feedback recorded! Telemetry model is learning to accept: ${issue.message}`);
      }

      updateCode(newCode);
      setIssues(prev => prev.filter(i => i.id !== issue.id));
    }
  };

  const handleRejectFix = async (issue: IssueType) => {
    // Record telemetry feedback 'REJECT'
    if (analysisId) {
      try {
        await api.post('/review/feedback', {
          analysis_id: analysisId,
          rule_id: issue.type,
          feedback_type: 'REJECT',
          suggested_fix: ''
        });
      } catch (err) {
        console.error(err);
      }
    }

    setIssues(prev => prev.filter(i => i.id !== issue.id));
  };

  const handleRequestBetterFix = async (issue: IssueType) => {
    setIsAnalyzing(true);
    try {
      const response = await api.post('/review/better-fix', {
        code,
        message: issue.message,
        language
      });
      if (response.data.demo) {
        // Demo mode returns a canned example snippet (in Python, whatever
        // the language) — never overwrite the user's code with it.
        setActiveFixMessage('Demo mode: no LLM API key is configured, so no real fix was generated. Your code was left unchanged.');
        return;
      }
      if (response.data.corrected_code) {
        updateCode(response.data.corrected_code);
        setIssues(prev => prev.filter(i => i.id !== issue.id));
        setActiveFixMessage(`Applied improved AI suggestion for: "${issue.message}"`);
      }
    } catch (err: any) {
      alert('Better AI fix generator failed.');
    } finally {
      setIsAnalyzing(false);
    }
  };

  const handleIgnorePattern = async (issue: IssueType) => {
    try {
      await api.post('/review/ignore-pattern', {
        project_id: selectedProjectId ? Number(selectedProjectId) : null,
        rule_id: issue.type
      });
      setIssues(prev => prev.filter(i => i.type !== issue.type));
      alert(`Rule "${issue.type}" is now ignored for future scans in this workspace.`);
    } catch (err) {
      alert('Failed to ignore rule pattern.');
    }
  };

  // Convert issues list into Monaco markers to highlight problematic rows
  const editorMarkers = issues
    .filter(i => i.line > 0 && i.type !== 'ai_overview')
    .map(i => ({
      line: i.line,
      severity: i.severity,
      message: i.message
    }));

  return (
    <div className="space-y-6">
      {/* Header */}
      <div className="flex flex-col md:flex-row md:items-center justify-between gap-4">
        <div>
          <h2 className="text-3xl font-extrabold tracking-tight bg-gradient-to-r from-slate-900 via-slate-800 to-slate-700 dark:from-white dark:via-slate-200 dark:to-slate-400 bg-clip-text text-transparent">
            Quality Gate Workspace
          </h2>
          <p className="text-sm text-slate-500 dark:text-slate-400">
            Split-screen interactive sandbox: Edit code snippets, apply auto-fixes, and calibrate LLM agents in real time.
          </p>
        </div>

        <div className="flex flex-wrap items-center gap-2">
          {codeHistory.length > 0 && (
            <button
              onClick={handleUndo}
              className="flex items-center gap-1.5 px-3 py-2 rounded-xl border border-slate-200 dark:border-slate-800 hover:bg-slate-50 dark:hover:bg-slate-900 text-xs font-semibold transition-all"
              title="Undo last change"
            >
              <Undo2 size={14} />
              Undo
            </button>
          )}

          <label className="flex items-center gap-1.5 text-xs font-semibold text-slate-500 dark:text-slate-400 cursor-pointer select-none"
            title="Hide findings already reported by your earlier scans of this file">
            <input type="checkbox" checked={hideRepeats} onChange={(e) => setHideRepeats(e.target.checked)} className="accent-primary" />
            Hide repeats
          </label>

          <button
            disabled={isAnalyzing}
            onClick={triggerAnalysis}
            className="flex items-center gap-2 px-5 py-2.5 rounded-xl bg-primary hover:bg-primary/95 text-white text-sm font-semibold transition-all shadow-lg shadow-primary/25 disabled:opacity-50"
          >
            {isAnalyzing ? (
              <>
                <LoaderIcon className="animate-spin" size={16} />
                Auditing Code...
              </>
            ) : (
              <>
                <Play size={16} />
                Trigger Quality Gate
              </>
            )}
          </button>
        </div>
      </div>

      {activeFixMessage && (
        <div className="p-3.5 rounded-xl border border-purple-200/50 dark:border-purple-900/50 bg-purple-500/10 dark:bg-purple-950/20 text-purple-600 dark:text-purple-400 text-xs font-semibold">
          {activeFixMessage}
        </div>
      )}

      {/* Editor & Panel Split View */}
      <div className="grid grid-cols-1 lg:grid-cols-12 gap-6 h-[600px]">
        {/* Left Side: Code Editor Workspace */}
        <div className="lg:col-span-7 flex flex-col space-y-3 h-full">
          <div className="glass p-3 rounded-xl border border-slate-200/50 dark:border-slate-800/40 flex items-center justify-between gap-3 text-xs font-semibold">
            <div className="flex items-center gap-3">
              <div className="flex items-center gap-1.5">
                <FolderGit2 size={13} className="text-slate-400" />
                <select
                  value={selectedProjectId}
                  onChange={(e) => setSelectedProjectId(e.target.value ? Number(e.target.value) : '')}
                  className="bg-transparent text-slate-700 dark:text-slate-300 outline-none"
                >
                  <option value="">No Project (Global)</option>
                  {projects.map((p) => (
                    <option key={p.id} value={p.id}>{p.name}</option>
                  ))}
                </select>
              </div>
              <span className="text-slate-300 dark:text-slate-700">|</span>
              <div className="flex items-center gap-1.5">
                <FileCode2 size={13} className="text-slate-400" />
                <input
                  type="text"
                  value={filePath}
                  onChange={(e) => setFilePath(e.target.value)}
                  className="bg-transparent text-slate-700 dark:text-slate-300 outline-none w-28 font-mono"
                  placeholder="filename.py"
                />
              </div>
            </div>

            <div className="flex items-center gap-3">
              <select
                value={language}
                onChange={(e) => setLanguage(e.target.value)}
                className="bg-transparent text-slate-700 dark:text-slate-300 outline-none capitalize"
              >
                <option value="python">Python</option>
                <option value="javascript">Javascript</option>
                <option value="typescript">Typescript</option>
                <option value="java">Java</option>
                <option value="cpp">C++</option>
              </select>
            </div>
          </div>

          <div className="flex-1 min-h-0">
            <MonacoEditor
              value={code}
              onChange={handleCodeChange}
              language={language}
              markers={editorMarkers}
            />
          </div>
        </div>

        {/* Right Side: Code Review Comments Workspace */}
        <div className="lg:col-span-5 flex flex-col h-full overflow-hidden">
          <div className="glass p-4 rounded-xl border border-slate-200/50 dark:border-slate-800/40 mb-3 flex items-center justify-between shrink-0">
            <div className="flex items-center gap-2">
              <Sparkles size={16} className="text-purple-500 animate-pulse" />
              <h3 className="text-sm font-extrabold">Agent Quality Audit</h3>
            </div>
            {analysisMetrics && (
              <span className="text-[10px] font-bold text-emerald-500 bg-emerald-500/10 px-2 py-0.5 rounded border border-emerald-500/20">
                Complexity: {analysisMetrics.cyclomatic_complexity || 1}
              </span>
            )}
          </div>

          <div className="flex-1 overflow-y-auto space-y-3.5 pr-1 pb-4">
            {issues.length === 0 ? (
              <div className="flex flex-col items-center justify-center h-full p-8 border border-dashed border-slate-200 dark:border-slate-800 rounded-2xl bg-white/40 dark:bg-slate-900/10 text-center">
                <Code2 className="text-slate-300 dark:text-slate-700 mb-3" size={36} />
                <h4 className="text-sm font-bold text-slate-700 dark:text-slate-300">Sandbox Ready</h4>
                <p className="text-xs text-slate-400 mt-1 max-w-xs mx-auto leading-relaxed">
                  Write or paste code in the Monaco Editor, and click "Trigger Quality Gate" to run AST static scans & parallel LLM agents.
                </p>
              </div>
            ) : (
              issues.map((issue) => (
                <SuggestionCard
                  key={issue.id}
                  issue={issue}
                  onAccept={handleAcceptFix}
                  onReject={handleRejectFix}
                  onRequestBetterFix={handleRequestBetterFix}
                  onIgnorePattern={handleIgnorePattern}
                />
              ))
            )}
          </div>
        </div>
      </div>
    </div>
  );
};

const LoaderIcon = ({ className, size }: { className?: string, size?: number }) => (
  <svg 
    className={`animate-spin ${className}`} 
    xmlns="http://www.w3.org/2000/svg" 
    fill="none" 
    viewBox="0 0 24 24"
    width={size}
    height={size}
  >
    <circle className="opacity-25" cx="12" cy="12" r="10" stroke="currentColor" strokeWidth="4"></circle>
    <path className="opacity-75" fill="currentColor" d="M4 12a8 8 0 018-8V0C5.373 0 0 5.373 0 12h4zm2 5.291A7.962 7.962 0 014 12H0c0 3.042 1.135 5.824 3 7.938l3-2.647z"></path>
  </svg>
);

export default ReviewEngine;
