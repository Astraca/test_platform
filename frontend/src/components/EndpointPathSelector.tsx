import { useEffect, useState, useMemo } from "react";
import { AutoComplete, Tag, Space, Switch, Alert } from "antd";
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

function epLabel(ep: Endpoint, dimmed: boolean) {
  return (
    <Space size={8} style={{ display: "flex", alignItems: "center", opacity: dimmed ? 0.45 : 1 }}>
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
      {!ep.enabled && (
        <Tag
          style={{
            background: "#F3F3F6",
            color: "#777386",
            border: "1px solid #C8C5D4",
            borderRadius: 4,
            fontSize: 10,
            lineHeight: "16px",
            padding: "0 5px",
          }}
        >
          已禁用
        </Tag>
      )}
    </Space>
  );
}

export function EndpointPathSelector({ projectId, method, path, onChange, disabled }: Props) {
  const [endpoints, setEndpoints] = useState<Endpoint[]>([]);
  const [inputValue, setInputValue] = useState(path || "");
  const [showDisabled, setShowDisabled] = useState(false);

  useEffect(() => {
    listEndpoints(projectId)
      .then(setEndpoints)
      .catch(() => setEndpoints([]));
  }, [projectId]);

  // Sync external path changes
  useEffect(() => {
    if (path !== undefined && path !== inputValue) {
      setInputValue(path);
    }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [path]);

  // Find the endpoint matching the currently bound path
  const boundEp = useMemo(
    () => endpoints.find((ep) => ep.path === path && ep.method === method),
    [path, method, endpoints],
  );

  // Whether the bound endpoint is disabled
  const boundDisabled = boundEp !== undefined && !boundEp.enabled;

  const options = useMemo(() => {
    if (!inputValue || !inputValue.startsWith("/")) return [];
    const q = inputValue.toLowerCase();

    const methodFilter = method && method !== "ALL" ? method : "";

    // Filter by enabled unless showing disabled
    const candidates = endpoints.filter((ep) => {
      if (methodFilter && ep.method !== methodFilter) return false;
      if (!showDisabled && !ep.enabled) return false;
      return true;
    });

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
      label: epLabel(ep, !ep.enabled),
      endpointId: ep.id,
      method: ep.method,
      disabled: !ep.enabled,
    }));
  }, [inputValue, endpoints, method, showDisabled]);

  const notFoundText =
    endpoints.length === 0
      ? "当前项目暂无接口资产，可先导入 OpenAPI，或手动输入路径"
      : "无匹配接口，可手动输入路径";

  // Manual path hint (path doesn't match any endpoint OR matches but we haven't chosen)
  const isManualPath =
    path && path.startsWith("/") && !endpoints.some((ep) => ep.path === path);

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
          const opt = option as { endpointId?: number; method?: string; value?: string; disabled?: boolean };
          // Block selection of disabled endpoints
          if (opt.disabled) return;
          const epId = opt.endpointId ?? null;
          const epMethod = opt.method || "GET";
          const epPath = opt.value || "";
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
        notFoundContent={notFoundText}
        filterOption={false}
      />

      {/* Warning when bound endpoint is disabled */}
      {boundDisabled && (
        <Alert
          type="warning"
          showIcon
          style={{ marginTop: 8, borderRadius: 8 }}
          message={
            <span style={{ fontSize: 12 }}>
              当前关联接口 <b>{boundEp.method} {boundEp.path}</b> 已禁用，不能审核或执行。请更换接口或启用该接口。
            </span>
          }
        />
      )}

      {/* Toggle for showing disabled endpoints */}
      <div style={{ marginTop: 6, display: "flex", alignItems: "center", gap: 6 }}>
        <Switch
          size="small"
          checked={showDisabled}
          onChange={setShowDisabled}
        />
        <span style={{ fontSize: 11, color: "#9a94ad" }}>显示禁用接口</span>
      </div>

      {/* Manual path hint */}
      {isManualPath && !boundDisabled && (
        <div
          style={{
            fontSize: 10,
            color: "#9a94ad",
            marginTop: 4,
          }}
        >
          该路径未关联接口资产，不参与接口覆盖率统计
        </div>
      )}
    </div>
  );
}
