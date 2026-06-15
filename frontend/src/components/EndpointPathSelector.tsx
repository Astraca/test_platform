import { useEffect, useState, useMemo, useRef } from "react";
import { Input, Tag, Alert } from "antd";
import type { Endpoint } from "../types/models";
import { listEndpoints } from "../api/endpoints";

const METHOD_COLORS: Record<string, string> = {
  GET: "#059669", POST: "#3b82f6", PUT: "#d97706", PATCH: "#8b5cf6", DELETE: "#ef4444",
};

const REAL_METHODS = ["GET", "POST", "PUT", "PATCH", "DELETE"];
const METHOD_FILTERS = [{ value: "ALL", label: "全部方法" }, ...REAL_METHODS.map((m) => ({ value: m, label: m }))];

interface Props {
  projectId: number;
  method?: string;
  path?: string;
  onChange: (value: { method: string; path: string; endpointId: number | null }) => void;
  disabled?: boolean;
}

function methodTag(m: string) {
  const c = METHOD_COLORS[m] || "#6b7280";
  return (
    <code style={{ background: c, color: "#fff", padding: "1px 8px", borderRadius: 4, fontWeight: 700, fontSize: 11, lineHeight: "18px", flexShrink: 0 }}>
      {m}
    </code>
  );
}

export function EndpointPathSelector({ projectId, method, path, onChange, disabled }: Props) {
  const [endpoints, setEndpoints] = useState<Endpoint[]>([]);
  const [inputValue, setInputValue] = useState(path || "");
  const [open, setOpen] = useState(false);
  const [methodFilter, setMethodFilter] = useState("ALL");
  const [activeIndex, setActiveIndex] = useState(-1);
  const containerRef = useRef<HTMLDivElement>(null);

  // Sync external path changes
  useEffect(() => {
    if (path !== undefined && path !== inputValue) {
      setInputValue(path);
    }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [path]);

  useEffect(() => {
    listEndpoints(projectId).then(setEndpoints).catch(() => setEndpoints([]));
  }, [projectId]);

  // Find the endpoint matching the currently bound path+method
  const boundEp = useMemo(
    () => endpoints.find((ep) => ep.path === path && ep.method === method),
    [path, method, endpoints],
  );
  const boundDisabled = boundEp !== undefined && !boundEp.enabled;

  // Filter endpoints by methodFilter and searchKeyword
  const candidates = useMemo(() => {
    const q = inputValue.trim().toLowerCase();
    const mf = methodFilter && methodFilter !== "ALL" ? methodFilter : "";

    let list = endpoints.filter((ep) => {
      if (mf && ep.method !== mf) return false;
      return true;
    });

    if (q) {
      const scored = list
        .map((ep) => {
          const p = ep.path.toLowerCase();
          let score = 0;
          if (p === q) score = 100;
          else if (p.startsWith(q)) score = 80;
          else if (p.includes(q)) score = 50;
          else if ((ep.summary ?? "").toLowerCase().includes(q)) score = 30;
          else return null;
          return { ep, score };
        })
        .filter(Boolean)
        .sort((a, b) => {
          if (a!.score !== b!.score) return b!.score - a!.score;
          return a!.ep.path.localeCompare(b!.ep.path);
        }) as { ep: Endpoint; score: number }[];
      list = scored.map((s) => s.ep);
    } else {
      list.sort((a, b) => a.path.localeCompare(b.path) || a.method.localeCompare(b.method));
    }

    return list.slice(0, 20);
  }, [endpoints, methodFilter, inputValue]);

  // Close on click outside
  useEffect(() => {
    if (!open) return;
    const handler = (e: MouseEvent) => {
      if (containerRef.current && !containerRef.current.contains(e.target as Node)) {
        setOpen(false);
      }
    };
    document.addEventListener("mousedown", handler);
    return () => document.removeEventListener("mousedown", handler);
  }, [open]);

  const selectEndpoint = (ep: Endpoint) => {
    setInputValue(ep.path);
    setOpen(false);
    setActiveIndex(-1);
    onChange({ method: ep.method, path: ep.path, endpointId: ep.id });
  };

  const handleKeyDown = (e: React.KeyboardEvent) => {
    if (!open) { setOpen(true); setActiveIndex(-1); return; }
    if (e.key === "ArrowDown") {
      e.preventDefault();
      setActiveIndex((i) => Math.min(i + 1, candidates.length - 1));
    } else if (e.key === "ArrowUp") {
      e.preventDefault();
      setActiveIndex((i) => Math.max(i - 1, -1));
    } else if (e.key === "Enter") {
      e.preventDefault();
      if (activeIndex >= 0 && activeIndex < candidates.length) {
        selectEndpoint(candidates[activeIndex]);
      } else {
        setOpen(false);
      }
    } else if (e.key === "Escape") {
      setOpen(false);
    }
  };

  const handleInputBlur = () => {
    // Delay to allow click on dropdown item
    setTimeout(() => {
      if (!containerRef.current?.contains(document.activeElement)) {
        setOpen(false);
        if (inputValue && inputValue !== path) {
          const ep = endpoints.find((e) => e.path === inputValue);
          onChange({
            method: method || "GET",
            path: inputValue,
            endpointId: ep ? ep.id : null,
          });
        }
      }
    }, 150);
  };

  const isManualPath = path && path.startsWith("/") && !endpoints.some((ep) => ep.path === path);

  return (
    <div ref={containerRef} style={{ position: "relative" }}>
      <Input
        size="small"
        value={inputValue}
        disabled={disabled}
        placeholder="输入 /api 搜索接口路径，或手动填写路径"
        onChange={(e) => setInputValue(e.target.value)}
        onFocus={() => { setOpen(true); setActiveIndex(-1); }}
        onClick={() => { setOpen(true); setActiveIndex(-1); }}
        onKeyDown={handleKeyDown}
        onBlur={handleInputBlur}
      />

      {/* Dropdown panel */}
      {open && (
        <div
          style={{
            position: "absolute",
            top: "100%",
            left: 0,
            right: 0,
            zIndex: 1050,
            marginTop: 4,
            background: "#fff",
            borderRadius: 12,
            border: "1px solid #ded8fa",
            boxShadow: "0 8px 24px rgba(126,108,211,0.16)",
            maxHeight: 320,
            overflow: "hidden",
            display: "flex",
            flexDirection: "column",
          }}
        >
          {/* Method filter row */}
          <div
            style={{
              display: "flex",
              gap: 4,
              padding: "8px 10px",
              borderBottom: "1px solid #ebe7ff",
              background: "#faf8ff",
              flexWrap: "wrap",
            }}
          >
            {METHOD_FILTERS.map((mf) => (
              <Tag
                key={mf.value}
                style={{
                  cursor: "pointer",
                  background: methodFilter === mf.value ? "#6F5ED6" : "#F0EDFF",
                  color: methodFilter === mf.value ? "#fff" : "#6D6780",
                  border: methodFilter === mf.value ? "none" : "1px solid #ded8fa",
                  fontWeight: methodFilter === mf.value ? 600 : 400,
                  borderRadius: 6,
                  padding: "1px 10px",
                  fontSize: 11,
                  lineHeight: "20px",
                }}
                onMouseDown={(e) => {
                  e.preventDefault();
                  e.stopPropagation();
                  setMethodFilter(mf.value);
                }}
              >
                {mf.label}
              </Tag>
            ))}
          </div>

          {/* Endpoint list */}
          <div style={{ overflow: "auto", flex: 1 }}>
            {candidates.length === 0 ? (
              <div style={{ padding: "24px 16px", textAlign: "center", color: "#9a94ad", fontSize: 12 }}>
                {endpoints.length === 0
                  ? "当前项目暂无接口资产，可先导入 OpenAPI，或手动输入路径"
                  : "无匹配接口，可手动输入路径"}
              </div>
            ) : (
              candidates.map((ep, idx) => {
                const isActive = idx === activeIndex;
                const isDisabledEp = !ep.enabled;
                const isSelected = ep.path === path && ep.method === method;
                return (
                  <div
                    key={ep.id}
                    onMouseDown={(e) => {
                      e.preventDefault(); // prevent input blur
                      if (!isDisabledEp) selectEndpoint(ep);
                    }}
                    onMouseEnter={() => setActiveIndex(idx)}
                    style={{
                      display: "flex",
                      alignItems: "center",
                      gap: 8,
                      padding: "8px 12px",
                      cursor: isDisabledEp ? "not-allowed" : "pointer",
                      background: isActive ? "#f5f2ff" : isSelected ? "#faf8ff" : "transparent",
                      opacity: isDisabledEp ? 0.45 : 1,
                      borderBottom: "1px solid #f5f2ff",
                      transition: "background 0.15s",
                    }}
                  >
                    {methodTag(ep.method)}
                    <code style={{ fontSize: 13, flex: 1, overflow: "hidden", textOverflow: "ellipsis", whiteSpace: "nowrap" }}>
                      {ep.path}
                    </code>
                    {ep.summary && (
                      <span style={{ fontSize: 11, color: "#9a94ad", flexShrink: 0, maxWidth: 160, overflow: "hidden", textOverflow: "ellipsis", whiteSpace: "nowrap" }}>
                        {ep.summary}
                      </span>
                    )}
                    {isDisabledEp && (
                      <Tag style={{ background: "#F3F3F6", color: "#777386", border: "1px solid #C8C5D4", borderRadius: 4, fontSize: 10, lineHeight: "16px", padding: "0 5px", flexShrink: 0 }}>
                        已禁用
                      </Tag>
                    )}
                    {isSelected && (
                      <Tag style={{ background: "#EAF8F1", color: "#2F8F66", border: "none", borderRadius: 4, fontSize: 10, lineHeight: "16px", padding: "0 5px", flexShrink: 0 }}>
                        当前
                      </Tag>
                    )}
                  </div>
                );
              })
            )}
          </div>
        </div>
      )}

      {/* Disabled endpoint warning */}
      {boundDisabled && (
        <Alert type="warning" showIcon style={{ marginTop: 8, borderRadius: 8 }}
          message={
            <span style={{ fontSize: 12 }}>
              当前关联接口 <b>{boundEp.method} {boundEp.path}</b> 已禁用，不能审核或执行。请更换接口或启用该接口。
            </span>
          }
        />
      )}

      {/* Manual path hint */}
      {isManualPath && !boundDisabled && (
        <div style={{ position: "absolute", top: "100%", left: 0, fontSize: 10, color: "#9a94ad", marginTop: 2, whiteSpace: "nowrap" }}>
          该路径未关联接口资产，不参与接口覆盖率统计
        </div>
      )}
    </div>
  );
}
