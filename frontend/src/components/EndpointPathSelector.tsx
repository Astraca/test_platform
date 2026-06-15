import { useEffect, useState, useMemo } from "react";
import { AutoComplete, Tag, Space } from "antd";
import type { Endpoint } from "../types/models";
import { listEndpoints } from "../api/endpoints";

const METHOD_COLORS: Record<string, string> = {
  GET: "#059669",
  POST: "#3b82f6",
  PUT: "#d97706",
  PATCH: "#8b5cf6",
  DELETE: "#ef4444",
};

interface Props {
  projectId: number;
  method?: string;
  path?: string;
  onChange: (value: { method: string; path: string; endpointId: number | null }) => void;
  disabled?: boolean;
}

export function EndpointPathSelector({ projectId, method, path, onChange, disabled }: Props) {
  const [endpoints, setEndpoints] = useState<Endpoint[]>([]);
  const [inputValue, setInputValue] = useState(path || "");

  useEffect(() => {
    listEndpoints(projectId)
      .then(setEndpoints)
      .catch(() => setEndpoints([]));
  }, [projectId]);

  // Sync external path changes (intentionally not syncing on inputValue)
  useEffect(() => {
    if (path !== undefined && path !== inputValue) {
      setInputValue(path);
    }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [path]);

  const options = useMemo(() => {
    if (!inputValue || !inputValue.startsWith("/")) return [];
    const q = inputValue.toLowerCase();

    // Filter endpoints by method if one is selected (ALL or empty = no filter)
    const methodFilter = method && method !== "ALL" ? method : "";
    const candidates = methodFilter
      ? endpoints.filter((ep) => ep.method === methodFilter)
      : endpoints;

    // Sort: prefix match first, then contains match, then by method/path
    const scored = candidates
      .map((ep) => {
        const epPath = ep.path.toLowerCase();
        let score = 0;
        if (epPath === q) score = 100;
        else if (epPath.startsWith(q)) score = 80;
        else if (epPath.includes(q)) score = 50;
        else return null;
        return { ep, score };
      })
      .filter(Boolean)
      .sort((a, b) => {
        if (a!.score !== b!.score) return b!.score - a!.score;
        return a!.ep.path.localeCompare(b!.ep.path) || a!.ep.method.localeCompare(b!.ep.method);
      }) as { ep: Endpoint; score: number }[];

    return scored.map(({ ep }) => ({
      value: ep.path,
      label: (
        <Space size={8} style={{ display: "flex", alignItems: "center" }}>
          <Tag
            style={{
              background: METHOD_COLORS[ep.method] || "#6b7280",
              color: "#fff",
              border: "none",
              fontWeight: 700,
              fontSize: 10,
              borderRadius: 4,
              padding: "0 6px",
              lineHeight: "18px",
              flexShrink: 0,
            }}
          >
            {ep.method}
          </Tag>
          <code style={{ fontSize: 13 }}>{ep.path}</code>
          {ep.summary && (
            <span style={{ fontSize: 11, color: "#9a94ad", flexShrink: 0 }}>
              {ep.summary.length > 30 ? ep.summary.slice(0, 30) + "…" : ep.summary}
            </span>
          )}
        </Space>
      ),
      endpointId: ep.id,
      method: ep.method,
    }));
  }, [inputValue, endpoints, method]);

  // Track whether current path matches an endpoint (for "not associated" hint)
  const matchedEp = useMemo(
    () => endpoints.find((ep) => ep.path === path),
    [path, endpoints],
  );

  return (
    <div style={{ position: "relative" }}>
      <AutoComplete
        size="small"
        value={inputValue}
        disabled={disabled}
        placeholder="输入 /api 搜索接口路径，或手动填写路径"
        style={{ width: "100%" }}
        options={options}
        onChange={(v) => setInputValue(v)}
        onSelect={(_, option) => {
          const epId = (option as { endpointId?: number }).endpointId ?? null;
          const epMethod = (option as { method?: string }).method || "GET";
          const epPath = (option as { value?: string }).value || "";
          setInputValue(epPath);
          onChange({ method: epMethod, path: epPath, endpointId: epId });
        }}
        onBlur={() => {
          if (inputValue && inputValue !== path) {
            const ep = endpoints.find((e) => e.path === inputValue);
            onChange({
              method: method || "GET",
              path: inputValue,
              endpointId: ep ? ep.id : null,
            });
          }
        }}
        notFoundContent={
          endpoints.length === 0
            ? "当前项目暂无接口资产，可先导入 OpenAPI，或手动输入路径"
            : "无匹配接口"
        }
        filterOption={false}
      />
      {path && path.startsWith("/") && !matchedEp && (
        <div
          style={{
            fontSize: 10,
            color: "#9a94ad",
            position: "absolute",
            top: "100%",
            left: 0,
            whiteSpace: "nowrap",
            marginTop: 2,
          }}
        >
          该路径未关联接口资产，不参与接口覆盖率统计
        </div>
      )}
    </div>
  );
}
