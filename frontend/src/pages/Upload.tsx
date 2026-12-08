import React, { useState, useEffect, useRef } from 'react';
import { useNavigate } from 'react-router-dom';
import api from '../lib/api';
import { 
  UploadCloud, 
  FileCode2, 
  CheckCircle2, 
  AlertCircle, 
  Trash2, 
  Play, 
  Loader2, 
  AlertTriangle,
  FolderGit2
} from 'lucide-react';

interface Project {
  id: number;
  name: string;
}

interface QueuedFile {
  id: string;
  name: string;
  code: string;
  size: number;
  language: string;
  status: 'pending' | 'analyzing' | 'success' | 'failed';
  error?: string;
  issuesCount?: number;
  analysisId?: number;
}

const Upload: React.FC = () => {
  const navigate = useNavigate();
  const fileInputRef = useRef<HTMLInputElement>(null);

  const [projects, setProjects] = useState<Project[]>([]);
  const [selectedProjectId, setSelectedProjectId] = useState<number | ''>('');
  const [queue, setQueue] = useState<QueuedFile[]>([]);
  const [isScanning, setIsScanning] = useState(false);
  const [currentProgress, setCurrentProgress] = useState(0);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    const fetchProjects = async () => {
      try {
        const response = await api.get('/projects');
        setProjects(response.data);
        if (response.data.length > 0) {
          setSelectedProjectId(response.data[0].id);
        }
      } catch (err) {
        console.error('Failed to load projects', err);
      }
    };
    fetchProjects();
  }, []);

  const detectLanguage = (fileName: string): string => {
    const ext = fileName.split('.').pop()?.toLowerCase();
    switch (ext) {
      case 'py': return 'python';
      case 'js':
      case 'jsx': return 'javascript';
      case 'ts':
      case 'tsx': return 'typescript';
      case 'java': return 'java';
      case 'cpp':
      case 'cc':
      case 'c':
      case 'h': return 'cpp';
      default: return 'plaintext';
    }
  };

  const handleFileChange = (e: React.ChangeEvent<HTMLInputElement>) => {
    if (!e.target.files) return;
    addFilesToQueue(e.target.files);
  };

  const addFilesToQueue = (fileList: FileList) => {
    const newFiles: QueuedFile[] = [];
    
    for (let i = 0; i < fileList.length; i++) {
      const file = fileList[i];
      const reader = new FileReader();

      reader.onload = (event) => {
        const content = event.target?.result as string;
        
        // Prevent duplicates in queue
        setQueue(prev => {
          if (prev.some(f => f.name === file.name)) return prev;
          
          return [...prev, {
            id: Math.random().toString(36).substring(7),
            name: file.name,
            code: content,
            size: file.size,
            language: detectLanguage(file.name),
            status: 'pending'
          }];
        });
      };

      reader.readAsText(file);
    }
  };

  const handleDragOver = (e: React.DragEvent) => {
    e.preventDefault();
  };

  const handleDrop = (e: React.DragEvent) => {
    e.preventDefault();
    if (e.dataTransfer.files) {
      addFilesToQueue(e.dataTransfer.files);
    }
  };

  const removeFromQueue = (id: string) => {
    if (isScanning) return;
    setQueue(prev => prev.filter(f => f.id !== id));
  };

  const clearQueue = () => {
    if (isScanning) return;
    setQueue([]);
    setCurrentProgress(0);
    setError(null);
  };

  const startAnalysis = async () => {
    if (queue.length === 0) return;
    setIsScanning(true);
    setError(null);
    setCurrentProgress(0);

    let completed = 0;
    const updatedQueue = [...queue];

    for (let i = 0; i < updatedQueue.length; i++) {
      const queuedFile = updatedQueue[i];
      
      // Update status to analyzing
      setQueue(prev => prev.map(f => f.id === queuedFile.id ? { ...f, status: 'analyzing' } : f));

      try {
        const payload = {
          code: queuedFile.code,
          language: queuedFile.language,
          file_path: queuedFile.name,
          project_id: selectedProjectId ? Number(selectedProjectId) : null
        };

        const response = await api.post('/review/analyze', payload);
        
        // Update to success
        setQueue(prev => prev.map(f => f.id === queuedFile.id ? { 
          ...f, 
          status: 'success',
          issuesCount: response.data.suggestions_count - 1, // Exclude overview
          analysisId: response.data.analysis_id
        } : f));
      } catch (err: any) {
        // Update to failed
        const errMsg = err.response?.data?.detail || 'Analysis engine failed.';
        setQueue(prev => prev.map(f => f.id === queuedFile.id ? { 
          ...f, 
          status: 'failed',
          error: errMsg
        } : f));
      }

      completed += 1;
      setCurrentProgress(Math.round((completed / updatedQueue.length) * 100));
    }

    setIsScanning(false);
  };

  const getStatusBadge = (status: QueuedFile['status']) => {
    switch (status) {
      case 'analyzing':
        return (
          <span className="flex items-center gap-1 text-xs text-primary font-bold animate-pulse">
            <Loader2 size={12} className="animate-spin" />
            Analyzing...
          </span>
        );
      case 'success':
        return (
          <span className="flex items-center gap-1 text-xs text-emerald-500 font-bold">
            <CheckCircle2 size={12} />
            Success
          </span>
        );
      case 'failed':
        return (
          <span className="flex items-center gap-1 text-xs text-rose-500 font-bold">
            <AlertCircle size={12} />
            Failed
          </span>
        );
      default:
        return (
          <span className="text-xs text-slate-400 font-semibold">
            Queued
          </span>
        );
    }
  };

  return (
    <div className="space-y-6">
      {/* Header */}
      <div>
        <h2 className="text-3xl font-extrabold tracking-tight bg-gradient-to-r from-slate-900 via-slate-800 to-slate-700 dark:from-white dark:via-slate-200 dark:to-slate-400 bg-clip-text text-transparent">
          Code Ingestion Workspace
        </h2>
        <p className="text-sm text-slate-500 dark:text-slate-400">
          Select or drag multiple files to run our hybrid deterministic & parallel LLM quality analysis pipeline.
        </p>
      </div>

      {error && (
        <div className="p-3.5 rounded-xl border border-rose-200/50 dark:border-rose-900/50 bg-rose-500/10 dark:bg-rose-950/20 text-rose-600 dark:text-rose-450 text-xs font-semibold">
          {error}
        </div>
      )}

      <div className="grid grid-cols-1 lg:grid-cols-3 gap-6">
        {/* Left Control Panel */}
        <div className="lg:col-span-1 space-y-5">
          <div className="glass p-5 rounded-2xl border border-slate-200/50 dark:border-slate-800/40 space-y-4">
            <h3 className="text-base font-bold">Analysis Profile</h3>
            
            <div className="space-y-1.5">
              <label className="text-xs font-semibold text-slate-500 dark:text-slate-400 flex items-center gap-1">
                <FolderGit2 size={13} />
                Project Association
              </label>
              <select
                disabled={isScanning}
                value={selectedProjectId}
                onChange={(e) => setSelectedProjectId(e.target.value ? Number(e.target.value) : '')}
                className="w-full px-3 py-2.5 rounded-xl border border-slate-200 dark:border-slate-800 bg-white/50 dark:bg-slate-900/50 text-sm outline-none focus:border-primary disabled:opacity-50"
              >
                <option value="">-- No Project (Global Rules Only) --</option>
                {projects.map((p) => (
                  <option key={p.id} value={p.id}>{p.name}</option>
                ))}
              </select>
            </div>

            <div className="pt-2 border-t border-slate-100 dark:border-slate-800/50 space-y-3">
              <div className="flex justify-between items-center text-xs font-semibold">
                <span className="text-slate-400 dark:text-slate-400">Queue Count</span>
                <span className="text-slate-800 dark:text-white">{queue.length} Files</span>
              </div>
              <div className="flex justify-between items-center text-xs font-semibold">
                <span className="text-slate-400 dark:text-slate-400">Scanning State</span>
                <span className={`capitalize ${isScanning ? 'text-primary font-bold animate-pulse' : 'text-slate-600 dark:text-slate-300'}`}>
                  {isScanning ? 'Running...' : 'Idle'}
                </span>
              </div>
            </div>

            <div className="flex gap-2 pt-2">
              <button
                disabled={queue.length === 0 || isScanning}
                onClick={clearQueue}
                className="flex-1 flex items-center justify-center gap-1.5 px-3 py-2.5 rounded-xl border border-slate-200 dark:border-slate-800 hover:bg-slate-50 dark:hover:bg-slate-900 text-xs font-bold transition-all disabled:opacity-40"
              >
                <Trash2 size={14} />
                Clear
              </button>
              
              <button
                disabled={queue.length === 0 || isScanning}
                onClick={startAnalysis}
                className="flex-1 flex items-center justify-center gap-1.5 px-3 py-2.5 rounded-xl bg-primary hover:bg-primary/95 text-white text-xs font-bold transition-all shadow-lg shadow-primary/25 disabled:opacity-40"
              >
                <Play size={14} />
                Run Scans
              </button>
            </div>
          </div>
        </div>

        {/* Right Dropzone and Queue Workspace */}
        <div className="lg:col-span-2 space-y-5">
          {/* Progress Bar when scanning */}
          {isScanning && (
            <div className="glass p-4 rounded-xl border border-primary/20 bg-primary/5 space-y-2">
              <div className="flex justify-between items-center text-xs font-semibold">
                <span className="text-primary">Compliance Scan Progress</span>
                <span className="text-primary font-bold">{currentProgress}%</span>
              </div>
              <div className="h-2 rounded-full bg-slate-100 dark:bg-slate-800 overflow-hidden">
                <div 
                  className="h-full bg-primary transition-all duration-300"
                  style={{ width: `${currentProgress}%` }}
                />
              </div>
            </div>
          )}

          {/* Drag & Drop Box */}
          <div
            onDragOver={handleDragOver}
            onDrop={handleDrop}
            onClick={() => fileInputRef.current?.click()}
            className="border-2 border-dashed border-slate-200 dark:border-slate-800/80 hover:border-primary/60 dark:hover:border-primary/60 rounded-2xl p-10 flex flex-col items-center justify-center gap-3 cursor-pointer bg-white/30 dark:bg-slate-900/10 hover:bg-slate-50/50 dark:hover:bg-slate-900/20 transition-all group"
          >
            <input
              type="file"
              multiple
              ref={fileInputRef}
              onChange={handleFileChange}
              className="hidden"
              accept=".py,.js,.jsx,.ts,.tsx,.java,.cpp,.cc,.c,.h"
            />
            
            <div className="p-4 rounded-full bg-slate-100 dark:bg-slate-800/60 text-slate-500 dark:text-slate-400 group-hover:scale-110 transition-transform">
              <UploadCloud size={32} className="group-hover:text-primary transition-colors" />
            </div>
            
            <div className="text-center">
              <p className="text-sm font-bold text-slate-800 dark:text-slate-200">
                Drag and drop your source code files here
              </p>
              <p className="text-xs text-slate-400 mt-1 font-semibold">
                or <span className="text-primary hover:underline">browse files</span> from your computer
              </p>
            </div>
            <p className="text-[10px] text-slate-500 font-semibold mt-1">
              Supports Python (.py), Javascript/Typescript (.js, .jsx, .ts, .tsx), Java (.java), and C++ (.cpp, .c, .h) up to 2,000 lines.
            </p>
          </div>

          {/* Queued Files Panel */}
          {queue.length > 0 && (
            <div className="glass rounded-2xl border border-slate-200/50 dark:border-slate-800/40 p-5 space-y-4">
              <h3 className="text-base font-bold">Ingest Queue</h3>
              
              <div className="space-y-2.5 max-h-96 overflow-y-auto pr-1">
                {queue.map((file) => (
                  <div 
                    key={file.id} 
                    className="flex items-center justify-between p-3.5 rounded-xl border border-slate-200/60 dark:border-slate-800 bg-white dark:bg-slate-900/60 group hover:border-slate-300 dark:hover:border-slate-800 transition-all"
                  >
                    <div className="flex items-center gap-3 overflow-hidden">
                      <div className="p-2 rounded-lg bg-slate-100 dark:bg-slate-800 text-slate-500">
                        <FileCode2 size={16} />
                      </div>
                      <div className="overflow-hidden">
                        <h4 className="text-sm font-bold text-slate-800 dark:text-slate-200 truncate">{file.name}</h4>
                        <p className="text-[10px] text-slate-400 font-semibold mt-0.5">
                          {(file.size / 1024).toFixed(1)} KB • <span className="capitalize">{file.language}</span>
                        </p>
                      </div>
                    </div>

                    <div className="flex items-center gap-4">
                      {getStatusBadge(file.status)}
                      
                      {file.status === 'success' && file.issuesCount !== undefined && (
                        <button
                          onClick={() => navigate('/review', { state: { initialAnalysisId: file.analysisId } })}
                          className="px-2.5 py-1 rounded-lg bg-slate-100 hover:bg-slate-200 dark:bg-slate-800 dark:hover:bg-slate-700 text-[10px] font-bold text-slate-600 dark:text-slate-200 transition-colors"
                        >
                          {file.issuesCount} Issues
                        </button>
                      )}

                      {file.status === 'failed' && file.error && (
                        <div className="text-[10px] text-rose-500 font-semibold max-w-[150px] truncate" title={file.error}>
                          {file.error}
                        </div>
                      )}

                      {!isScanning && (
                        <button
                          onClick={() => removeFromQueue(file.id)}
                          className="p-1.5 rounded-lg hover:bg-rose-500/10 text-slate-400 hover:text-rose-500 transition-colors"
                          title="Remove from Queue"
                        >
                          <Trash2 size={14} />
                        </button>
                      )}
                    </div>
                  </div>
                ))}
              </div>
            </div>
          )}
        </div>
      </div>
    </div>
  );
};

export default Upload;
