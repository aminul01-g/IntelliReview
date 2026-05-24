import React, { useEffect, useState } from 'react';
import { useNavigate } from 'react-router-dom';
import api from '../lib/api';
import { 
  History, 
  Search, 
  Trash2, 
  DownloadCloud, 
  ExternalLink,
  ChevronDown,
  ChevronUp,
  FileCode2,
  AlertTriangle
} from 'lucide-react';

interface ScanHistoryItem {
  analysis_id: number;
  project_id: number | null;
  date: string;
  file_path: string;
  language: string;
  status: string;
  lines: number;
  issues_count: number;
  issues: any[];
  processing_time: number;
}

const ScanHistory: React.FC = () => {
  const navigate = useNavigate();
  const [history, setHistory] = useState<ScanHistoryItem[]>([]);
  const [searchTerm, setSearchTerm] = useState('');
  const [selectedLanguage, setSelectedLanguage] = useState('');
  const [isLoading, setIsLoading] = useState(true);

  // Accordion state to show issue listings per run item
  const [expandedAnalysisId, setExpandedAnalysisId] = useState<number | null>(null);

  const fetchHistory = async () => {
    try {
      setIsLoading(true);
      const response = await api.get('/history');
      setHistory(response.data);
    } catch (err) {
      console.error(err);
    } finally {
      setIsLoading(false);
    }
  };

  useEffect(() => {
    fetchHistory();
  }, []);

  const handleDelete = async (id: number, e: React.MouseEvent) => {
    e.stopPropagation();
    if (!window.confirm('Delete this historical scan record? This cannot be undone.')) {
      return;
    }
    try {
      await api.delete(`/history/${id}`);
      setHistory(prev => prev.filter(h => h.analysis_id !== id));
      if (expandedAnalysisId === id) setExpandedAnalysisId(null);
    } catch (err) {
      alert('Failed to delete history record.');
    }
  };

  const handleExportJSON = (item: ScanHistoryItem, e: React.MouseEvent) => {
    e.stopPropagation();
    const dataStr = "data:text/json;charset=utf-8," + encodeURIComponent(JSON.stringify(item, null, 2));
    const downloadAnchor = document.createElement('a');
    downloadAnchor.setAttribute("href", dataStr);
    downloadAnchor.setAttribute("download", `intellireview_scan_${item.analysis_id}.json`);
    document.body.appendChild(downloadAnchor);
    downloadAnchor.click();
    downloadAnchor.remove();
  };

  const handleExportMarkdown = (item: ScanHistoryItem, e: React.MouseEvent) => {
    e.stopPropagation();
    let md = `# IntelliReview Quality Gate Report\n\n`;
    md += `- **File Path:** ${item.file_path}\n`;
    md += `- **Date:** ${new Date(item.date).toLocaleString()}\n`;
    md += `- **Language:** ${item.language}\n`;
    md += `- **Total Lines:** ${item.lines}\n`;
    md += `- **Issues Count:** ${item.issues_count}\n`;
    md += `- **Runtime Duration:** ${item.processing_time}s\n\n`;
    md += `## Quality Gate Violations list\n\n`;

    if (item.issues && item.issues.length > 0) {
      item.issues.forEach((issue, idx) => {
        md += `### ${idx + 1}. [${issue.severity.toUpperCase()}] ${issue.message}\n`;
        if (issue.line > 0) md += `- **Line:** ${issue.line}\n`;
        if (issue.suggestion) md += `- **Suggestion:** ${issue.suggestion}\n`;
        md += `\n---\n\n`;
      });
    } else {
      md += `*Excellent! No style, security, or quality compliance failures found in this file scan.*`;
    }

    const dataStr = "data:text/markdown;charset=utf-8," + encodeURIComponent(md);
    const downloadAnchor = document.createElement('a');
    downloadAnchor.setAttribute("href", dataStr);
    downloadAnchor.setAttribute("download", `intellireview_scan_${item.analysis_id}.md`);
    document.body.appendChild(downloadAnchor);
    downloadAnchor.click();
    downloadAnchor.remove();
  };

  // Filter conditions
  const filteredHistory = history.filter(item => {
    const matchesSearch = item.file_path.toLowerCase().includes(searchTerm.toLowerCase());
    const matchesLang = selectedLanguage === '' || item.language.toLowerCase() === selectedLanguage.toLowerCase();
    return matchesSearch && matchesLang;
  });

  if (isLoading) {
    return (
      <div className="flex h-96 items-center justify-center">
        <div className="flex flex-col items-center gap-2">
          <div className="h-8 w-8 animate-spin rounded-full border-4 border-primary border-t-transparent"></div>
          <p className="text-sm text-slate-500 dark:text-slate-400">Loading audit history list...</p>
        </div>
      </div>
    );
  }

  return (
    <div className="space-y-6">
      {/* Title Header */}
      <div>
        <h2 className="text-3xl font-extrabold tracking-tight bg-gradient-to-r from-slate-900 via-slate-800 to-slate-700 dark:from-white dark:via-slate-200 dark:to-slate-400 bg-clip-text text-transparent">
          Run History
        </h2>
        <p className="text-sm text-slate-500 dark:text-slate-400">
          Review, export, and search through all historical compliance scans run on this quality gate.
        </p>
      </div>

      {/* Filters Area */}
      <div className="glass p-4 rounded-2xl border border-slate-200/50 dark:border-slate-800/40 flex flex-col md:flex-row gap-4 justify-between items-center">
        <div className="relative w-full md:max-w-md">
          <Search className="absolute left-3 top-1/2 -translate-y-1/2 text-slate-400" size={16} />
          <input
            type="text"
            value={searchTerm}
            onChange={(e) => setSearchTerm(e.target.value)}
            placeholder="Search by file path..."
            className="w-full pl-10 pr-4 py-2 rounded-xl border border-slate-200 dark:border-slate-800 bg-white/50 dark:bg-slate-900/50 text-xs outline-none focus:border-primary font-semibold"
          />
        </div>

        <div className="flex items-center gap-2 w-full md:w-auto">
          <span className="text-xs font-semibold text-slate-450 dark:text-slate-400">Language:</span>
          <select
            value={selectedLanguage}
            onChange={(e) => setSelectedLanguage(e.target.value)}
            className="px-3 py-2 rounded-xl border border-slate-250 dark:border-slate-800 bg-white/50 dark:bg-slate-900/50 text-xs font-bold outline-none focus:border-primary capitalize w-full md:w-40"
          >
            <option value="">All Languages</option>
            <option value="python">Python</option>
            <option value="javascript">Javascript</option>
            <option value="typescript">Typescript</option>
            <option value="java">Java</option>
            <option value="cpp">C++</option>
          </select>
        </div>
      </div>

      {/* Results History List */}
      {filteredHistory.length === 0 ? (
        <div className="flex flex-col items-center justify-center p-12 border border-dashed border-slate-200 dark:border-slate-800 rounded-2xl bg-white/40 dark:bg-slate-900/10">
          <History className="text-slate-300 dark:text-slate-600 mb-3" size={44} />
          <h3 className="text-base font-bold text-slate-750 dark:text-slate-300">No matching scans found</h3>
          <p className="text-xs text-slate-400 mt-1 max-w-sm text-center font-medium">
            Try adjusting your language filters or search queries to find older runs.
          </p>
        </div>
      ) : (
        <div className="space-y-4">
          {filteredHistory.map((item) => {
            const isExpanded = expandedAnalysisId === item.analysis_id;
            const itemDate = new Date(item.date).toLocaleString();

            return (
              <div 
                key={item.analysis_id}
                className="glass rounded-2xl border border-slate-200/50 dark:border-slate-800/40 overflow-hidden transition-all duration-200"
              >
                {/* Main Card Header */}
                <div 
                  onClick={() => setExpandedAnalysisId(isExpanded ? null : item.analysis_id)}
                  className="p-5 flex flex-col md:flex-row md:items-center justify-between gap-4 cursor-pointer hover:bg-slate-50/40 dark:hover:bg-slate-900/10 transition-all"
                >
                  <div className="flex items-center gap-4">
                    <div className="p-2.5 rounded-xl bg-slate-100 dark:bg-slate-800 text-slate-650 dark:text-slate-400 border border-slate-200/20">
                      <FileCode2 size={20} />
                    </div>
                    
                    <div className="space-y-1">
                      <h3 className="text-sm font-extrabold text-slate-850 dark:text-slate-200 group-hover:text-primary">
                        {item.file_path}
                      </h3>
                      
                      <div className="flex flex-wrap items-center gap-2 text-xs text-slate-400 font-semibold">
                        <span className="capitalize">{item.language}</span>
                        <span>•</span>
                        <span>{item.lines} lines</span>
                        <span>•</span>
                        <span>{itemDate}</span>
                      </div>
                    </div>
                  </div>

                  <div className="flex items-center gap-4 self-end md:self-center">
                    <div className="text-right">
                      <span className="text-xs font-bold text-slate-800 dark:text-slate-350">{item.issues_count} issues found</span>
                      <p className="text-[9px] text-slate-400 font-semibold">{item.processing_time}s runtime</p>
                    </div>

                    <span className={`px-2 py-0.5 rounded text-[10px] font-extrabold border ${
                      item.status === 'SUCCESS'
                        ? 'bg-emerald-500/10 text-emerald-600 dark:text-emerald-400 border-emerald-500/20'
                        : 'bg-rose-500/10 text-rose-600 dark:text-rose-450 border-rose-500/20'
                    }`}>
                      {item.status}
                    </span>

                    {/* Action Panel Buttons */}
                    <div className="flex items-center gap-1">
                      <button
                        onClick={(e) => {
                          e.stopPropagation();
                          navigate('/review', { state: { initialAnalysisId: item.analysis_id } });
                        }}
                        className="p-1.5 rounded-lg hover:bg-slate-100 dark:hover:bg-slate-800 text-slate-400 hover:text-primary transition-all"
                        title="Open in Workspace"
                      >
                        <ExternalLink size={14} />
                      </button>
                      <button
                        onClick={(e) => handleExportJSON(item, e)}
                        className="p-1.5 rounded-lg hover:bg-slate-100 dark:hover:bg-slate-800 text-slate-400 hover:text-slate-650 transition-all"
                        title="Export JSON"
                      >
                        <DownloadCloud size={14} />
                      </button>
                      <button
                        onClick={(e) => handleExportMarkdown(item, e)}
                        className="p-1.5 rounded-lg hover:bg-slate-100 dark:hover:bg-slate-800 text-slate-400 hover:text-slate-650 transition-all"
                        title="Export Markdown Report"
                      >
                        <span className="text-[10px] font-bold">MD</span>
                      </button>
                      <button
                        onClick={(e) => handleDelete(item.analysis_id, e)}
                        className="p-1.5 rounded-lg hover:bg-rose-500/10 text-slate-400 hover:text-rose-500 transition-all"
                        title="Delete Record"
                      >
                        <Trash2 size={14} />
                      </button>
                    </div>

                    <div className="text-slate-400 dark:text-slate-700 ml-1">
                      {isExpanded ? <ChevronUp size={16} /> : <ChevronDown size={16} />}
                    </div>
                  </div>
                </div>

                {/* Expanded Accordion details */}
                {isExpanded && (
                  <div className="px-5 pb-5 pt-3 border-t border-slate-200/50 dark:border-slate-800/40 bg-slate-50/50 dark:bg-slate-950/20 space-y-3">
                    <span className="text-[10px] font-extrabold uppercase text-slate-450 tracking-wider">Scanned Violations Listing</span>
                    
                    {item.issues && item.issues.filter(x => x.type !== 'ai_overview').length > 0 ? (
                      <div className="space-y-2">
                        {item.issues.filter(x => x.type !== 'ai_overview').map((issue, idx) => (
                          <div 
                            key={idx}
                            className="p-3 rounded-lg border border-slate-200 dark:border-slate-850 bg-white/60 dark:bg-slate-900/60 flex items-start gap-3.5"
                          >
                            <div className="p-1.5 rounded bg-amber-500/10 text-amber-600 dark:text-amber-450 mt-0.5">
                              <AlertTriangle size={13} />
                            </div>
                            
                            <div className="space-y-1">
                              <div className="flex items-center gap-2">
                                <span className="text-[10px] font-extrabold capitalize text-slate-500">
                                  {issue.severity || 'medium'}
                                </span>
                                {issue.line > 0 && (
                                  <span className="text-[10px] font-mono text-slate-400">
                                    • Line {issue.line}
                                  </span>
                                )}
                              </div>
                              <p className="text-xs font-semibold text-slate-800 dark:text-slate-200 leading-snug">{issue.message}</p>
                              {issue.suggestion && (
                                <p className="text-[11px] text-slate-500 font-medium">Suggestion: {issue.suggestion}</p>
                              )}
                            </div>
                          </div>
                        ))}
                      </div>
                    ) : (
                      <div className="p-4 border border-dashed border-slate-200 dark:border-slate-800 rounded-lg text-center text-xs text-slate-400 font-semibold bg-white/30 dark:bg-slate-900/5">
                        Clean run! Zero static scan or parallel agent violations triggered for this code file.
                      </div>
                    )}
                  </div>
                )}
              </div>
            );
          })}
        </div>
      )}
    </div>
  );
};

export default ScanHistory;
