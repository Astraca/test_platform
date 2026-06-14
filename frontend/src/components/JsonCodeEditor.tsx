import { useRef } from "react";
import Editor, { type OnMount } from "@monaco-editor/react";
import type { editor } from "monaco-editor";
import { Button, Space, message } from "antd";
import { FormatPainterOutlined, ClearOutlined } from "@ant-design/icons";

interface Props {
  value: string;
  onChange: (value: string) => void;
  height?: number;
  readOnly?: boolean;
}

export function JsonCodeEditor({ value, onChange, height = 160, readOnly }: Props) {
  const editorRef = useRef<editor.IStandaloneCodeEditor | null>(null);

  const handleMount: OnMount = (ed) => {
    editorRef.current = ed;
  };

  const handleFormat = () => {
    if (!value.trim()) return;
    try {
      const parsed = JSON.parse(value);
      const formatted = JSON.stringify(parsed, null, 2);
      onChange(formatted);
      message.success("格式化成功");
    } catch {
      message.error("JSON 格式错误，无法格式化");
    }
  };

  const handleClear = () => {
    onChange("");
    message.success("已清空");
  };

  return (
    <div>
      {/* Toolbar */}
      <div
        style={{
          display: "flex",
          justifyContent: "space-between",
          alignItems: "center",
          marginBottom: 6,
        }}
      >
        <span style={{ fontSize: 12, color: "#6D6780", fontWeight: 500 }}>
          请求体 JSON
        </span>
        <Space size="small">
          <Button
            size="small"
            icon={<FormatPainterOutlined />}
            onClick={handleFormat}
            disabled={readOnly}
          >
            格式化
          </Button>
          <Button
            size="small"
            icon={<ClearOutlined />}
            onClick={handleClear}
            disabled={readOnly}
          >
            清空
          </Button>
        </Space>
      </div>

      <div className="monaco-wrap">
        <Editor
          height={height}
          language="json"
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
            overviewRulerLanes: 0,
            hideCursorInOverviewRuler: true,
            fontSize: 13,
            fontFamily: "JetBrains Mono, Consolas, Monaco, monospace",
            renderLineHighlight: "line",
            folding: true,
            smoothScrolling: true,
            padding: { top: 8 },
            readOnly: readOnly,
          }}
        />
      </div>
    </div>
  );
}
