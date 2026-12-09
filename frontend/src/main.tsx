import React, { useState } from 'react';
import ReactDOM from 'react-dom/client';
import { BrowserRouter as Router, Routes, Route, Navigate, Link, useLocation, useNavigate } from 'react-router-dom';
import { AuthProvider, useAuth } from './contexts/AuthContext';
import { ThemeProvider, useTheme } from './contexts/ThemeContext';
import './index.css';

// Import Pages (to be implemented next)
import Dashboard from './pages/Dashboard';
import Projects from './pages/Projects';
import Upload from './pages/Upload';
import ReviewEngine from './pages/ReviewEngine';
import RulesStudio from './pages/RulesStudio';
import MetricsDashboard from './pages/MetricsDashboard';
import ResearchDashboard from './pages/ResearchDashboard';
import ScanHistory from './pages/ScanHistory';
import Profile from './pages/Profile';
import RepoIntelligence from './pages/RepoIntelligence';
import Login from './pages/Login';
import GitHubCallback from './pages/GitHubCallback';
import Register from './pages/Register';

import { 
  LayoutDashboard, 
  FolderGit2, 
  UploadCloud, 
  Terminal, 
  SlidersHorizontal, 
  BarChart3, 
  Search, 
  History, 
  User, 
  LogOut, 
  Sun, 
  Moon,
  ShieldCheck,
  Layers,
  Menu,
  X
} from 'lucide-react';

const ProtectedRoute: React.FC<{ children: React.ReactNode }> = ({ children }) => {
  const { isAuthenticated, isLoading } = useAuth();
  const location = useLocation();

  if (isLoading) {
    return (
      <div className="flex h-screen w-screen items-center justify-center bg-slate-50 dark:bg-slate-950">
        <div className="flex flex-col items-center gap-3">
          <div className="h-10 w-10 animate-spin rounded-full border-4 border-primary border-t-transparent"></div>
          <p className="text-sm font-medium text-slate-500 dark:text-slate-400">Loading your workspace...</p>
        </div>
      </div>
    );
  }

  if (!isAuthenticated) {
    return <Navigate to="/login" state={{ from: location }} replace />;
  }

  return <>{children}</>;
};

const NavigationSidebar: React.FC<{ isOpen: boolean; onClose: () => void }> = ({ isOpen, onClose }) => {
  const { theme, toggleTheme } = useTheme();
  const { logout, user } = useAuth();
  const location = useLocation();
  const navigate = useNavigate();

  const links = [
    { path: '/dashboard', label: 'Dashboard', icon: LayoutDashboard },
    { path: '/projects', label: 'My Projects', icon: FolderGit2 },
    { path: '/upload', label: 'Upload & Ingest', icon: UploadCloud },
    { path: '/review', label: 'Review Workspace', icon: ShieldCheck },
    { path: '/repo-intel', label: 'Repo Intelligence', icon: Layers },
    { path: '/rules-studio', label: 'Rules Studio', icon: Terminal },
    { path: '/metrics-dashboard', label: 'Metrics', icon: BarChart3 },
    { path: '/research', label: 'Research', icon: SlidersHorizontal },
    { path: '/history', label: 'Scan History', icon: History },
    { path: '/profile', label: 'Account & CLI', icon: User },
  ];

  return (
    <aside className={`w-64 shrink-0 border-r border-slate-200/80 dark:border-slate-800/80 bg-white/95 dark:bg-slate-900/95 md:bg-white/70 md:dark:bg-slate-900/70 backdrop-blur-md flex flex-col justify-between h-screen fixed inset-y-0 left-0 z-40 transform transition-transform duration-200 md:sticky md:top-0 md:translate-x-0 ${isOpen ? 'translate-x-0' : '-translate-x-full'}`}>
      <div>
        <div className="h-16 px-6 flex items-center gap-2.5 border-b border-slate-200/80 dark:border-slate-800/80">
          <div className="h-9 w-9 rounded-xl bg-gradient-to-tr from-purple-600 to-indigo-600 flex items-center justify-center shadow-lg shadow-purple-500/30">
            <ShieldCheck className="text-white" size={20} />
          </div>
          <div>
            <h1 className="text-base font-bold bg-gradient-to-r from-slate-900 to-slate-700 dark:from-white dark:to-slate-300 bg-clip-text text-transparent">
              IntelliReview
            </h1>
            <p className="text-[10px] text-slate-400 font-medium">Enterprise Quality Gate</p>
          </div>
        </div>

        <nav className="p-4 space-y-1">
          {links.map((link) => {
            const Icon = link.icon;
            const isActive = location.pathname === link.path || (link.path === '/dashboard' && location.pathname === '/');
            return (
              <Link
                key={link.path}
                to={link.path}
                onClick={onClose}
                className={`flex items-center gap-3 px-3.5 py-2.5 rounded-xl text-sm font-medium transition-all duration-200 group ${
                  isActive
                    ? 'bg-primary text-white shadow-md shadow-primary/20 scale-[1.02]'
                    : 'text-slate-600 dark:text-slate-400 hover:bg-slate-100/85 dark:hover:bg-slate-800/60 hover:text-slate-900 dark:hover:text-white'
                }`}
              >
                <Icon size={18} className={`transition-transform duration-200 ${isActive ? 'scale-110' : 'group-hover:scale-110'}`} />
                <span>{link.label}</span>
              </Link>
            );
          })}
        </nav>
      </div>

      <div className="p-4 border-t border-slate-200/80 dark:border-slate-800/80 space-y-3">
        <div className="flex items-center gap-3 px-2 py-1">
          <div className="h-9 w-9 rounded-full bg-gradient-to-tr from-indigo-500 to-purple-500 flex items-center justify-center font-bold text-white text-sm shadow">
            {user?.email?.[0].toUpperCase() || 'U'}
          </div>
          <div className="overflow-hidden">
            <p className="text-xs font-semibold text-slate-800 dark:text-slate-200 truncate">{user?.email}</p>
            <p className="text-[10px] text-slate-400">Developer</p>
          </div>
        </div>

        <div className="flex gap-2">
          <button
            onClick={toggleTheme}
            className="flex-1 flex items-center justify-center p-2 rounded-xl border border-slate-200/80 dark:border-slate-800/80 hover:bg-slate-100 dark:hover:bg-slate-800 text-slate-600 dark:text-slate-400 transition-colors"
            aria-label={theme === 'dark' ? 'Switch to Light Mode' : 'Switch to Dark Mode'}
            title={theme === 'dark' ? 'Switch to Light Mode' : 'Switch to Dark Mode'}
          >
            {theme === 'dark' ? <Sun size={16} /> : <Moon size={16} />}
          </button>
          <button
            onClick={() => {
              logout();
              navigate('/login');
            }}
            className="flex-1 flex items-center justify-center p-2 rounded-xl border border-rose-200/80 dark:border-rose-950/80 hover:bg-rose-50 dark:hover:bg-rose-950/20 text-rose-600 dark:text-rose-400 transition-colors"
            aria-label="Log Out"
            title="Log Out"
          >
            <LogOut size={16} />
          </button>
        </div>
      </div>
    </aside>
  );
};

const DashboardLayout: React.FC<{ children: React.ReactNode }> = ({ children }) => {
  const [sidebarOpen, setSidebarOpen] = useState(false);
  return (
    <div className="flex min-h-screen bg-slate-50 dark:bg-slate-950 text-slate-900 dark:text-slate-100 transition-colors duration-300">
      {sidebarOpen && (
        <div className="fixed inset-0 bg-black/40 z-30 md:hidden" onClick={() => setSidebarOpen(false)} aria-hidden="true" />
      )}
      <NavigationSidebar isOpen={sidebarOpen} onClose={() => setSidebarOpen(false)} />
      <main className="flex-1 min-w-0 p-4 md:p-8 overflow-y-auto max-h-screen">
        <div className="md:hidden flex items-center gap-3 pb-4">
          <button
            onClick={() => setSidebarOpen(!sidebarOpen)}
            aria-label={sidebarOpen ? 'Close navigation menu' : 'Open navigation menu'}
            aria-expanded={sidebarOpen}
            className="p-2 rounded-lg border border-slate-200 dark:border-slate-800 bg-white dark:bg-slate-900"
          >
            {sidebarOpen ? <X size={18} /> : <Menu size={18} />}
          </button>
          <span className="font-bold">IntelliReview</span>
        </div>
        <div className="max-w-6xl mx-auto space-y-8">
          {children}
        </div>
      </main>
    </div>
  );
};

const App: React.FC = () => {
  return (
    <ThemeProvider>
      <AuthProvider>
        <Router>
          <Routes>
            <Route path="/login" element={<Login />} />
            <Route path="/auth/github/callback" element={<GitHubCallback />} />
            <Route path="/register" element={<Register />} />
            
            <Route
              path="/*"
              element={
                <ProtectedRoute>
                  <DashboardLayout>
                    <Routes>
                      <Route path="/" element={<Navigate to="/dashboard" replace />} />
                      <Route path="/dashboard" element={<Dashboard />} />
                      <Route path="/projects" element={<Projects />} />
                      <Route path="/upload" element={<Upload />} />
                      <Route path="/review" element={<ReviewEngine />} />
                      <Route path="/repo-intel" element={<RepoIntelligence />} />
                      <Route path="/rules-studio" element={<RulesStudio />} />
                      <Route path="/metrics-dashboard" element={<MetricsDashboard />} />
                      <Route path="/metrics" element={<Navigate to="/metrics-dashboard" replace />} />
                      <Route path="/research" element={<ResearchDashboard />} />
                      <Route path="/history" element={<ScanHistory />} />
                      <Route path="/profile" element={<Profile />} />
                    </Routes>
                  </DashboardLayout>
                </ProtectedRoute>
              }
            />
          </Routes>
        </Router>
      </AuthProvider>
    </ThemeProvider>
  );
};

ReactDOM.createRoot(document.getElementById('root')!).render(
  <React.StrictMode>
    <App />
  </React.StrictMode>
);
