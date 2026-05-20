import React, { useState } from 'react';
// @ts-ignore
import { Folder, Calendar, FileText, Trash2, UploadCloud, Clock, RefreshCw, AlertCircle, ChevronRight, FolderOpen, Search, X, Edit3, Plus, Link as LinkIcon, Settings } from 'lucide-react';
// @ts-ignore
import { useQuery, useMutation, useQueryClient } from '@tanstack/react-query';
import { useNavigate } from 'react-router-dom';
import { api } from '@/lib/api';
import { useToast } from '@/contexts/ToastContext';
import ReactMarkdown from 'react-markdown';
import remarkGfm from 'remark-gfm';

interface Project {
  id: number;
  name: string;
  description?: string;
  repository_url?: string;
  plan_md?: string;
  created_at: string;
}

interface ProjectCreate {
  name: string;
  description?: string;
  repository_url?: string;
  plan_md?: string;
}

interface ProjectUpdate {
  name?: string;
  description?: string;
  repository_url?: string;
  plan_md?: string;
}

function formatDate(iso: string) {
  const d = new Date(iso);
  return d.toLocaleDateString(undefined, { month: 'short', day: 'numeric', year: 'numeric' });
}

function timeAgo(iso: string) {
  const diff = Date.now() - new Date(iso).getTime();
  const mins = Math.floor(diff / 60000);
  if (mins < 60) return `${mins}m ago`;
  const hrs = Math.floor(mins / 60);
  if (hrs < 24) return `${hrs}h ago`;
  const days = Math.floor(hrs / 24);
  return `${days}d ago`;
}

export function ProjectList() {
  const navigate = useNavigate();
  const queryClient = useQueryClient();
  const { toast } = useToast();
  const [search, setSearch] = useState('');
  const [deleteConfirmId, setDeleteConfirmId] = useState<number | null>(null);
  const [editingProject, setEditingProject] = useState<Project | null>(null);
  const [isCreateModalOpen, setIsCreateModalOpen] = useState(false);
  const [newProject, setNewProject] = useState<ProjectCreate>({ name: '', description: '', repository_url: '', plan_md: '' });

  const { data, isLoading, isError, refetch, isFetching } = useQuery({
    queryKey: ['projects'],
    queryFn: async () => {
      const res = await api.get('/analysis/projects?limit=50');
      return res.data as Project[];
    },
  });

  const deleteMutation = useMutation({
    mutationFn: async (projectId: number) => {
      await api.delete(`/analysis/projects/${projectId}`);
    },
    onSuccess: () => {
      setDeleteConfirmId(null);
      queryClient.invalidateQueries({ queryKey: ['projects'] });
      toast({ type: 'success', title: 'Project Deleted', message: 'Project was successfully archived.' });
    },
    onError: () => {
      setDeleteConfirmId(null);
    },
  });

  const updateMutation = useMutation({
    mutationFn: async ({ id, data }: { id: number; data: ProjectUpdate }) => {
      await api.patch(`/analysis/projects/${id}`, data);
    },
    onSuccess: () => {
      setEditingProject(null);
      queryClient.invalidateQueries({ queryKey: ['projects'] });
      toast({ type: 'success', title: 'Project Updated', message: 'The project details have been saved successfully.' });
    },
    onError: (error: any) => {
      toast({ type: 'error', title: 'Update Failed', message: error?.response?.data?.detail || 'An error occurred while saving the project.' });
    },
  });

  const createMutation = useMutation({
    mutationFn: async (data: ProjectCreate) => {
      await api.post(`/analysis/projects`, data);
    },
    onSuccess: () => {
      setIsCreateModalOpen(false);
      setNewProject({ name: '', description: '', repository_url: '', plan_md: '' });
      queryClient.invalidateQueries({ queryKey: ['projects'] });
      toast({ type: 'success', title: 'Project Created', message: 'The project has been created successfully.' });
    },
    onError: (error: any) => {
      toast({ type: 'error', title: 'Creation Failed', message: error?.response?.data?.detail || 'An error occurred while creating the project.' });
    },
  });

  const projects = (data || []).filter((p: Project) =>
    search.trim() === '' ? true : p.name.toLowerCase().includes(search.toLowerCase()) || (p.description && p.description.toLowerCase().includes(search.toLowerCase()))
  );

  if (isLoading) {
    return (
      <div className="space-y-6 animate-in fade-in duration-500">
        <div>
          <div className="h-9 w-48 bg-muted rounded-lg animate-pulse mb-2" />
          <div className="h-5 w-72 bg-muted/60 rounded animate-pulse" />
        </div>
        <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-4">
          {Array.from({ length: 6 }).map((_, i) => (
            <div key={i} className="bg-card border border-border rounded-xl p-5 animate-pulse space-y-3">
              <div className="flex items-center justify-between">
                <div className="h-10 w-10 bg-muted rounded-lg" />
                <div className="h-4 w-16 bg-muted rounded" />
              </div>
              <div className="h-5 w-3/4 bg-muted rounded" />
              <div className="h-4 w-full bg-muted/60 rounded" />
              <div className="h-8 w-full bg-muted rounded-md mt-4" />
            </div>
          ))}
        </div>
      </div>
    );
  }

  if (isError) {
    return (
      <div className="flex flex-col items-center justify-center py-24 gap-4">
        <div className="h-16 w-16 rounded-full bg-destructive/10 flex items-center justify-center">
          <AlertCircle className="h-8 w-8 text-destructive" />
        </div>
        <div className="text-center">
          <p className="text-lg font-semibold text-foreground">Failed to load projects</p>
          <p className="text-sm text-muted-foreground mt-1">There was a problem reaching the server.</p>
        </div>
        <button
          onClick={() => refetch()}
          className="flex items-center gap-2 bg-primary text-primary-foreground h-10 px-5 rounded-md text-sm font-medium hover:bg-primary/90 transition-colors shadow-sm"
        >
          <RefreshCw className="h-4 w-4" /> Retry
        </button>
      </div>
    );
  }

  return (
    <>
      <div className="space-y-6 animate-in fade-in duration-500">
      <div className="flex flex-col sm:flex-row sm:items-end justify-between gap-4">
        <div>
          <h1 className="text-3xl font-bold tracking-tight text-foreground flex items-center gap-2">
            <FolderOpen className="h-8 w-8 text-primary" />
            My Projects
          </h1>
          <p className="text-muted-foreground text-base mt-1">
            Manage your analysis projects, repository links, and custom rules.
          </p>
        </div>

        <div className="flex items-center gap-3">
          <button
            onClick={() => refetch()}
            disabled={isFetching}
            title="Refresh"
            className="p-2 rounded-md border border-border hover:bg-muted transition-colors disabled:opacity-50"
          >
            <RefreshCw className={`h-4 w-4 text-muted-foreground ${isFetching ? 'animate-spin' : ''}`} />
          </button>
          <button
            onClick={() => navigate('/upload')}
            className="flex items-center gap-2 bg-secondary text-secondary-foreground hover:bg-secondary/90 h-10 px-5 rounded-md text-sm font-medium transition-all shadow-sm"
          >
            <UploadCloud className="h-4 w-4" />
            Upload
          </button>
          <button
            onClick={() => setIsCreateModalOpen(true)}
            className="flex items-center gap-2 bg-primary text-primary-foreground hover:bg-primary/90 h-10 px-5 rounded-md text-sm font-medium transition-all shadow-sm"
          >
            <Plus className="h-4 w-4" />
            New Project
          </button>
        </div>
      </div>

      {(data || []).length > 0 && (
        <div className="relative">
          <Search className="absolute left-3 top-1/2 -translate-y-1/2 h-4 w-4 text-muted-foreground pointer-events-none" />
          <input
            type="text"
            placeholder="Search projects by name or description..."
            value={search}
            onChange={(e) => setSearch(e.target.value)}
            className="w-full pl-9 pr-4 h-10 bg-muted/30 border border-border rounded-lg text-sm text-foreground placeholder:text-muted-foreground focus:outline-none focus:ring-2 focus:ring-primary/50 transition-all"
          />
        </div>
      )}

      {projects.length > 0 ? (
        <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-4">
          {projects.map((project: Project) => (
            <div
              key={project.id}
              className="group bg-card border border-border rounded-xl p-5 shadow-sm hover:shadow-md hover:border-primary/40 transition-all duration-200 flex flex-col"
            >
              <div className="flex items-start justify-between mb-3">
                <div className="p-2.5 bg-primary/10 rounded-lg group-hover:bg-primary/20 transition-colors">
                  <Folder className="h-5 w-5 text-primary" />
                </div>
                <span className="text-[11px] text-muted-foreground font-mono flex items-center gap-1 mt-0.5">
                  <Clock className="h-3 w-3" />
                  {timeAgo(project.created_at)}
                </span>
              </div>

              <h3 className="font-bold text-foreground group-hover:text-primary transition-colors truncate text-base mb-1">
                {project.name}
              </h3>
              
              <p className="text-xs text-muted-foreground line-clamp-2 mb-2">
                {project.description || 'No description provided.'}
              </p>
              
              {project.repository_url && (
                <a href={project.repository_url} target="_blank" rel="noreferrer" className="flex items-center gap-1.5 text-xs text-blue-500 hover:underline mb-3 truncate">
                  <LinkIcon className="h-3 w-3" />
                  {project.repository_url.replace(/^https?:\/\//, '')}
                </a>
              )}

              <div className="flex-1"></div>

              <div className="flex items-center gap-1 text-[11px] text-muted-foreground mb-4">
                <Calendar className="h-3 w-3" />
                <span>Created {formatDate(project.created_at)}</span>
              </div>

              <div className="flex items-center gap-2 pt-3 border-t border-border/50">
                <button
                  onClick={() => navigate(`/history?project_id=${project.id}`)}
                  className="flex-1 flex items-center justify-center gap-1.5 bg-secondary text-secondary-foreground hover:bg-secondary/80 h-8 px-3 rounded-md text-xs font-medium transition-colors"
                >
                  <FileText className="h-3 w-3" />
                  History
                </button>
                
                <button
                  onClick={() => setEditingProject(project)}
                  title="Settings"
                  className="p-2 rounded-md border border-border hover:bg-muted transition-colors group/edit"
                >
                  <Settings className="h-3.5 w-3.5 text-muted-foreground group-hover/edit:text-foreground transition-colors" />
                </button>

                {deleteConfirmId === project.id ? (
                  <div className="flex gap-1">
                    <button
                      onClick={() => deleteMutation.mutate(project.id)}
                      disabled={deleteMutation.isPending}
                      className="h-8 px-2.5 rounded-md text-xs font-medium bg-destructive text-destructive-foreground hover:bg-destructive/90 transition-colors disabled:opacity-50"
                    >
                      {deleteMutation.isPending ? <RefreshCw className="h-3 w-3 animate-spin" /> : 'Yes'}
                    </button>
                    <button
                      onClick={() => setDeleteConfirmId(null)}
                      className="h-8 px-2.5 rounded-md text-xs font-medium border border-border hover:bg-muted transition-colors"
                    >
                      No
                    </button>
                  </div>
                ) : (
                  <button
                    onClick={() => setDeleteConfirmId(project.id)}
                    title="Delete project"
                    className="p-2 rounded-md border border-border hover:bg-destructive/10 hover:border-destructive/40 hover:text-destructive transition-colors group/del"
                  >
                    <Trash2 className="h-3.5 w-3.5 text-muted-foreground group-hover/del:text-destructive transition-colors" />
                  </button>
                )}
              </div>
            </div>
          ))}
        </div>
      ) : (data || []).length > 0 && search ? (
        <div className="text-center py-16 bg-muted/20 rounded-2xl border border-dashed border-border">
          <Search className="h-10 w-10 text-muted-foreground/40 mx-auto mb-3" />
          <p className="text-foreground font-medium">No projects match &ldquo;{search}&rdquo;</p>
          <p className="text-sm text-muted-foreground mt-1">Try a different search term.</p>
        </div>
      ) : (
        <div className="text-center py-24 bg-muted/10 rounded-2xl border-2 border-dashed border-border">
          <div className="flex justify-center mb-5">
            <div className="h-20 w-20 rounded-full bg-primary/10 flex items-center justify-center">
              <Folder className="h-10 w-10 text-primary/60" />
            </div>
          </div>
          <h3 className="text-xl font-semibold text-foreground">No projects yet</h3>
          <p className="text-sm text-muted-foreground mt-2 mb-7 max-w-sm mx-auto">
            Create a project container to store your analysis history, custom rules, and settings.
          </p>
          <button
            onClick={() => setIsCreateModalOpen(true)}
            className="inline-flex items-center gap-2 bg-primary text-primary-foreground hover:bg-primary/90 h-10 px-7 rounded-md font-medium text-sm transition-all shadow-md"
          >
            <Plus className="h-4 w-4" />
            Create Your First Project
          </button>
        </div>
      )}
    </div>

    {/* CREATE PROJECT MODAL */}
    {isCreateModalOpen && (
      <div className="fixed inset-0 z-50 flex items-center justify-center p-4 bg-background/80 backdrop-blur-sm animate-in fade-in duration-200">
        <div className="bg-card border border-border w-full max-w-md rounded-xl shadow-2xl flex flex-col animate-in zoom-in-95 duration-200">
          <div className="flex items-center justify-between p-4 border-b border-border">
            <h2 className="font-bold text-foreground flex items-center gap-2">
              <Plus className="h-4 w-4 text-primary" /> Create Project
            </h2>
            <button onClick={() => setIsCreateModalOpen(false)} className="p-1.5 rounded-md hover:bg-muted">
              <X className="h-4 w-4 text-muted-foreground" />
            </button>
          </div>
          <form 
            onSubmit={(e) => {
              e.preventDefault();
              if (newProject.name) createMutation.mutate(newProject);
            }}
            className="p-5 space-y-4"
          >
            <div className="space-y-1.5">
              <label className="text-sm font-medium">Project Name *</label>
              <input
                required
                className="w-full px-3 py-2 border border-input rounded-md bg-background text-sm focus:outline-none focus:ring-2 focus:ring-primary/50"
                placeholder="e.g. Frontend Dashboard"
                value={newProject.name}
                onChange={(e) => setNewProject({ ...newProject, name: e.target.value })}
              />
            </div>
            <div className="space-y-1.5">
              <label className="text-sm font-medium">Description</label>
              <textarea
                className="w-full px-3 py-2 border border-input rounded-md bg-background text-sm focus:outline-none focus:ring-2 focus:ring-primary/50 resize-none h-20"
                placeholder="Brief description of the project..."
                value={newProject.description || ''}
                onChange={(e) => setNewProject({ ...newProject, description: e.target.value })}
              />
            </div>
            <div className="space-y-1.5">
              <label className="text-sm font-medium">Repository URL</label>
              <input
                type="url"
                className="w-full px-3 py-2 border border-input rounded-md bg-background text-sm focus:outline-none focus:ring-2 focus:ring-primary/50"
                placeholder="https://github.com/org/repo"
                value={newProject.repository_url || ''}
                onChange={(e) => setNewProject({ ...newProject, repository_url: e.target.value })}
              />
            </div>
            
            <div className="flex justify-end gap-3 pt-4 border-t border-border mt-6">
              <button
                type="button"
                onClick={() => setIsCreateModalOpen(false)}
                className="px-4 py-2 rounded-md text-sm font-medium border border-border hover:bg-muted transition-colors"
              >
                Cancel
              </button>
              <button
                type="submit"
                disabled={!newProject.name || createMutation.isPending}
                className="px-4 py-2 rounded-md text-sm font-medium bg-primary text-primary-foreground hover:bg-primary/90 transition-colors disabled:opacity-50 flex items-center gap-2"
              >
                {createMutation.isPending && <RefreshCw className="h-3 w-3 animate-spin" />}
                Create
              </button>
            </div>
          </form>
        </div>
      </div>
    )}

    {/* EDIT PROJECT MODAL */}
    {editingProject && (
      <div className="fixed inset-0 z-50 flex items-center justify-center p-4 bg-background/80 backdrop-blur-sm animate-in fade-in duration-200">
        <div className="bg-card border border-border w-full max-w-2xl rounded-xl shadow-2xl flex flex-col max-h-[90vh] animate-in zoom-in-95 duration-200">
          <div className="flex items-center justify-between p-4 border-b border-border">
            <h2 className="font-bold text-foreground flex items-center gap-2">
              <Settings className="h-4 w-4 text-primary" /> Edit Project
            </h2>
            <button onClick={() => setEditingProject(null)} className="p-1.5 rounded-md hover:bg-muted">
              <X className="h-4 w-4 text-muted-foreground" />
            </button>
          </div>
          
          <div className="flex-1 overflow-y-auto p-5 space-y-5 custom-scrollbar">
            <div className="grid grid-cols-2 gap-4">
              <div className="space-y-1.5 col-span-2 sm:col-span-1">
                <label className="text-sm font-medium">Project Name</label>
                <input
                  required
                  className="w-full px-3 py-2 border border-input rounded-md bg-background text-sm focus:outline-none focus:ring-2 focus:ring-primary/50"
                  value={editingProject.name}
                  onChange={(e) => setEditingProject({ ...editingProject, name: e.target.value })}
                />
              </div>
              <div className="space-y-1.5 col-span-2 sm:col-span-1">
                <label className="text-sm font-medium">Repository URL</label>
                <input
                  type="url"
                  className="w-full px-3 py-2 border border-input rounded-md bg-background text-sm focus:outline-none focus:ring-2 focus:ring-primary/50"
                  value={editingProject.repository_url || ''}
                  onChange={(e) => setEditingProject({ ...editingProject, repository_url: e.target.value })}
                />
              </div>
              <div className="space-y-1.5 col-span-2">
                <label className="text-sm font-medium">Description</label>
                <textarea
                  className="w-full px-3 py-2 border border-input rounded-md bg-background text-sm focus:outline-none focus:ring-2 focus:ring-primary/50 resize-none h-16"
                  value={editingProject.description || ''}
                  onChange={(e) => setEditingProject({ ...editingProject, description: e.target.value })}
                />
              </div>
            </div>
            
            <div className="space-y-1.5">
              <label className="text-sm font-medium flex justify-between items-end">
                <span>Analysis Plan (Markdown)</span>
                <span className="text-[10px] text-muted-foreground font-normal bg-muted px-2 py-0.5 rounded">Provides context for AI agents</span>
              </label>
              <textarea
                className="w-full px-3 py-3 border border-input rounded-md bg-muted/30 text-sm font-mono focus:outline-none focus:ring-2 focus:ring-primary/50 resize-none h-48 custom-scrollbar"
                value={editingProject.plan_md || ''}
                placeholder="e.g. Always check for proper error handling. Enforce strict type checking."
                onChange={(e) => setEditingProject({ ...editingProject, plan_md: e.target.value })}
              />
            </div>
          </div>
          
          <div className="flex justify-between items-center p-4 border-t border-border bg-muted/10 rounded-b-xl">
            <button
              onClick={() => alert('API Key generation is mock functionality.')}
              className="px-3 py-1.5 rounded-md text-xs font-medium border border-border bg-background hover:bg-muted transition-colors flex items-center gap-1.5"
            >
              Generate API Key
            </button>
            <div className="flex gap-3">
              <button
                onClick={() => setEditingProject(null)}
                className="px-4 py-2 rounded-md text-sm font-medium border border-border bg-background hover:bg-muted transition-colors"
              >
                Cancel
              </button>
              <button
                onClick={() => {
                  updateMutation.mutate({
                    id: editingProject.id,
                    data: {
                      name: editingProject.name,
                      description: editingProject.description,
                      repository_url: editingProject.repository_url,
                      plan_md: editingProject.plan_md
                    }
                  });
                }}
                disabled={!editingProject.name || updateMutation.isPending}
                className="px-4 py-2 rounded-md text-sm font-medium bg-primary text-primary-foreground hover:bg-primary/90 transition-colors disabled:opacity-50 flex items-center gap-2"
              >
                {updateMutation.isPending && <RefreshCw className="h-3 w-3 animate-spin" />}
                Save Changes
              </button>
            </div>
          </div>
        </div>
      </div>
    )}
    </>
  );
}
