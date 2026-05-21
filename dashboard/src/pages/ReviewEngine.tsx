import React, { useState, useEffect, useRef, useMemo } from 'react'
import * as Lucide from 'lucide-react'
import { useWebSocket } from '@/hooks/useWebSocket'
import { useAuth } from '@/contexts/AuthContext'
import { useSubmitAnalysis, useAnalysisTaskStatus, useSubmitSnippetAnalysis, isDiffFormat, guessLanguage } from '@/hooks/useAnalysisTask'
import { useTelemetryFeedback } from '@/hooks/useTelemetryFeedback'
import { useReviewFeedback } from '@/hooks/useReviewFeedback'

const { 
  FileCode, Play, AlertCircle, CheckCircle, Code, GitBranch, Sparkles, Terminal, 
  Settings, Check, X, ShieldAlert, Cpu, Eye, Layout, AlertTriangle, Layers, 
  HelpCircle, ChevronDown, ChevronRight, Copy, RefreshCw, Trash2, ArrowRight, BookOpen, Clipboard
} = Lucide as any

// Custom CSS styling injected via component for absolute glassmorphic precision
const GlassStyles = () => (
  <style>{`
    .glass-panel {
      background: rgba(15, 12, 28, 0.7);
      backdrop-filter: blur(20px) saturate(180%);
      -webkit-backdrop-filter: blur(20px) saturate(180%);
      border: 1px solid rgba(255, 255, 255, 0.08);
      box-shadow: 0 8px 32px 0 rgba(0, 0, 0, 0.37);
    }
    .glass-card {
      background: rgba(255, 255, 255, 0.02);
      backdrop-filter: blur(12px);
      border: 1px solid rgba(255, 255, 255, 0.05);
      transition: all 0.3s cubic-bezier(0.4, 0, 0.2, 1);
    }
    .glass-card:hover {
      background: rgba(255, 255, 255, 0.05);
      border-color: rgba(168, 85, 247, 0.25);
      transform: translateY(-2px);
      box-shadow: 0 12px 30px rgba(168, 85, 247, 0.15);
    }
    .gradient-border-indigo {
      position: relative;
    }
    .gradient-border-indigo::after {
      content: '';
      position: absolute;
      inset: 0;
      border-radius: inherit;
      padding: 1px;
      background: linear-gradient(135deg, rgba(99, 102, 241, 0.5), rgba(168, 85, 247, 0.5));
      -webkit-mask: linear-gradient(#fff 0 0) content-box, linear-gradient(#fff 0 0);
      -webkit-mask-composite: xor;
      mask-composite: exclude;
      pointer-events: none;
    }
    .text-gradient {
      background: linear-gradient(135deg, #a78bfa 0%, #818cf8 50%, #60a5fa 100%);
      -webkit-background-clip: text;
      -webkit-text-fill-color: transparent;
    }
    .custom-scroller {
      --scrollbar-thumb: rgba(168, 85, 247, 0.3);
      --scrollbar-track: rgba(255, 255, 255, 0.02);
      scrollbar-color: var(--scrollbar-thumb) var(--scrollbar-track);
      scrollbar-width: thin;
    }
    @supports not (scrollbar-color: auto) {
      .custom-scroller::-webkit-scrollbar {
        width: 8px;
        height: 8px;
      }
      .custom-scroller::-webkit-scrollbar-thumb {
        background: var(--scrollbar-thumb);
        border-radius: 9999px;
      }
      .custom-scroller::-webkit-scrollbar-track {
        background: var(--scrollbar-track);
      }
    }
    .animate-pulse-subtle {
      animation: pulse-subtle 2s infinite;
    }
    @keyframes pulse-subtle {
      0%, 100% { opacity: 1; transform: scale(1); }
      50% { opacity: 0.85; transform: scale(0.98); }
    }
  `}</style>
)

// Subcomponent: Interactive Suggestion Card for findings
const SuggestionCard = ({ 
  suggestion, 
  taskId, 
  codeSnippet, 
  onApplyFix, 
  projectId 
}: { 
  suggestion: any; 
  taskId?: string; 
  codeSnippet?: string; 
  onApplyFix?: (code: string) => void; 
  projectId?: number 
}) => {
  const [resolved, setResolved] = useState(false)
  const [ignored, setIgnored] = useState(false)
  const [showEvidence, setShowEvidence] = useState(false)
  const [isRequestingFix, setIsRequestingFix] = useState(false)
  const [betterFixComment, setBetterFixComment] = useState('')
  const [showBetterFixInput, setShowBetterFixInput] = useState(false)
  const telemetry = useTelemetryFeedback()
  const { requestBetterFix, ignorePattern } = useReviewFeedback()
  const [feedbackMsg, setFeedbackMsg] = useState<{ text: string; type: 'info' | 'error' | 'success' } | null>(null)

  const handleAction = (action: 'accept' | 'reject') => {
    setFeedbackMsg(null)
    const suggestionId = suggestion.id || suggestion.rule_id || 'UNKNOWN_ID'
    const ruleType = suggestion.type || suggestion.rule_id || 'UNKNOWN_RULE'

    telemetry.mutate(
      {
        suggestion_id: suggestionId,
        rule_type: ruleType,
        action,
        task_id: taskId,
        line_number: suggestion.line || 0
      },
      {
        onSuccess: () => {
          if (action === 'accept') {
            setResolved(true)
            if (suggestion.quick_fix && onApplyFix) {
              onApplyFix(suggestion.quick_fix)
              setFeedbackMsg({ text: 'Suggestion accepted and code updated successfully!', type: 'success' })
            } else if (suggestion.suggestion && onApplyFix) {
              // Fallback to suggestion text if quick_fix isn't present
              onApplyFix(suggestion.suggestion)
              setFeedbackMsg({ text: 'Suggestion accepted and code updated successfully!', type: 'success' })
            } else {
              setFeedbackMsg({ text: 'Telemetry logged. (No autofix patch available for this finding)', type: 'info' })
            }
          } else {
            setResolved(true)
            setFeedbackMsg({ text: 'Finding dismissed successfully.', type: 'info' })
          }
        },
        onError: (err: any) => {
          setFeedbackMsg({ text: err?.message || 'Failed to send feedback telemetry.', type: 'error' })
        }
      }
    )
  }

  const handleIgnorePattern = async () => {
    setFeedbackMsg(null)
    const suggestionId = suggestion.id || suggestion.rule_id || 'UNKNOWN_ID'
    const ruleType = suggestion.type || suggestion.rule_id || 'UNKNOWN_RULE'
    
    try {
      await ignorePattern.mutateAsync({
        finding_id: suggestionId,
        action: 'ignore_pattern',
        comment: 'Suppressed via IntelliReview workspace interface',
        issue_type: ruleType,
        project_id: projectId
      })
      setFeedbackMsg({ text: 'Pattern registered for global suppression in future reviews.', type: 'success' })
      setIgnored(true)
    } catch (e: any) {
      setFeedbackMsg({ text: e?.response?.data?.detail || e?.message || 'Failed to suppress pattern.', type: 'error' })
    }
  }

  const handleRequestBetterFix = async (e: React.FormEvent) => {
    e.preventDefault()
    if (!betterFixComment.trim()) return

    setFeedbackMsg(null)
    setIsRequestingFix(true)
    const suggestionId = suggestion.id || suggestion.rule_id || 'UNKNOWN_ID'
    const ruleType = suggestion.type || suggestion.rule_id || 'UNKNOWN_RULE'

    try {
      const res = await requestBetterFix.mutateAsync({
        finding_id: suggestionId,
        action: 'request_better_fix',
        comment: betterFixComment,
        code_snippet: codeSnippet,
        issue_type: ruleType,
        analysis_id: taskId ? parseInt(taskId) : undefined,
        project_id: projectId
      })
      if (res.replacement_code && onApplyFix) {
        onApplyFix(res.replacement_code)
        setFeedbackMsg({ text: 'Succeeded! Better fix applied to your workspace editor.', type: 'success' })
        setShowBetterFixInput(false)
        setBetterFixComment('')
      } else {
        setFeedbackMsg({ text: 'Fix generated, but no replacement code returned.', type: 'info' })
      }
    } catch (e: any) {
      setFeedbackMsg({ text: e?.response?.data?.detail || e?.message || 'Failed to request improved fix.', type: 'error' })
    } finally {
      setIsRequestingFix(false)
    }
  }

  if (ignored) {
    return (
      <div className="border border-purple-500/30 rounded-lg p-3 opacity-60 text-xs flex items-center justify-between bg-purple-950/20 animate-fade-out duration-300">
        <span className="text-purple-400 font-semibold flex items-center gap-1.5">
          <Layers className="h-3.5 w-3.5" /> Pattern Suppressed Globally
        </span>
        <span className="text-muted-foreground">Will ignore '{suggestion.type}' in future</span>
      </div>
    )
  }

  if (resolved) {
    return (
      <div className="border border-emerald-500/30 rounded-lg p-3 opacity-60 text-xs flex items-center justify-between bg-emerald-950/20">
        <span className="text-emerald-400 font-semibold flex items-center gap-1.5">
          <CheckCircle className="h-3.5 w-3.5" /> Handled / Fixed
        </span>
        <span className="text-muted-foreground">{suggestion.title || 'Technical finding resolved'}</span>
      </div>
    )
  }

  // Determine severity border and background styling
  const severityColors = {
    important: 'border-rose-500/30 bg-rose-500/5 hover:border-rose-500/50 text-rose-200',
    nit: 'border-amber-500/30 bg-amber-500/5 hover:border-amber-500/50 text-amber-200',
    preexisting: 'border-purple-500/30 bg-purple-500/5 hover:border-purple-500/50 text-purple-200',
  }[suggestion.severity as 'important' | 'nit' | 'preexisting'] || 'border-border/50 bg-background/50 text-foreground'

  const badgeColors = {
    important: 'bg-rose-500/10 text-rose-400 border-rose-500/30',
    nit: 'bg-amber-500/10 text-amber-400 border-amber-500/30',
    preexisting: 'bg-purple-500/10 text-purple-400 border-purple-500/30',
  }[suggestion.severity as 'important' | 'nit' | 'preexisting'] || 'bg-muted text-muted-foreground'

  return (
    <div className={`border rounded-lg p-4 transition-all duration-300 shadow-lg relative overflow-hidden ${severityColors}`}>
      {/* Decorative backdrop glow */}
      <div className="absolute -right-16 -top-16 w-32 h-32 bg-primary/5 rounded-full blur-3xl pointer-events-none" />

      {/* Header Info */}
      <div className="flex items-start justify-between gap-4 mb-3">
        <div className="flex items-start gap-2.5">
          <div className={`rounded p-1.5 border mt-0.5 ${badgeColors}`}>
            {suggestion.severity === 'important' ? <ShieldAlert className="h-4 w-4" /> : 
             suggestion.severity === 'nit' ? <AlertTriangle className="h-4 w-4" /> : 
             <Cpu className="h-4 w-4" />}
          </div>
          <div>
            <div className="flex flex-wrap items-center gap-2">
              <h3 className="text-sm font-semibold text-foreground tracking-tight">
                {suggestion.title || suggestion.message || 'Technical Debt Finding'}
              </h3>
              <span className={`text-[10px] font-bold uppercase tracking-wider px-2 py-0.5 rounded-full border ${badgeColors}`}>
                {suggestion.severity}
              </span>
              {suggestion.cwe && (
                <span className="text-[10px] font-mono bg-blue-500/10 text-blue-400 border border-blue-500/30 px-2 py-0.5 rounded">
                  {suggestion.cwe}
                </span>
              )}
            </div>
            <p className="text-[11px] text-muted-foreground mt-1 flex items-center gap-2">
              <span>Line {suggestion.line || 'File-wide'}</span>
              {suggestion.type && (
                <>
                  <span className="text-muted-foreground/30">•</span>
                  <span className="font-mono">{suggestion.type}</span>
                </>
              )}
            </p>
          </div>
        </div>
      </div>

      {/* Narrative (Behavior focus) */}
      <div className="space-y-3.5 text-xs">
        <p className="text-muted-foreground leading-relaxed">
          {suggestion.message || 'No description available for this finding.'}
        </p>

        {/* Design Constraint violation badge */}
        {suggestion.design_constraint && (
          <div className="bg-amber-500/10 border border-amber-500/20 text-amber-400 rounded-md p-2 text-[11px] flex items-start gap-2">
            <Settings className="h-3.5 w-3.5 shrink-0 mt-0.5" />
            <div>
              <span className="font-bold">DESIGN CONSTRAINT VIOLATION:</span> {suggestion.design_constraint}
            </div>
          </div>
        )}

        {/* Expandable Evidence / Reproduction Section */}
        {suggestion.evidence && (
          <div className="space-y-1">
            <button
              type="button"
              onClick={() => setShowEvidence(!showEvidence)}
              className="text-[11px] text-purple-400 hover:text-purple-300 font-semibold flex items-center gap-1 transition"
            >
              {showEvidence ? <ChevronDown className="h-3 w-3" /> : <ChevronRight className="h-3 w-3" />}
              {showEvidence ? 'Hide Reproduction Evidence' : 'View Reproduction Steps'}
            </button>
            
            {showEvidence && (
              <div className="bg-slate-950/70 border border-slate-800 rounded p-3 text-[11px] font-mono text-slate-300 space-y-2 mt-1 animate-in slide-in-from-top-1 duration-200">
                <div className="text-[10px] text-purple-400 font-bold uppercase tracking-wider border-b border-slate-800 pb-1 flex items-center gap-1.5">
                  <Terminal className="h-3.5 w-3.5" /> Automated Test / Vulnerable Sink
                </div>
                {suggestion.evidence.test_case && (
                  <div>
                    <span className="text-slate-400">Test Case:</span>
                    <pre className="mt-1 bg-black/40 p-2 rounded text-slate-200 overflow-x-auto max-w-full custom-scroller">{suggestion.evidence.test_case}</pre>
                  </div>
                )}
                {suggestion.evidence.steps_to_reproduce && (
                  <div>
                    <span className="text-slate-400">Reproduction Pathway:</span>
                    <ol className="list-decimal pl-4 mt-1 space-y-1 text-slate-400">
                      {suggestion.evidence.steps_to_reproduce.map((step: string, i: number) => (
                        <li key={i}>{step}</li>
                      ))}
                    </ol>
                  </div>
                )}
              </div>
            )}
          </div>
        )}

        {/* Suggestion Preview (Original vs Target autofix diff) */}
        {suggestion.suggestion && (
          <div className="space-y-1.5">
            <span className="text-[11px] font-bold text-muted-foreground flex items-center gap-1.5">
              <Sparkles className="h-3.5 w-3.5 text-purple-400" /> Proposed Fix Patch
            </span>
            <pre className="p-2.5 rounded bg-black/40 border border-slate-800 text-[11px] font-mono text-emerald-400 overflow-x-auto max-w-full custom-scroller">
              {suggestion.suggestion}
            </pre>
          </div>
        )}

        {/* Action Panel */}
        <div className="pt-2 flex flex-wrap items-center justify-between gap-3 border-t border-white/5">
          <div className="flex gap-2">
            {(suggestion.quick_fix || suggestion.suggestion) ? (
              <button
                type="button"
                onClick={() => handleAction('accept')}
                className="bg-emerald-500 hover:bg-emerald-600 text-white font-semibold px-3 py-1.5 rounded text-[11px] flex items-center gap-1 transition shadow-md"
              >
                <Check className="h-3.5 w-3.5" /> Apply Autofix
              </button>
            ) : (
              <button
                type="button"
                onClick={() => handleAction('accept')}
                className="bg-slate-800 hover:bg-slate-700 text-slate-200 border border-slate-700 font-semibold px-3 py-1.5 rounded text-[11px] flex items-center gap-1 transition"
              >
                <Check className="h-3.5 w-3.5" /> Resolve Finding
              </button>
            )}
            <button
              type="button"
              onClick={() => handleAction('reject')}
              className="bg-white/5 hover:bg-white/10 text-rose-400 border border-rose-500/20 font-medium px-2.5 py-1.5 rounded text-[11px] transition"
            >
              Dismiss
            </button>
          </div>

          <div className="flex gap-1.5">
            <button
              type="button"
              onClick={() => setShowBetterFixInput(!showBetterFixInput)}
              className="bg-white/5 hover:bg-white/10 text-purple-400 border border-purple-500/20 font-medium px-2.5 py-1.5 rounded text-[11px] flex items-center gap-1 transition"
            >
              <RefreshCw className={`h-3 w-3 ${isRequestingFix ? 'animate-spin' : ''}`} /> Improved Fix
            </button>
            <button
              type="button"
              onClick={handleIgnorePattern}
              className="bg-white/5 hover:bg-white/10 text-muted-foreground border border-white/5 font-medium px-2.5 py-1.5 rounded text-[11px] flex items-center gap-1 transition"
            >
              <X className="h-3 w-3" /> Ignore Pattern
            </button>
          </div>
        </div>

        {/* Interactive Prompt for Better Fix */}
        {showBetterFixInput && (
          <form onSubmit={handleRequestBetterFix} className="bg-black/30 border border-purple-500/20 rounded-md p-3 space-y-2 mt-2 animate-in slide-in-from-top-2 duration-300">
            <label className="block text-[11px] font-bold text-purple-300">
              Provide instructions to guide the AI patch generator:
            </label>
            <textarea
              className="w-full bg-slate-900 border border-slate-700 rounded p-2 text-xs font-mono text-slate-100 focus:outline-none focus:ring-1 focus:ring-purple-500 resize-none h-16 leading-normal"
              placeholder="e.g. Use python standard library only, avoid external packages, or optimize for speed..."
              value={betterFixComment}
              onChange={(e) => setBetterFixComment(e.target.value)}
              disabled={isRequestingFix}
            />
            <div className="flex justify-end gap-2">
              <button
                type="button"
                onClick={() => setShowBetterFixInput(false)}
                className="bg-transparent hover:bg-white/5 text-muted-foreground px-2 py-1 rounded text-[10px] font-semibold transition"
                disabled={isRequestingFix}
              >
                Cancel
              </button>
              <button
                type="submit"
                className="glow-button-primary text-white px-3 py-1 rounded text-[10px] font-bold flex items-center gap-1 transition disabled:opacity-50"
                disabled={isRequestingFix || !betterFixComment.trim()}
              >
                {isRequestingFix ? (
                  <>
                    <RefreshCw className="h-3 w-3 animate-spin" /> Regenerating...
                  </>
                ) : (
                  <>
                    <Sparkles className="h-3 w-3" /> Generate Better Fix
                  </>
                )}
              </button>
            </div>
          </form>
        )}

        {/* Localized Notification feedback */}
        {feedbackMsg && (
          <div className={`mt-2 p-2.5 rounded text-[11px] flex items-center gap-2 border ${
            feedbackMsg.type === 'success' ? 'bg-emerald-950/20 border-emerald-500/30 text-emerald-400' :
            feedbackMsg.type === 'error' ? 'bg-rose-950/20 border-rose-500/30 text-rose-400' :
            'bg-blue-950/20 border-blue-500/30 text-blue-400'
          }`}>
            <AlertCircle className="h-3.5 w-3.5 shrink-0" />
            <span>{feedbackMsg.text}</span>
          </div>
        )}
      </div>
    </div>
  )
}

const ReviewEngine = () => {
  const [diffInput, setDiffInput] = useState('')
  const [baseSha, setBaseSha] = useState('')
  const [headSha, setHeadSha] = useState('')
  const [activeTaskId, setActiveTaskId] = useState<string | null>(null)
  const [timeoutReached, setTimeoutReached] = useState(false)
  const [fallbackDetected, setFallbackDetected] = useState(false)
  const [activeWorkspaceTab, setActiveWorkspaceTab] = useState<'editor' | 'diff'>('editor')
  
  // Group findings accordion open states
  const [openAccordions, setOpenAccordions] = useState({
    important: true,
    nits: true,
    preexisting: false,
  })

  // Nit Drawer collapse details
  const [showNitDrawer, setShowNitDrawer] = useState(false)

  const timeoutRef = useRef<ReturnType<typeof setTimeout> | null>(null)
  const textareaRef = useRef<HTMLTextAreaElement>(null)
  const lineNumbersRef = useRef<HTMLDivElement>(null)

  // Dual-mode: snippet analysis (synchronous) vs diff review (async/polling)
  const [snippetResult, setSnippetResult] = useState<any>(null)
  const [snippetError, setSnippetError] = useState<string | null>(null)
  const token = localStorage.getItem('auth_token') || null
  const { status: wsStatus, isConnected } = useWebSocket(activeTaskId, token)

  const submitDiffMutation = useSubmitAnalysis()
  const submitSnippetMutation = useSubmitSnippetAnalysis()
  const { data: taskData, isLoading: isPolling } = useAnalysisTaskStatus(activeTaskId)

  // Auto-detect mode from input
  const detectedMode = diffInput.trim() ? (isDiffFormat(diffInput) ? 'diff' : 'snippet') : null
  const detectedLanguage = detectedMode === 'snippet' ? guessLanguage(diffInput) : null

  // Code editor synchronized scrolling
  const handleEditorScroll = () => {
    if (textareaRef.current && lineNumbersRef.current) {
      lineNumbersRef.current.scrollTop = textareaRef.current.scrollTop
    }
  }

  // Clear workspace input helper
  const handleClearWorkspace = () => {
    setDiffInput('')
    setSnippetResult(null)
    setSnippetError(null)
    setActiveTaskId(null)
  }

  // Example paste helper
  const handlePasteExample = () => {
    const exampleSnippet = `import os
import sys

def process_data(user_input):
    # SECURITY FINDING: SQL Injection risk
    query = "SELECT * FROM users WHERE username = '%s'" % user_input
    print("Executing query: " + query)
    
    # PERFORMANCE FINDING: Large duplication loop
    data = []
    for i in range(1000):
        for j in range(10):
            data.append(i * j)
            
    # STYLE FINDING: Unused imports & magic numbers
    SECRET_KEY = 42  # Magic number
    return query
`
    setDiffInput(exampleSnippet)
    setActiveWorkspaceTab('editor')
  }

  useEffect(() => {
    setTimeoutReached(false)
    setFallbackDetected(false)

    if (timeoutRef.current) {
      clearTimeout(timeoutRef.current)
    }

    if ((taskData?.status === 'processing' || taskData?.status === 'pending') && activeTaskId) {
      timeoutRef.current = setTimeout(() => {
        setTimeoutReached(true)
      }, 60000)
    }

    return () => {
      if (timeoutRef.current) {
        clearTimeout(timeoutRef.current)
      }
    }
  }, [taskData, activeTaskId])

  useEffect(() => {
    if (taskData?.fallback === true) {
      setFallbackDetected(true)
    }
  }, [taskData])

  const handleSubmit = (e: React.FormEvent) => {
    e.preventDefault()
    if (!diffInput.trim()) return

    // Reset previous results
    setSnippetResult(null)
    setSnippetError(null)
    setActiveTaskId(null)

    if (isDiffFormat(diffInput)) {
      // ── Diff mode: async via Celery/polling ──
      submitDiffMutation.mutate(
        { 
          diff: diffInput,
          base_sha: baseSha.trim() || undefined,
          head_sha: headSha.trim() || undefined
        },
        {
          onSuccess: (data: any) => {
            setActiveTaskId(data.task_id)
          }
        }
      )
    } else {
      // ── Snippet mode: synchronous full static analysis ──
      const language = guessLanguage(diffInput)
      submitSnippetMutation.mutate(
        { code: diffInput, language, file_path: `review.${language === 'python' ? 'py' : language === 'javascript' ? 'js' : language === 'java' ? 'java' : 'py'}` },
        {
          onSuccess: (data: any) => {
            setSnippetResult(data)
          },
          onError: (error: any) => {
            setSnippetError(error?.response?.data?.detail || error?.message || 'Analysis failed')
          }
        }
      )
    }
  }

  // ── Compute display state from either mode ──
  const isSubmitting = submitDiffMutation.isPending || submitSnippetMutation.isPending
  const isAnalyzingDiff = Boolean((isPolling && activeTaskId) || taskData?.status === 'processing' || taskData?.status === 'PENDING')
  const isAnalyzing = isSubmitting || isAnalyzingDiff

  // Diff mode results
  const diffCompleted = taskData?.status === 'SUCCESS' || taskData?.status === 'completed'
  const diffFailed = taskData?.status === 'FAILURE' || taskData?.status === 'failed'
  const diffIssues = taskData?.result?.findings || taskData?.result?.issues || []
  const diffVerdict = taskData?.result?.verdict
  const diffDebtHours = taskData?.result?.total_debt_hours

  // Snippet mode results
  const snippetCompleted = snippetResult !== null
  const snippetIssues = snippetResult?.issues || []
  const snippetMetrics = snippetResult?.metrics

  // Unified state
  const hasResults = snippetCompleted || diffCompleted
  const hasFailed = diffFailed || snippetError !== null
  const issues = snippetCompleted ? snippetIssues : diffIssues
  const verdict = snippetCompleted
    ? (snippetIssues.length > 0
        ? `Found ${snippetIssues.length} issue${snippetIssues.length !== 1 ? 's' : ''} across ${snippetMetrics?.lines_of_code ?? '?'} lines of code.`
        : 'No issues found — code looks clean.')
    : diffVerdict
  const totalDebtHours = snippetCompleted ? undefined : diffDebtHours

  // Rebuild workspace line numbering support
  const lineCount = useMemo(() => {
    return diffInput.split('\n').length
  }, [diffInput])

  const lineNumbers = useMemo(() => {
    return Array.from({ length: lineCount }, (_, i) => i + 1)
  }, [lineCount])

  // Extract executive AI overview issue if present
  const aiOverviewIssue = useMemo(() => {
    return issues.find((i: any) => i.type === 'ai_overview' || i.type === 'ai_general_review')
  }, [issues])

  // Extract other actual code findings and filter out overview issue
  const codeFindings = useMemo(() => {
    return issues.filter((i: any) => i.type !== 'ai_overview' && i.type !== 'ai_general_review')
  }, [issues])

  // Partition findings by calibrated severity
  const categorizedFindings = useMemo(() => {
    const partitioned = {
      important: [] as any[],
      nit: [] as any[],
      preexisting: [] as any[],
    }

    codeFindings.forEach((i: any) => {
      // Normalize severity classification
      const severity = String(i.severity).toLowerCase()
      if (severity === 'important' || severity === 'critical' || severity === 'high') {
        partitioned.important.push(i)
      } else if (severity === 'nit' || severity === 'low' || severity === 'style') {
        partitioned.nit.push(i)
      } else {
        partitioned.preexisting.push(i)
      }
    })

    return partitioned
  }, [codeFindings])

  const totalNits = categorizedFindings.nit.length

  // High performance SVG gauges parameters
  const complexityGaugePercentage = useMemo(() => {
    if (!snippetMetrics?.complexity) return 0
    // Map average complexity 1-30 to a percentage
    return Math.min(100, Math.max(5, (snippetMetrics.complexity / 25) * 100))
  }, [snippetMetrics])

  const maintainabilityGaugePercentage = useMemo(() => {
    if (!snippetMetrics?.maintainability_index) return 100
    // Maintainability is 0-100 (where 100 is best)
    return Math.min(100, Math.max(0, snippetMetrics.maintainability_index))
  }, [snippetMetrics])

  // visual diff mode renderer helper
  const renderedVisualDiff = useMemo(() => {
    if (!diffInput.trim()) return null
    const lines = diffInput.split('\n')
    return (
      <div className="bg-slate-950/80 border border-white/5 rounded-md p-4 font-mono text-[11px] leading-relaxed text-slate-300 overflow-auto h-full custom-scroller">
        {lines.map((line, idx) => {
          let bgClass = 'bg-transparent text-slate-300'
          let lineIndicator = ' '
          
          if (line.startsWith('+') && !line.startsWith('+++')) {
            bgClass = 'bg-emerald-500/10 text-emerald-300 border-l-2 border-emerald-500 pl-2'
            lineIndicator = '+'
          } else if (line.startsWith('-') && !line.startsWith('---')) {
            bgClass = 'bg-rose-500/10 text-rose-300 border-l-2 border-rose-500 pl-2'
            lineIndicator = '-'
          } else if (line.startsWith('@@')) {
            bgClass = 'bg-indigo-500/10 text-indigo-300 font-semibold italic text-[10px]'
            lineIndicator = 'M'
          }

          return (
            <div key={idx} className={`flex items-start py-0.5 border-b border-white/2 ${bgClass}`}>
              <span className="w-8 shrink-0 text-slate-500 select-none text-right pr-2 border-r border-white/5 mr-2">
                {idx + 1}
              </span>
              <span className="w-4 shrink-0 text-slate-500 select-none">{lineIndicator}</span>
              <span className="whitespace-pre overflow-x-auto custom-scroller flex-1">{line.slice(1) || line}</span>
            </div>
          )
        })}
      </div>
    )
  }, [diffInput])

  return (
    <div className="space-y-6 flex flex-col h-[calc(100vh-6.5rem)] relative overflow-hidden bg-slate-950 text-slate-100">
      <GlassStyles />

      {/* Modern High-Fidelity Workspace Header */}
      <div className="flex flex-wrap items-center justify-between gap-4 shrink-0 bg-slate-900/60 p-4 border border-white/5 rounded-xl glass-panel relative overflow-hidden">
        {/* Glow behind header */}
        <div className="absolute top-0 left-1/4 w-96 h-12 bg-primary/20 rounded-full blur-3xl pointer-events-none" />

        <div className="flex items-center gap-3">
          <div className="rounded-lg bg-gradient-to-br from-indigo-500 to-purple-600 p-2.5 shadow-lg shadow-indigo-500/15">
            <Sparkles className="h-5 w-5 text-white" />
          </div>
          <div>
            <h1 className="text-xl font-bold tracking-tight text-gradient flex items-center gap-2">
              Advanced Review Engine <span className="text-[10px] uppercase font-bold tracking-widest bg-primary/20 border border-primary/30 px-2 py-0.5 rounded text-primary">v2.0</span>
            </h1>
            <p className="text-xs text-slate-400">Automated static architecture and feedback calibrated code verification.</p>
          </div>
        </div>

        {/* Live Workspace Actions & WS status */}
        <div className="flex items-center gap-3">
          {detectedMode && (
            <div className={`flex items-center gap-2 px-3 py-1 rounded-full text-xs font-semibold border transition-colors ${
              detectedMode === 'snippet'
                ? 'bg-blue-500/10 text-blue-400 border-blue-500/20'
                : 'bg-purple-500/10 text-purple-400 border-purple-500/20'
            }`}>
              {detectedMode === 'snippet' ? <Code className="h-3.5 w-3.5" /> : <GitBranch className="h-3.5 w-3.5" />}
              {detectedMode === 'snippet' ? `Code Snippet · ${detectedLanguage}` : 'Unified Git Diff'}
            </div>
          )}

          {activeTaskId && (
            <div className="flex items-center gap-2 text-xs bg-indigo-950/40 border border-indigo-500/20 rounded-full px-3 py-1">
              <span className={`w-2 h-2 rounded-full ${isConnected ? 'bg-emerald-500 animate-pulse' : 'bg-amber-500'}`} />
              <span className="text-slate-400 font-medium">WS Session: {isConnected ? 'Active' : 'Connecting'}</span>
            </div>
          )}
        </div>
      </div>

      {/* Main Dual-Panel Workspace split */}
      <div className="grid grid-cols-1 lg:grid-cols-2 gap-6 flex-1 min-h-0 relative">
        
        {/* LEFT PANEL: Workspace Inputs / Code Editor */}
        <div className="flex flex-col border border-white/5 rounded-xl bg-slate-900/40 p-4 min-h-0 glass-panel">
          <div className="flex items-center justify-between border-b border-white/5 pb-2.5 mb-3 shrink-0">
            <div className="flex items-center gap-2 text-sm font-semibold text-slate-200">
              <FileCode className="h-4 w-4 text-purple-400" /> Input Workspace
            </div>
            
            {/* Toggle tabs */}
            <div className="flex gap-1.5 bg-slate-950 p-1 rounded-lg border border-white/5">
              <button
                type="button"
                onClick={() => setActiveWorkspaceTab('editor')}
                className={`px-3 py-1 rounded-md text-xs font-semibold transition ${
                  activeWorkspaceTab === 'editor' ? 'bg-primary text-white shadow' : 'text-slate-400 hover:text-slate-200'
                }`}
              >
                📝 Code Editor
              </button>
              <button
                type="button"
                onClick={() => setActiveWorkspaceTab('diff')}
                className={`px-3 py-1 rounded-md text-xs font-semibold transition ${
                  activeWorkspaceTab === 'diff' ? 'bg-primary text-white shadow' : 'text-slate-400 hover:text-slate-200'
                }`}
              >
                🔍 Visual Diff
              </button>
            </div>
          </div>

          {/* Form & Textarea Container */}
          <form onSubmit={handleSubmit} className="flex-1 flex flex-col gap-4 min-h-0">
            <div className="flex-1 min-h-0 relative rounded-lg border border-white/5 bg-slate-950/70 overflow-hidden flex">
              
              {activeWorkspaceTab === 'editor' ? (
                <>
                  {/* Synchronized Line Numbers */}
                  <div 
                    ref={lineNumbersRef}
                    className="w-10 bg-slate-950 text-slate-600 font-mono text-xs select-none text-right pr-2 py-3 border-r border-white/5 overflow-y-hidden leading-normal flex flex-col"
                  >
                    {lineNumbers.map((num) => (
                      <span key={num} className="block py-0.5">{num}</span>
                    ))}
                  </div>

                  {/* Code input text area */}
                  <textarea
                    ref={textareaRef}
                    className="flex-1 bg-transparent py-3 px-4 text-xs font-mono text-slate-100 focus:outline-none resize-none leading-normal overflow-y-auto custom-scroller"
                    placeholder={`// Paste Python, JavaScript, Java, or C++ code here...\n// Or paste a unified diff (git diff output)\n\nThe review engine auto-detects the format.`}
                    value={diffInput}
                    onChange={(e) => setDiffInput(e.target.value)}
                    onScroll={handleEditorScroll}
                    disabled={isAnalyzing}
                  />
                </>
              ) : (
                <div className="flex-1 min-h-0">
                  {renderedVisualDiff ? (
                    renderedVisualDiff
                  ) : (
                    <div className="flex flex-col items-center justify-center text-slate-500 h-full text-xs gap-2">
                      <Eye className="h-6 w-6 opacity-30" />
                      <span>Paste a git diff or code to render visual changes.</span>
                    </div>
                  )}
                </div>
              )}

              {/* Float helper action bar */}
              <div className="absolute right-4 bottom-4 flex items-center gap-2">
                <button
                  type="button"
                  onClick={handlePasteExample}
                  className="bg-purple-950/60 text-purple-400 border border-purple-500/20 px-2.5 py-1 rounded text-[10px] font-semibold hover:bg-purple-900/60 transition"
                  disabled={isAnalyzing}
                >
                  💡 Load Example
                </button>
                <button
                  type="button"
                  onClick={handleClearWorkspace}
                  className="bg-slate-900/60 text-slate-400 border border-white/5 px-2.5 py-1 rounded text-[10px] font-semibold hover:bg-slate-800 transition"
                  disabled={isAnalyzing}
                >
                  <Trash2 className="h-3 w-3" /> Clear
                </button>
              </div>
            </div>

            {/* Custom Git Diff Meta Fields */}
            {detectedMode === 'diff' && (
              <div className="grid grid-cols-2 gap-4 animate-in fade-in slide-in-from-top-2 duration-300">
                <div className="space-y-1">
                  <label className="text-[10px] uppercase font-bold tracking-wider text-slate-400">Base Commit SHA (Optional)</label>
                  <input
                    type="text"
                    placeholder="e.g. 5d8a9b2"
                    className="w-full bg-slate-950 border border-white/5 rounded px-3 py-2 text-xs font-mono text-slate-100 focus:outline-none focus:ring-1 focus:ring-purple-500"
                    value={baseSha}
                    onChange={(e) => setBaseSha(e.target.value)}
                    disabled={isAnalyzing}
                  />
                </div>
                <div className="space-y-1">
                  <label className="text-[10px] uppercase font-bold tracking-wider text-slate-400">Head Commit SHA (Optional)</label>
                  <input
                    type="text"
                    placeholder="e.g. a1b2c3d"
                    className="w-full bg-slate-950 border border-white/5 rounded px-3 py-2 text-xs font-mono text-slate-100 focus:outline-none focus:ring-1 focus:ring-purple-500"
                    value={headSha}
                    onChange={(e) => setHeadSha(e.target.value)}
                    disabled={isAnalyzing}
                  />
                </div>
              </div>
            )}

            {/* Submit Action */}
            <button
              type="submit"
              disabled={isAnalyzing || !diffInput.trim()}
              className="shrink-0 glow-button-primary text-white font-bold h-11 px-4 py-2.5 rounded-lg text-xs flex items-center justify-center gap-2 transition disabled:opacity-50"
            >
              {isAnalyzing ? (
                <div className="h-4 w-4 rounded-full border-2 border-white border-t-transparent animate-spin" />
              ) : (
                <Play className="h-4.5 w-4.5 fill-current text-white" />
              )}
              {isAnalyzing ? 'ORCHESTRATING CALIBRATION PASS...' : 'RUN VERIFICATION ANALYSIS'}
            </button>
          </form>
        </div>

        {/* RIGHT PANEL: Calibrated Results Workspace */}
        <div className="flex flex-col border border-white/5 rounded-xl bg-slate-900/40 p-4 relative min-h-0 glass-panel shadow-2xl">
          <div className="flex items-center justify-between border-b border-white/5 pb-2.5 mb-3 shrink-0">
            <div className="flex items-center gap-2 text-sm font-semibold text-slate-200">
              <Sparkles className="h-4 w-4 text-purple-400" /> Results & Feedback Calibrations
            </div>
            {isAnalyzingDiff && (
              <span className="text-[10px] font-bold text-primary animate-pulse tracking-widest uppercase">
                Worker Polling active: {activeTaskId?.slice(0, 8)}
              </span>
            )}
          </div>

          {!hasResults && !hasFailed && !isAnalyzing ? (
            <div className="flex-1 flex items-center justify-center text-slate-500 text-xs flex-col gap-3">
              <div className="h-12 w-12 rounded-full bg-slate-900/60 border border-white/5 flex items-center justify-center mb-2 shadow-inner">
                <FileCode className="h-6 w-6 opacity-30 text-purple-400" />
              </div>
              <span>Awaiting workspace source code snippet or git diff...</span>
            </div>
          ) : isAnalyzing ? (
            <div className="flex-1 flex flex-col gap-5 pt-4">
              {timeoutReached ? (
                <div className="flex flex-col items-center justify-center gap-3 text-amber-400 bg-amber-950/20 border border-amber-500/20 rounded p-4 text-xs">
                  <AlertCircle className="h-8 w-8 text-amber-500" />
                  <span className="font-semibold text-sm">Calibration sequence timing out.</span>
                  <span>Ensure your IntelliReview celery workers are configured correctly.</span>
                </div>
              ) : fallbackDetected ? (
                <div className="flex flex-col items-center justify-center gap-3 text-orange-400 bg-orange-950/20 border border-orange-500/20 rounded p-4 text-xs">
                  <AlertCircle className="h-8 w-8 text-orange-500" />
                  <span className="font-semibold text-sm">Background Worker in fallback mode.</span>
                  <span>Direct local model compilation running...</span>
                </div>
              ) : (
                <div className="space-y-4">
                  {wsStatus ? (
                    <div className="p-4 bg-slate-950 border border-white/5 rounded-lg space-y-3 animate-pulse-subtle">
                      <div className="flex justify-between items-center text-[10px] font-bold text-purple-400 uppercase tracking-widest">
                        <span>STAGE: {wsStatus.stage}</span>
                        <span>{wsStatus.percentage}%</span>
                      </div>
                      <div className="h-2 w-full bg-slate-900 rounded-full overflow-hidden border border-white/5">
                        <div
                          className="h-full bg-gradient-to-r from-indigo-500 to-purple-500 transition-all duration-500 ease-out"
                          style={{ width: `${wsStatus.percentage}%` }}
                        />
                      </div>
                      <p className="text-[11px] text-slate-400 italic font-mono">{wsStatus.message}</p>
                    </div>
                  ) : (
                    <div className="space-y-3">
                      <div className="h-6 w-3/4 bg-slate-900 rounded animate-pulse"></div>
                      <div className="h-4 w-1/2 bg-slate-900/60 rounded animate-pulse"></div>
                    </div>
                  )}

                  <div className="space-y-3 mt-4">
                    <div className="h-24 w-full bg-slate-900/40 rounded border border-white/5 animate-pulse"></div>
                    <div className="flex gap-2">
                      <div className="h-8 w-24 bg-slate-900/60 rounded animate-pulse"></div>
                      <div className="h-8 w-24 bg-slate-900/60 rounded animate-pulse"></div>
                    </div>
                  </div>
                </div>
              )}
            </div>
          ) : hasFailed ? (
            <div className="flex-1 flex items-center justify-center text-rose-400 flex-col gap-2">
              <AlertCircle className="h-10 w-10 mb-2 opacity-80" />
              <span className="font-semibold text-sm tracking-wide uppercase">Calibration Failed</span>
              <span className="text-xs opacity-80 text-slate-400">{snippetError || 'The Celery review worker encountered a processing exception.'}</span>
            </div>
          ) : hasResults ? (
            <div className="flex-1 flex flex-col gap-4 overflow-hidden">
              
              {/* Verdict Banner */}
              <div className={`border rounded-lg p-3.5 text-xs flex items-start gap-3 shrink-0 relative overflow-hidden ${
                codeFindings.length > 0 
                  ? 'bg-rose-950/20 border-rose-500/20 text-rose-200' 
                  : 'bg-emerald-950/20 border-emerald-500/20 text-emerald-200'
              }`}>
                {/* Visual indicator lines */}
                <div className={`absolute left-0 top-0 bottom-0 w-1 ${
                  codeFindings.length > 0 ? 'bg-rose-500' : 'bg-emerald-500'
                }`} />

                {codeFindings.length > 0 ? (
                  <AlertCircle className="h-5 w-5 shrink-0 mt-0.5 text-rose-400" />
                ) : (
                  <CheckCircle className="h-5 w-5 shrink-0 mt-0.5 text-emerald-400" />
                )}
                <div className="flex-1">
                  <p className="font-bold uppercase tracking-wider text-[11px] mb-0.5">Verification Verdict</p>
                  <p className="opacity-90">{verdict}</p>
                </div>
              </div>

              {/* Metrics SVG Gauges Panel */}
              {snippetMetrics && (
                <div className="grid grid-cols-3 gap-3 shrink-0">
                  
                  {/* Gauge 1: Complexity */}
                  <div className="bg-slate-950/50 border border-white/5 rounded-lg p-3 flex flex-col items-center justify-center text-center">
                    <span className="text-[9px] font-bold text-slate-400 uppercase tracking-widest mb-1.5">Complexity</span>
                    <div className="relative w-14 h-14 flex items-center justify-center">
                      <svg className="w-full h-full transform -rotate-90">
                        <circle cx="28" cy="28" r="22" stroke="rgba(255,255,255,0.03)" strokeWidth="4" fill="transparent" />
                        <circle cx="28" cy="28" r="22" stroke="#6366f1" strokeWidth="4" fill="transparent"
                                strokeDasharray={138} strokeDashoffset={138 - (138 * complexityGaugePercentage) / 100} />
                      </svg>
                      <span className="absolute text-[11px] font-bold font-mono">{snippetMetrics.complexity ?? 'N/A'}</span>
                    </div>
                  </div>

                  {/* Gauge 2: Maintainability */}
                  <div className="bg-slate-950/50 border border-white/5 rounded-lg p-3 flex flex-col items-center justify-center text-center">
                    <span className="text-[9px] font-bold text-slate-400 uppercase tracking-widest mb-1.5">Maintainability</span>
                    <div className="relative w-14 h-14 flex items-center justify-center">
                      <svg className="w-full h-full transform -rotate-90">
                        <circle cx="28" cy="28" r="22" stroke="rgba(255,255,255,0.03)" strokeWidth="4" fill="transparent" />
                        <circle cx="28" cy="28" r="22" stroke="#a855f7" strokeWidth="4" fill="transparent"
                                strokeDasharray={138} strokeDashoffset={138 - (138 * maintainabilityGaugePercentage) / 100} />
                      </svg>
                      <span className="absolute text-[10px] font-bold font-mono">{snippetMetrics.maintainability_index?.toFixed(0) ?? 'N/A'}</span>
                    </div>
                  </div>

                  {/* Gauge 3: Total Scope */}
                  <div className="bg-slate-950/50 border border-white/5 rounded-lg p-3 flex flex-col items-center justify-center text-center">
                    <span className="text-[9px] font-bold text-slate-400 uppercase tracking-widest mb-1.5">Scope Size</span>
                    <div className="relative w-14 h-14 flex items-center justify-center bg-purple-950/20 border border-purple-500/10 rounded-full shadow-inner">
                      <span className="text-[12px] font-bold font-mono text-purple-400">{snippetMetrics.lines_of_code ?? '?'} L</span>
                    </div>
                  </div>
                </div>
              )}

              {/* Scrollable findings list */}
              <div className="flex-1 overflow-y-auto space-y-4 pr-1 custom-scroller">
                
                {/* Executive AI Overview Block */}
                {aiOverviewIssue && (
                  <div className="border border-indigo-500/30 rounded-lg p-4 bg-gradient-to-br from-indigo-950/20 to-purple-950/20 relative overflow-hidden shadow-md">
                    <div className="absolute right-0 top-0 w-24 h-24 bg-primary/10 rounded-full blur-2xl pointer-events-none" />
                    
                    <div className="flex items-center justify-between border-b border-indigo-500/20 pb-2 mb-2">
                      <h4 className="text-xs font-bold uppercase tracking-wider text-indigo-300 flex items-center gap-1.5">
                        <Sparkles className="h-4 w-4 text-purple-400" /> Executive AI Overview
                      </h4>
                      <button
                        type="button"
                        onClick={() => {
                          navigator.clipboard.writeText(aiOverviewIssue.suggestion || '')
                        }}
                        className="text-slate-400 hover:text-white transition flex items-center gap-1 text-[10px] font-semibold bg-white/5 border border-white/5 px-2 py-0.5 rounded"
                      >
                        <Clipboard className="h-3 w-3" /> Copy Summary
                      </button>
                    </div>
                    <p className="text-[11.5px] text-slate-300 leading-relaxed italic whitespace-pre-wrap font-sans">
                      {aiOverviewIssue.suggestion}
                    </p>
                  </div>
                )}

                {/* Empty State */}
                {codeFindings.length === 0 && (
                  <div className="text-slate-400 text-xs text-center py-12 bg-slate-900/20 rounded-lg border border-dashed border-white/5">
                    No technical code findings detected in this scope block. Code meets all system safety gates.
                  </div>
                )}

                {codeFindings.length > 0 && (
                  <div className="space-y-3">
                    
                    {/* ACCORDION 1: Important Findings (Security / Architecture) */}
                    <div className="border border-white/5 rounded-lg overflow-hidden bg-slate-900/10">
                      <button
                        type="button"
                        onClick={() => setOpenAccordions({...openAccordions, important: !openAccordions.important})}
                        className="w-full flex items-center justify-between p-3.5 bg-slate-900/60 border-b border-white/5 transition hover:bg-slate-900"
                      >
                        <div className="flex items-center gap-2">
                          <span className="w-2.5 h-2.5 rounded-full bg-rose-500 animate-pulse" />
                          <span className="text-xs font-bold uppercase tracking-wider text-slate-200">
                            Important Findings ({categorizedFindings.important.length})
                          </span>
                        </div>
                        {openAccordions.important ? <ChevronDown className="h-4 w-4" /> : <ChevronRight className="h-4 w-4" />}
                      </button>

                      {openAccordions.important && (
                        <div className="p-3 space-y-3">
                          {categorizedFindings.important.length === 0 ? (
                            <p className="text-[11px] text-slate-500 italic py-2">No critical security or architecture violations.</p>
                          ) : (
                            categorizedFindings.important.map((issue, index) => (
                              <SuggestionCard
                                key={index}
                                suggestion={issue}
                                taskId={activeTaskId ?? undefined}
                                codeSnippet={diffInput}
                                onApplyFix={(code) => setDiffInput(code)}
                              />
                            ))
                          )}
                        </div>
                      )}
                    </div>

                    {/* ACCORDION 2: Nits (Style / Quality) */}
                    <div className="border border-white/5 rounded-lg overflow-hidden bg-slate-900/10">
                      <button
                        type="button"
                        onClick={() => setOpenAccordions({...openAccordions, nits: !openAccordions.nits})}
                        className="w-full flex items-center justify-between p-3.5 bg-slate-900/60 border-b border-white/5 transition hover:bg-slate-900"
                      >
                        <div className="flex items-center gap-2">
                          <span className="w-2.5 h-2.5 rounded-full bg-amber-500" />
                          <span className="text-xs font-bold uppercase tracking-wider text-slate-200">
                            Nits & Code Quality ({totalNits})
                          </span>
                        </div>
                        {openAccordions.nits ? <ChevronDown className="h-4 w-4" /> : <ChevronRight className="h-4 w-4" />}
                      </button>

                      {openAccordions.nits && (
                        <div className="p-3 space-y-3">
                          {totalNits === 0 ? (
                            <p className="text-[11px] text-slate-500 italic py-2">No minor code quality nits detected.</p>
                          ) : totalNits > 5 ? (
                            /* Collapse to Nit Drawer if exceeding 5 */
                            <div className="bg-slate-950/40 border border-white/5 rounded-lg p-4 text-center space-y-3">
                              <p className="text-xs text-slate-300">
                                {totalNits} code style nits detected. Collapsed to minimize fatigue.
                              </p>
                              <button
                                type="button"
                                onClick={() => setShowNitDrawer(true)}
                                className="bg-amber-500/10 hover:bg-amber-500/20 text-amber-400 border border-amber-500/30 px-3 py-1.5 rounded text-xs font-semibold transition"
                              >
                                View Style Nit Drawer Table
                              </button>
                            </div>
                          ) : (
                            categorizedFindings.nit.map((issue, index) => (
                              <SuggestionCard
                                key={index}
                                suggestion={issue}
                                taskId={activeTaskId ?? undefined}
                                codeSnippet={diffInput}
                                onApplyFix={(code) => setDiffInput(code)}
                              />
                            ))
                          )}
                        </div>
                      )}
                    </div>

                    {/* ACCORDION 3: Pre-existing Issues */}
                    <div className="border border-white/5 rounded-lg overflow-hidden bg-slate-900/10">
                      <button
                        type="button"
                        onClick={() => setOpenAccordions({...openAccordions, preexisting: !openAccordions.preexisting})}
                        className="w-full flex items-center justify-between p-3.5 bg-slate-900/60 border-b border-white/5 transition hover:bg-slate-900"
                      >
                        <div className="flex items-center gap-2">
                          <span className="w-2.5 h-2.5 rounded-full bg-purple-500" />
                          <span className="text-xs font-bold uppercase tracking-wider text-slate-200">
                            Pre-existing Legacy Debt ({categorizedFindings.preexisting.length})
                          </span>
                        </div>
                        {openAccordions.preexisting ? <ChevronDown className="h-4 w-4" /> : <ChevronRight className="h-4 w-4" />}
                      </button>

                      {openAccordions.preexisting && (
                        <div className="p-3 space-y-3">
                          {categorizedFindings.preexisting.length === 0 ? (
                            <p className="text-[11px] text-slate-500 italic py-2">No pre-existing legacy issues mapped.</p>
                          ) : (
                            categorizedFindings.preexisting.map((issue, index) => (
                              <SuggestionCard
                                key={index}
                                suggestion={issue}
                                taskId={activeTaskId ?? undefined}
                                codeSnippet={diffInput}
                                onApplyFix={(code) => setDiffInput(code)}
                              />
                            ))
                          )}
                        </div>
                      )}
                    </div>

                  </div>
                )}

              </div>
            </div>
          ) : null}
        </div>

      </div>

      {/* Nit drawer overlay modal */}
      {showNitDrawer && (
        <div className="fixed inset-0 z-50 bg-black/80 backdrop-blur-md flex items-center justify-center p-4">
          <div className="bg-slate-900 border border-white/10 rounded-xl max-w-4xl w-full max-h-[85vh] overflow-hidden flex flex-col shadow-2xl glass-panel animate-in zoom-in-95 duration-200">
            
            {/* Drawer Header */}
            <div className="flex justify-between items-center p-4 border-b border-white/5">
              <h3 className="text-sm font-bold text-slate-200 uppercase tracking-widest flex items-center gap-2">
                <AlertTriangle className="h-4 w-4 text-amber-400" /> System Style Nits Table (Total: {totalNits})
              </h3>
              <button
                type="button"
                onClick={() => setShowNitDrawer(false)}
                className="text-slate-400 hover:text-white p-1 rounded hover:bg-white/5 transition"
              >
                <X className="h-5 w-5" />
              </button>
            </div>

            {/* Drawer Table Content */}
            <div className="flex-1 overflow-auto p-4 custom-scroller">
              <table className="w-full border-collapse text-xs text-left">
                <thead>
                  <tr className="border-b border-white/5 text-[10px] font-bold uppercase tracking-wider text-slate-400">
                    <th className="py-2.5 pr-4">Line</th>
                    <th className="py-2.5 pr-4">Rule Category</th>
                    <th className="py-2.5 pr-4">Message Details</th>
                    <th className="py-2.5 text-right">Actions</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-white/5">
                  {categorizedFindings.nit.map((nit, index) => (
                    <tr key={index} className="hover:bg-white/2 transition">
                      <td className="py-3 font-mono font-bold pr-4 text-slate-400">{nit.line || 'File'}</td>
                      <td className="py-3 pr-4 font-semibold text-amber-400 uppercase tracking-wide text-[10px]">
                        {nit.type || 'Style'}
                      </td>
                      <td className="py-3 pr-4 text-slate-300 max-w-md truncate">{nit.message}</td>
                      <td className="py-3 text-right">
                        <div className="flex gap-1.5 justify-end">
                          <button
                            type="button"
                            onClick={() => {
                              // Auto apply helper for drawer
                              if (nit.quick_fix) {
                                setDiffInput(nit.quick_fix)
                              } else if (nit.suggestion) {
                                setDiffInput(nit.suggestion)
                              }
                            }}
                            className="bg-amber-500/10 hover:bg-amber-500/20 text-amber-400 border border-amber-500/20 px-2 py-1 rounded text-[10px] font-semibold transition"
                          >
                            Autofix
                          </button>
                        </div>
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>

            {/* Drawer Footer */}
            <div className="p-4 border-t border-white/5 bg-slate-950/40 flex justify-end">
              <button
                type="button"
                onClick={() => setShowNitDrawer(false)}
                className="bg-slate-800 hover:bg-slate-700 text-slate-200 px-4 py-2 rounded text-xs font-semibold transition"
              >
                Close Drawer
              </button>
            </div>
            
          </div>
        </div>
      )}

    </div>
  )
}

export default ReviewEngine
