import React from 'react';
import Editor, { Monaco } from '@monaco-editor/react';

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
    };
    return map[lang.toLowerCase()] || 'plaintext';
  };

  const handleEditorDidMount = (editor: any, monaco: Monaco) => {
    if (markers.length > 0) {
      const editorMarkers = markers.map(m => ({
        startLineNumber: m.line,
        startColumn: 1,
        endLineNumber: m.line,
        endColumn: 100,
        message: m.message,
        severity: m.severity === 'critical' || m.severity === 'high' 
          ? monaco.MarkerSeverity.Error 
          : monaco.MarkerSeverity.Warning
      }));
      monaco.editor.setModelMarkers(editor.getModel(), 'owner', editorMarkers);
    }
  };

  return (
    <div className="w-full h-full border border-slate-200 dark:border-slate-800 rounded-lg overflow-hidden">
      <Editor
        height="100%"
        language={mapEditorLanguage(language)}
        value={value}
        onChange={onChange}
        theme="vs-dark"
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
