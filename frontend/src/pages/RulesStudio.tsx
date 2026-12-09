import React, { useState, useEffect } from 'react';
import api from '../lib/api';
import MonacoEditor from '../components/MonacoEditor';
import { 
  Terminal, 
  Play, 
  Save, 
  BookOpen, 
  Sparkles, 
  HelpCircle,
  FileCode2,
  FolderGit2
} from 'lucide-react';

interface Project {
  id: number;
  name: string;
}

const DEFAULT_RULE_YAML = `name: no_eval_allowed
severity: critical
pattern: "eval\\\\(.*\\\\)"
message: "Unsafe dynamic evaluation via eval() function call detected."
suggestion: "Refactor code to use safe dictionary lookups or direct expression evaluation instead of eval()."
`;

const DEFAULT_CODE_SNIPPET = `def execute_formula(expression, variables):\n    # Unsafe dynamic statement execution\n    result = eval(expression)\n    \n    # Safe static return\n    return result\n`;

const SAMPLE_RULES = [
  {
    name: 'Disable eval()',
    yaml: `name: no_eval_allowed\nseverity: critical\npattern: "eval\\\\(.*\\\\)"\nmessage: "Unsafe dynamic evaluation via eval() function call detected."\nsuggestion: "Refactor code to use safe dictionary lookups or direct expression evaluation instead of eval()."\n`,
    code: `def execute_formula(expression):\n    return eval(expression)\n`
  },
  {
    name: 'Hardcoded Secrets',
    yaml: `name: hardcoded_token\nseverity: high\npattern: "api_key\\\\s*=\\\\s*['\\"][A-Za-z0-9_\\\\-]{16,}['\\"]"\nmessage: "Hardcoded API secret token identified."\nsuggestion: "Inject passwords and secret credentials dynamically using environment variables or settings context."\n`,
    code: `def connect_service():\n    api_key = "secret_key_mock_token_12345"\n    return api_key\n`
  },
  {
    name: 'TODO Comments',
    yaml: `name: unresolved_todo\nseverity: info\npattern: "#\\\\s*TODO"\nmessage: "Unresolved development task marker."\nsuggestion: "Track pending tasks in project backlog or resolve code implementation directly."\n`,
    code: `def process_records(data):\n    # TODO: Refactor loop iteration for high volume streams\n    for item in data:\n        print(item)\n`
  }
];

const RulesStudio: React.FC = () => {
  const [projects, setProjects] = useState<Project[]>([]);
  const [selectedProjectId, setSelectedProjectId] = useState<number | ''>('');
  
  const [yamlDefinition, setYamlDefinition] = useState(DEFAULT_RULE_YAML);
  const [testCode, setTestCode] = useState(DEFAULT_CODE_SNIPPET);
  const [language, setLanguage] = useState('python');
  
  const [isEvaluating, setIsEvaluating] = useState(false);
  const [evaluationResults, setEvaluationResults] = useState<any[]>([]);
  const [matchedLines, setMatchedLines] = useState<number[]>([]);
  const [message, setMessage] = useState<{ text: string; type: 'success' | 'error' } | null>(null);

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

  const handleLoadSample = (sample: typeof SAMPLE_RULES[0]) => {
    setYamlDefinition(sample.yaml);
    setTestCode(sample.code);
    setMessage(null);
    setEvaluationResults([]);
    setMatchedLines([]);
  };

  const handleEvaluate = async () => {
    setIsEvaluating(true);
    setMessage(null);
    try {
      const response = await api.post('/rules-studio/evaluate', {
        yaml_definition: yamlDefinition,
        code: testCode,
        language
      });
      setEvaluationResults(response.data.findings || []);
      setMatchedLines(response.data.matched_lines || []);
      
      const count = response.data.findings?.length || 0;
      setMessage({
        text: `Evaluation complete! Found ${count} matching violation${count === 1 ? '' : 's'} in test snippet.`,
        type: 'success'
      });
    } catch (err: any) {
      setMessage({
        text: err.response?.data?.detail || 'Compilation failed. Please verify YAML schema formatting.',
        type: 'error'
      });
    } finally {
      setIsEvaluating(false);
    }
  };

  const handleSaveToProject = async () => {
    if (!selectedProjectId) {
      alert('Please select a project association first.');
      return;
    }
    setMessage(null);
    try {
      // Parse name from yaml definition dynamically
      const lines = yamlDefinition.split('\n');
      const nameLine = lines.find(l => l.startsWith('name:'));
      const ruleName = nameLine ? nameLine.split(':')[1].trim() : 'custom_rule';

      await api.post(`/projects/${selectedProjectId}/custom-rules`, {
        name: ruleName,
        definition_yaml: yamlDefinition
      });

      setMessage({
        text: `Rule successfully active! Loaded into project custom guidelines.`,
        type: 'success'
      });
    } catch (err: any) {
      setMessage({
        text: err.response?.data?.detail || 'Failed to save rule. Verify project write permissions.',
        type: 'error'
      });
    }
  };

  return (
    <div className="space-y-6">
      {/* Header */}
      <div className="flex flex-col md:flex-row md:items-center justify-between gap-4">
        <div>
          <h2 className="text-3xl font-extrabold tracking-tight bg-gradient-to-r from-slate-900 via-slate-800 to-slate-700 dark:from-white dark:via-slate-200 dark:to-slate-400 bg-clip-text text-transparent">
            Custom Rules Studio
          </h2>
          <p className="text-sm text-slate-500 dark:text-slate-400">
            Author regex-based custom rules and evaluate matching results in real time.
          </p>
        </div>

        <div className="flex flex-wrap items-center gap-2">
          <button
            disabled={isEvaluating}
            onClick={handleEvaluate}
            className="flex items-center gap-1.5 px-4 py-2.5 rounded-xl bg-primary hover:bg-primary/95 text-white text-sm font-semibold transition-all shadow-lg shadow-primary/25 disabled:opacity-50"
          >
            <Play size={16} />
            Evaluate Rule
          </button>
          
          <button
            onClick={handleSaveToProject}
            disabled={!selectedProjectId}
            className="flex items-center gap-1.5 px-4 py-2.5 rounded-xl border border-slate-200 dark:border-slate-800 hover:bg-slate-50 dark:hover:bg-slate-900 text-sm font-semibold transition-all text-slate-600 dark:text-slate-300 disabled:opacity-40"
          >
            <Save size={16} />
            Activate Rule
          </button>
        </div>
      </div>

      {message && (
        <div className={`p-4 rounded-xl border font-semibold text-xs transition-all ${
          message.type === 'success'
            ? 'border-emerald-200/50 dark:border-emerald-900/50 bg-emerald-500/10 text-emerald-600 dark:text-emerald-400'
            : 'border-rose-200/50 dark:border-rose-900/50 bg-rose-500/10 text-rose-600 dark:text-rose-400'
        }`}>
          {message.text}
        </div>
      )}

      {/* Preset Rule Templates */}
      <div className="glass p-4 rounded-2xl border border-slate-200/50 dark:border-slate-800/40 space-y-3">
        <div className="flex items-center gap-2 text-xs font-bold text-slate-400 dark:text-slate-400">
          <BookOpen size={14} />
          <span>Preset Rule Templates</span>
        </div>
        <div className="flex flex-wrap gap-2.5">
          {SAMPLE_RULES.map((s, idx) => (
            <button
              key={idx}
              onClick={() => handleLoadSample(s)}
              className="px-3.5 py-1.5 rounded-xl border border-slate-200 dark:border-slate-800 hover:bg-slate-100 dark:hover:bg-slate-900 text-xs font-bold transition-all"
            >
              {s.name}
            </button>
          ))}
        </div>
      </div>

      {/* Workspace Split editors */}
      <div className="grid grid-cols-1 lg:grid-cols-2 gap-6 h-[500px]">
        {/* Left Pane: YAML Definition */}
        <div className="flex flex-col space-y-3 h-full">
          <div className="glass p-3.5 rounded-xl border border-slate-200/50 dark:border-slate-800/40 flex items-center justify-between text-xs font-bold">
            <div className="flex items-center gap-1.5">
              <Terminal size={14} className="text-slate-400" />
              <span>Rule Configuration (YAML)</span>
            </div>

            <div className="flex items-center gap-2">
              <FolderGit2 size={13} className="text-slate-400" />
              <select
                value={selectedProjectId}
                onChange={(e) => setSelectedProjectId(e.target.value ? Number(e.target.value) : '')}
                className="bg-transparent outline-none font-bold"
              >
                <option value="">Select Project Association</option>
                {projects.map((p) => (
                  <option key={p.id} value={p.id}>{p.name}</option>
                ))}
              </select>
            </div>
          </div>

          <div className="flex-1 min-h-0">
            <MonacoEditor
              value={yamlDefinition}
              onChange={(val) => setYamlDefinition(val || '')}
              language="yaml"
            />
          </div>
        </div>

        {/* Right Pane: Test Code Suite */}
        <div className="flex flex-col space-y-3 h-full">
          <div className="glass p-3.5 rounded-xl border border-slate-200/50 dark:border-slate-800/40 flex items-center justify-between text-xs font-bold">
            <div className="flex items-center gap-1.5">
              <FileCode2 size={14} className="text-slate-400" />
              <span>Sandbox Test Code</span>
            </div>

            <select
              value={language}
              onChange={(e) => setLanguage(e.target.value)}
              className="bg-transparent outline-none font-bold capitalize"
            >
              <option value="python">Python</option>
              <option value="javascript">Javascript</option>
              <option value="typescript">Typescript</option>
              <option value="java">Java</option>
              <option value="cpp">C++</option>
            </select>
          </div>

          <div className="flex-1 min-h-0">
            <MonacoEditor
              value={testCode}
              onChange={(val) => setTestCode(val || '')}
              language={language}
              markers={matchedLines.map(l => ({
                line: l,
                severity: 'critical',
                message: 'Custom rule matched violation pattern!'
              }))}
            />
          </div>
        </div>
      </div>

      {/* Matching Violations List */}
      {evaluationResults.length > 0 && (
        <div className="glass p-6 rounded-2xl border border-slate-200/50 dark:border-slate-800/40 space-y-4">
          <h3 className="text-base font-bold flex items-center gap-1.5">
            <Sparkles size={16} className="text-amber-500 animate-spin" />
            Violations Matched ({evaluationResults.length})
          </h3>
          
          <div className="space-y-3">
            {evaluationResults.map((e, idx) => (
              <div 
                key={idx}
                className="p-4 rounded-xl border border-slate-200 dark:border-slate-800 bg-white/60 dark:bg-slate-900/60 space-y-2"
              >
                <div className="flex items-center gap-3.5">
                  <span className="px-2 py-0.5 rounded text-[10px] bg-red-500/10 text-red-600 dark:text-red-400 font-extrabold uppercase border border-red-500/20">
                    {e.severity || 'high'}
                  </span>
                  {e.line > 0 && (
                    <span className="text-xs text-slate-400 font-mono">
                      Line {e.line}
                    </span>
                  )}
                </div>
                <h4 className="text-sm font-bold text-slate-800 dark:text-slate-100 leading-snug">{e.message}</h4>
                {e.suggestion && (
                  <p className="text-xs font-semibold text-slate-500 dark:text-slate-400 mt-1 pl-3 border-l-2 border-primary/20">
                    Fix: {e.suggestion}
                  </p>
                )}
              </div>
            ))}
          </div>
        </div>
      )}
    </div>
  );
};

export default RulesStudio;
