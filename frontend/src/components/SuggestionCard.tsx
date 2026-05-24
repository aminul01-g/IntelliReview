import React from 'react';
import { Check, X, RefreshCw, EyeOff, AlertTriangle, ShieldAlert, Sparkles, HelpCircle } from 'lucide-react';

export interface IssueType {
  id: string;
  type: string;
  severity: string;
  line: number;
  message: string;
  suggestion?: string;
  confidence?: number;
  cwe?: string;
  reference_url?: string;
}

interface SuggestionCardProps {
  issue: IssueType;
  onAccept: (issue: IssueType) => void;
  onReject: (issue: IssueType) => void;
  onRequestBetterFix: (issue: IssueType) => void;
  onIgnorePattern: (issue: IssueType) => void;
}

const SuggestionCard: React.FC<SuggestionCardProps> = ({
  issue,
  onAccept,
  onReject,
  onRequestBetterFix,
  onIgnorePattern,
}) => {
  const getSeverityBadgeColor = (sev: string) => {
    switch (sev.toLowerCase()) {
      case 'critical':
        return 'bg-red-500/10 text-red-600 dark:text-red-400 border border-red-500/20';
      case 'high':
        return 'bg-orange-500/10 text-orange-600 dark:text-orange-400 border border-orange-500/20';
      case 'medium':
        return 'bg-amber-500/10 text-amber-600 dark:text-amber-400 border border-amber-500/20';
      case 'low':
        return 'bg-blue-500/10 text-blue-600 dark:text-blue-400 border border-blue-500/20';
      case 'important':
        return 'bg-purple-500/10 text-purple-600 dark:text-purple-400 border border-purple-500/20';
      case 'nit':
        return 'bg-slate-500/10 text-slate-600 dark:text-slate-400 border border-slate-500/20';
      default:
        return 'bg-sky-500/10 text-sky-600 dark:text-sky-400 border border-sky-500/20';
    }
  };

  const isAI = issue.type === 'ai_overview';

  return (
    <div className={`p-5 rounded-xl border bg-white dark:bg-slate-900 shadow-sm transition-all hover:shadow-md ${
      isAI ? 'border-purple-200 dark:border-purple-900 bg-gradient-to-br from-purple-50/50 to-white dark:from-purple-950/20 dark:to-slate-900' : 'border-slate-200 dark:border-slate-800'
    }`}>
      {/* Header */}
      <div className="flex items-start justify-between gap-4 mb-3">
        <div className="flex flex-wrap items-center gap-2">
          {isAI ? (
            <span className="flex items-center gap-1.5 px-2.5 py-0.5 rounded-full text-xs font-semibold bg-purple-600 text-white">
              <Sparkles size={12} />
              AI Overview
            </span>
          ) : (
            <span className={`px-2.5 py-0.5 rounded-full text-xs font-semibold capitalize ${getSeverityBadgeColor(issue.severity)}`}>
              {issue.severity}
            </span>
          )}
          
          {issue.line > 0 && (
            <span className="px-2 py-0.5 rounded bg-slate-100 dark:bg-slate-800 text-slate-600 dark:text-slate-400 text-xs font-mono">
              Line {issue.line}
            </span>
          )}
          
          {issue.cwe && (
            <a 
              href={issue.reference_url || `https://cwe.mitre.org/data/definitions/${issue.cwe.split('-')[1]}.html`}
              target="_blank" 
              rel="noreferrer"
              className="px-2 py-0.5 rounded border border-slate-200 dark:border-slate-800 hover:bg-slate-50 dark:hover:bg-slate-800 text-slate-500 dark:text-slate-400 text-xs font-mono flex items-center gap-1"
            >
              {issue.cwe}
              <HelpCircle size={10} />
            </a>
          )}
        </div>
        
        {issue.confidence && (
          <span className="text-xs text-slate-400 font-medium">
            Confidence: {Math.round(issue.confidence * 100)}%
          </span>
        )}
      </div>

      {/* Message */}
      <h4 className="text-base font-semibold text-slate-800 dark:text-slate-100 mb-2">
        {issue.message}
      </h4>

      {/* Suggestion Text */}
      {issue.suggestion && (
        <div className="p-3.5 rounded-lg bg-slate-50 dark:bg-slate-950/50 border border-slate-100 dark:border-slate-900 mb-4">
          <p className="text-sm font-mono text-slate-700 dark:text-slate-350 leading-relaxed whitespace-pre-wrap">
            {issue.suggestion}
          </p>
        </div>
      )}

      {/* Actions */}
      {!isAI && (
        <div className="flex flex-wrap items-center gap-2 pt-2 border-t border-slate-100 dark:border-slate-800/60">
          <button
            onClick={() => onAccept(issue)}
            className="flex items-center gap-1.5 px-3 py-1.5 rounded-lg bg-emerald-500/10 hover:bg-emerald-500/20 text-emerald-600 dark:text-emerald-400 text-xs font-semibold transition-colors"
          >
            <Check size={14} />
            Accept
          </button>
          
          <button
            onClick={() => onReject(issue)}
            className="flex items-center gap-1.5 px-3 py-1.5 rounded-lg bg-rose-500/10 hover:bg-rose-500/20 text-rose-600 dark:text-rose-400 text-xs font-semibold transition-colors"
          >
            <X size={14} />
            Reject
          </button>
          
          <button
            onClick={() => onRequestBetterFix(issue)}
            className="flex items-center gap-1.5 px-3 py-1.5 rounded-lg bg-primary/10 hover:bg-primary/20 text-primary text-xs font-semibold transition-colors"
          >
            <RefreshCw size={14} />
            Request Better Fix
          </button>
          
          <button
            onClick={() => onIgnorePattern(issue)}
            className="flex items-center gap-1.5 px-3 py-1.5 rounded-lg bg-slate-500/10 hover:bg-slate-500/20 text-slate-600 dark:text-slate-400 text-xs font-semibold transition-colors ml-auto"
          >
            <EyeOff size={14} />
            Ignore Pattern
          </button>
        </div>
      )}
    </div>
  );
};

export default SuggestionCard;
