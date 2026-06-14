import { useRef } from "react";
import Editor, { type OnMount } from "@monaco-editor/react";
import type { editor } from "monaco-editor";
import type { OpenApiLang } from "../utils/openapiContent";

interface Props {
  value: string;
  language: OpenApiLang;
  onChange: (value: string) => void;
  height?: number;
}

export function OpenApiCodeEditor({ value, language, onChange, height = 320 }: Props) {
  const editorRef = useRef<editor.IStandaloneCodeEditor | null>(null);

  const handleMount: OnMount = (ed) => {
    editorRef.current = ed;
  };

  return (
    <div className="monaco-wrap">
      <Editor
        height={height}
        language={language}
        value={value}
        onChange={(v) => onChange(v ?? "")}
        onMount={handleMount}
        theme="openapi-light"
        beforeMount={(monaco) => {
          monaco.editor.defineTheme("openapi-light", {
            base: "vs",
            inherit: true,
            rules: [
              { token: "string.key.json", foreground: "7c3aed", fontStyle: "bold" },
              { token: "string.value.json", foreground: "059669" },
              { token: "number", foreground: "d97706" },
              { token: "keyword", foreground: "6366f1" },
              { token: "comment", foreground: "9a94ad", fontStyle: "italic" },
            ],
            colors: {
              "editor.background": "#faf8ff",
              "editor.lineHighlightBackground": "#f5f2ff",
              "editorLineNumber.foreground": "#9a94ad",
              "editorLineNumber.activeForeground": "#6F5ED6",
              "editorCursor.foreground": "#7c3aed",
            },
          });
        }}
        options={{
          tabSize: 2,
          insertSpaces: true,
          detectIndentation: false,
          minimap: { enabled: false },
          lineNumbers: "on",
          wordWrap: "on",
          bracketPairColorization: { enabled: true },
          autoClosingBrackets: "always",
          autoClosingQuotes: "always",
          matchBrackets: "always",
          scrollBeyondLastLine: false,
          scrollbar: {
            alwaysConsumeMouseWheel: false,
          },
          fontSize: 13,
          fontFamily: "JetBrains Mono, Consolas, Monaco, monospace",
          renderLineHighlight: "line",
          folding: true,
          smoothScrolling: true,
          padding: { top: 12 },
        }}
      />
    </div>
  );
}
