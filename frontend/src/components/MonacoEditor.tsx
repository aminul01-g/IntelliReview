import React, { useEffect, useRef } from 'react';
import Editor, { Monaco } from '@monaco-editor/react';
import { useTheme } from '../contexts/ThemeContext';

interface MonacoEditorProps {
  value: string;
  onChange: (val: string | undefined) => void;
  language?: string;
  readOnly?: boolean;
  markers?: Array<{
    line: number;
    severity: string;
    message: string;
  }>;
}

const MonacoEditor: React.FC<MonacoEditorProps> = ({
  value,
  onChange,
  language = 'python',
  readOnly = false,
  markers = []
}) => {
  const { theme } = useTheme();
  const editorRef = useRef<any>(null);
  const monacoRef = useRef<Monaco | null>(null);

  const mapEditorLanguage = (lang: string) => {
    const map: Record<string, string> = {
      python: 'python',
      javascript: 'javascript',
      typescript: 'typescript',
      js: 'javascript',
      ts: 'typescript',
      java: 'java',
      cpp: 'cpp',
      c: 'cpp',
      markdown: 'markdown',
      yaml: 'yaml',
    };
    return map[lang.toLowerCase()] || 'plaintext';
  };

  const applyMarkers = () => {
    const editor = editorRef.current;
    const monaco = monacoRef.current;
    if (!editor || !monaco) return;
    const model = editor.getModel();
    if (!model) return;
    const editorMarkers = markers
      .filter(m => m.line > 0)
      .map(m => ({
        startLineNumber: m.line,
        startColumn: 1,
        endLineNumber: m.line,
        endColumn: 100,
        message: m.message,
        severity: m.severity === 'critical' || m.severity === 'high'
          ? monaco.MarkerSeverity.Error
          : monaco.MarkerSeverity.Warning
      }));
    monaco.editor.setModelMarkers(model, 'owner', editorMarkers);
  };

  const handleEditorDidMount = (editor: any, monaco: Monaco) => {
    editorRef.current = editor;
    monacoRef.current = monaco;
    applyMarkers();
  };

  // Markers arrive after mount (analysis completes later): re-apply
  // whenever they change, not only in onMount.
  useEffect(() => {
    applyMarkers();
  }, [markers]);

  return (
    <div className="w-full h-full border border-slate-200 dark:border-slate-800 rounded-lg overflow-hidden">
      <Editor
        height="100%"
        language={mapEditorLanguage(language)}
        value={value}
        onChange={onChange}
        theme={theme === 'dark' ? 'vs-dark' : 'light'}
        onMount={handleEditorDidMount}
        options={{
          readOnly,
          minimap: { enabled: false },
          fontSize: 14,
          lineNumbers: 'on',
          scrollBeyondLastLine: false,
          automaticLayout: true,
        }}
      />
    </div>
  );
};

export default MonacoEditor;
