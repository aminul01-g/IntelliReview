import React, { useEffect, useState } from 'react';
import api from '../lib/api';
import MonacoEditor from '../components/MonacoEditor';
import { 
  FolderGit2, 
  PlusCircle, 
  Trash2, 
  Edit3, 
  Save, 
  X, 
  ExternalLink,
  ChevronDown,
  ChevronUp,
  Sliders
} from 'lucide-react';

interface Project {
  id: number;
  name: string;
  description: string;
  repository_url: string;
  plan_md: string;
  created_at: string;
}

const Projects: React.FC = () => {
  const [projects, setProjects] = useState<Project[]>([]);
  const [isLoading, setIsLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  // Form states
  const [isCreating, setIsCreating] = useState(false);
  const [name, setName] = useState('');
  const [description, setDescription] = useState('');
  const [repoUrl, setRepoUrl] = useState('');
  const [planMd, setPlanMd] = useState('# Analysis Plan\n\n- Override severity levels here.\n- List rules to ignore.\n');

  // Edit states
  const [editingProjectId, setEditingProjectId] = useState<number | null>(null);
  const [editName, setEditName] = useState('');
  const [editDescription, setEditDescription] = useState('');
  const [editRepoUrl, setEditRepoUrl] = useState('');
  const [editPlanMd, setEditPlanMd] = useState('');

  // Expand state to show custom rule plan editor
  const [expandedProjectId, setExpandedProjectId] = useState<number | null>(null);

  const fetchProjects = async () => {
    try {
      setIsLoading(true);
      const response = await api.get('/projects');
      setProjects(response.data);
    } catch (err: any) {
      setError('Failed to fetch projects. Please verify your backend server.');
    } finally {
      setIsLoading(false);
    }
  };

  useEffect(() => {
    fetchProjects();
  }, []);

  const handleCreate = async (e: React.FormEvent) => {
    e.preventDefault();
    setError(null);
    try {
      const response = await api.post('/projects', {
        name,
        description,
        repository_url: repoUrl,
        plan_md: planMd
      });
      setProjects([response.data, ...projects]);
      setIsCreating(false);
      setName('');
      setDescription('');
      setRepoUrl('');
      setPlanMd('# Analysis Plan\n\n- Override severity levels here.\n- List rules to ignore.\n');
    } catch (err: any) {
      setError(err.response?.data?.detail || 'Failed to create project.');
    }
  };

  const handleStartEdit = (project: Project) => {
    setEditingProjectId(project.id);
    setEditName(project.name);
    setEditDescription(project.description);
    setEditRepoUrl(project.repository_url);
    setEditPlanMd(project.plan_md);
  };

  const handleSaveEdit = async (id: number) => {
    setError(null);
    try {
      const response = await api.patch(`/projects/${id}`, {
        name: editName,
        description: editDescription,
        repository_url: editRepoUrl,
        plan_md: editPlanMd
      });
      setProjects(projects.map(p => p.id === id ? response.data : p));
      setEditingProjectId(null);
    } catch (err: any) {
      setError('Failed to update project.');
    }
  };

  const handleDelete = async (id: number) => {
    if (!window.confirm('Are you sure you want to delete this project? This action cannot be undone.')) {
      return;
    }
    setError(null);
    try {
      await api.delete(`/projects/${id}`);
      setProjects(projects.filter(p => p.id !== id));
      if (expandedProjectId === id) setExpandedProjectId(null);
    } catch (err: any) {
      setError('Failed to delete project.');
    }
  };

  if (isLoading) {
    return (
      <div className="flex h-96 items-center justify-center">
        <div className="flex flex-col items-center gap-2">
          <div className="h-8 w-8 animate-spin rounded-full border-4 border-primary border-t-transparent"></div>
          <p className="text-sm text-slate-500 dark:text-slate-400">Loading your project library...</p>
        </div>
      </div>
    );
  }

  return (
    <div className="space-y-6">
      {/* Title Header */}
      <div className="flex justify-between items-center">
        <div>
          <h2 className="text-3xl font-extrabold tracking-tight bg-gradient-to-r from-slate-900 via-slate-800 to-slate-700 dark:from-white dark:via-slate-200 dark:to-slate-400 bg-clip-text text-transparent">
            My Projects
          </h2>
          <p className="text-sm text-slate-500 dark:text-slate-400">
            Configure code quality guidelines, Git repos, and custom rule matrices per project.
          </p>
        </div>
        {!isCreating && (
          <button
            onClick={() => setIsCreating(true)}
            className="flex items-center gap-1.5 px-4 py-2.5 rounded-xl bg-primary hover:bg-primary/95 text-white text-sm font-semibold transition-all shadow-lg shadow-primary/25"
          >
            <PlusCircle size={16} />
            Create Project
          </button>
        )}
      </div>

      {error && (
        <div className="p-3.5 rounded-xl border border-rose-200/50 dark:border-rose-900/50 bg-rose-500/10 dark:bg-rose-950/20 text-rose-600 dark:text-rose-400 text-xs font-semibold">
          {error}
        </div>
      )}

      {/* Creation Modal / Inline Panel */}
      {isCreating && (
        <div className="glass p-6 rounded-2xl border border-slate-200/60 dark:border-slate-800/60 space-y-4">
          <div className="flex justify-between items-center">
            <h3 className="text-lg font-bold">New Project Setup</h3>
            <button
              onClick={() => setIsCreating(false)}
              className="p-1 rounded-lg hover:bg-slate-100 dark:hover:bg-slate-800 text-slate-400 hover:text-slate-600"
            >
              <X size={18} />
            </button>
          </div>

          <form onSubmit={handleCreate} className="space-y-4">
            <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
              <div className="space-y-1">
                <label className="text-xs font-semibold text-slate-500">Project Name</label>
                <input
                  type="text"
                  required
                  value={name}
                  onChange={(e) => setName(e.target.value)}
                  placeholder="e.g. IntelliReview API"
                  className="w-full px-3 py-2 rounded-xl border border-slate-200 dark:border-slate-800 bg-white/50 dark:bg-slate-900/50 outline-none focus:border-primary text-sm"
                />
              </div>
              <div className="space-y-1">
                <label className="text-xs font-semibold text-slate-500">Git Repository URL</label>
                <input
                  type="url"
                  value={repoUrl}
                  onChange={(e) => setRepoUrl(e.target.value)}
                  placeholder="https://github.com/username/repo"
                  className="w-full px-3 py-2 rounded-xl border border-slate-200 dark:border-slate-800 bg-white/50 dark:bg-slate-900/50 outline-none focus:border-primary text-sm"
                />
              </div>
            </div>

            <div className="space-y-1">
              <label className="text-xs font-semibold text-slate-500">Short Description</label>
              <textarea
                value={description}
                onChange={(e) => setDescription(e.target.value)}
                placeholder="Describe project responsibilities or quality constraints..."
                className="w-full px-3 py-2 rounded-xl border border-slate-200 dark:border-slate-800 bg-white/50 dark:bg-slate-900/50 outline-none focus:border-primary text-sm h-20 resize-none"
              />
            </div>

            <div className="space-y-1.5">
              <label className="text-xs font-semibold text-slate-500">Custom Analysis Plan (Markdown)</label>
              <div className="h-48 rounded-xl overflow-hidden border border-slate-200 dark:border-slate-800">
                <MonacoEditor
                  value={planMd}
                  onChange={(val) => setPlanMd(val || '')}
                  language="markdown"
                />
              </div>
            </div>

            <div className="flex justify-end gap-3 pt-2">
              <button
                type="button"
                onClick={() => setIsCreating(false)}
                className="px-4 py-2 rounded-xl border border-slate-200 dark:border-slate-800 hover:bg-slate-50 dark:hover:bg-slate-900 text-sm font-semibold transition-all"
              >
                Cancel
              </button>
              <button
                type="submit"
                className="px-4 py-2 rounded-xl bg-primary hover:bg-primary/95 text-white text-sm font-semibold transition-all shadow-lg shadow-primary/25"
              >
                Create Project
              </button>
            </div>
          </form>
        </div>
      )}

      {/* Projects Grid List */}
      {projects.length === 0 ? (
        <div className="flex flex-col items-center justify-center p-12 border border-dashed border-slate-200 dark:border-slate-800 rounded-2xl bg-white/40 dark:bg-slate-900/20">
          <FolderGit2 className="text-slate-300 dark:text-slate-600 mb-3 animate-pulse" size={44} />
          <h3 className="text-base font-bold text-slate-700 dark:text-slate-300">No projects registered</h3>
          <p className="text-xs text-slate-500 dark:text-slate-400 mt-1 max-w-sm text-center">
            Create your first project to orchestrate repository pipelines, run recursive static analyzes, and define tailored severity levels.
          </p>
        </div>
      ) : (
        <div className="space-y-4">
          {projects.map((project) => {
            const isEditing = editingProjectId === project.id;
            const isExpanded = expandedProjectId === project.id;

            return (
              <div 
                key={project.id} 
                className="glass rounded-2xl border border-slate-200/50 dark:border-slate-800/40 overflow-hidden transition-all duration-300"
              >
                {/* Main Card Header */}
                <div className="p-6 flex flex-col md:flex-row md:items-center justify-between gap-4">
                  <div className="flex items-start gap-4">
                    <div className="p-3 rounded-xl bg-gradient-to-tr from-purple-500/10 to-indigo-500/10 text-primary border border-primary/10">
                      <FolderGit2 size={24} />
                    </div>
                    
                    <div className="space-y-1">
                      {isEditing ? (
                        <div className="flex flex-col md:flex-row gap-2 max-w-xl">
                          <input
                            type="text"
                            value={editName}
                            onChange={(e) => setEditName(e.target.value)}
                            className="px-2.5 py-1 rounded bg-white dark:bg-slate-900 border border-slate-300 dark:border-slate-800 font-bold text-sm outline-none focus:border-primary"
                          />
                          <input
                            type="url"
                            value={editRepoUrl}
                            onChange={(e) => setEditRepoUrl(e.target.value)}
                            placeholder="Git URL"
                            className="px-2.5 py-1 rounded bg-white dark:bg-slate-900 border border-slate-300 dark:border-slate-800 text-xs font-mono outline-none focus:border-primary"
                          />
                        </div>
                      ) : (
                        <div className="flex items-center gap-2.5">
                          <h3 className="text-lg font-bold text-slate-800 dark:text-slate-100">{project.name}</h3>
                          {project.repository_url && (
                            <a 
                              href={project.repository_url} 
                              target="_blank" 
                              rel="noreferrer"
                              className="text-slate-400 hover:text-primary transition-colors"
                            >
                              <ExternalLink size={14} />
                            </a>
                          )}
                        </div>
                      )}
                      
                      {isEditing ? (
                        <textarea
                          value={editDescription}
                          onChange={(e) => setEditDescription(e.target.value)}
                          className="w-full px-2.5 py-1 rounded bg-white dark:bg-slate-900 border border-slate-300 dark:border-slate-800 text-xs outline-none focus:border-primary h-12"
                        />
                      ) : (
                        <p className="text-sm text-slate-500 dark:text-slate-400 max-w-2xl">{project.description || 'No description provided.'}</p>
                      )}

                      <p className="text-[10px] text-slate-400 font-semibold">Registered on {new Date(project.created_at).toLocaleDateString()}</p>
                    </div>
                  </div>

                  {/* Action Controls */}
                  <div className="flex items-center gap-2 self-end md:self-center">
                    {isEditing ? (
                      <>
                        <button
                          onClick={() => handleSaveEdit(project.id)}
                          className="flex items-center gap-1 px-3 py-1.5 rounded-lg bg-emerald-500/10 hover:bg-emerald-500/20 text-emerald-600 dark:text-emerald-400 text-xs font-bold transition-all"
                        >
                          <Save size={14} />
                          Save
                        </button>
                        <button
                          onClick={() => setEditingProjectId(null)}
                          className="flex items-center gap-1 px-3 py-1.5 rounded-lg bg-slate-500/10 hover:bg-slate-500/20 text-slate-600 dark:text-slate-400 text-xs font-bold transition-all"
                        >
                          <X size={14} />
                          Cancel
                        </button>
                      </>
                    ) : (
                      <>
                        <button
                          onClick={() => setExpandedProjectId(isExpanded ? null : project.id)}
                          className="flex items-center gap-1 px-3 py-1.5 rounded-lg border border-slate-200 dark:border-slate-800 hover:bg-slate-50 dark:hover:bg-slate-900 text-xs font-bold transition-all text-slate-600 dark:text-slate-400"
                        >
                          <Sliders size={14} />
                          Rule Plan
                          {isExpanded ? <ChevronUp size={12} /> : <ChevronDown size={12} />}
                        </button>
                        <button
                          onClick={() => handleStartEdit(project)}
                          className="p-2 rounded-lg hover:bg-slate-100 dark:hover:bg-slate-800 text-slate-400 hover:text-slate-600 transition-all"
                          title="Edit Project"
                        >
                          <Edit3 size={15} />
                        </button>
                        <button
                          onClick={() => handleDelete(project.id)}
                          className="p-2 rounded-lg hover:bg-rose-500/10 text-rose-500 transition-all"
                          title="Delete Project"
                        >
                          <Trash2 size={15} />
                        </button>
                      </>
                    )}
                  </div>
                </div>

                {/* Expanded Rule Plan Section */}
                {isExpanded && (
                  <div className="px-6 pb-6 pt-4 border-t border-slate-200/50 dark:border-slate-800/40 bg-slate-50/50 dark:bg-slate-950/20 space-y-3">
                    <div className="flex justify-between items-center">
                      <span className="text-xs font-bold text-slate-500">Analysis Severity Guidelines & Ignore Plan (Markdown)</span>
                      {!isEditing && (
                        <button
                          onClick={() => {
                            handleStartEdit(project);
                          }}
                          className="text-xs font-semibold text-primary hover:underline"
                        >
                          Modify guidelines
                        </button>
                      )}
                    </div>
                    
                    <div className="h-64 rounded-xl overflow-hidden border border-slate-200 dark:border-slate-800">
                      <MonacoEditor
                        value={isEditing ? editPlanMd : project.plan_md}
                        onChange={(val) => isEditing && setEditPlanMd(val || '')}
                        language="markdown"
                        readOnly={!isEditing}
                      />
                    </div>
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

export default Projects;
