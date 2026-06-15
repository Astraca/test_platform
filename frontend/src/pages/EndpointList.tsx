import { useEffect, useState, useRef } from "react";
import { useParams } from "react-router-dom";
import { Table, Select, Button, Space, Modal, Input, Popconfirm, Upload, Tag, message } from "antd";
import { ImportOutlined, EditOutlined, DeleteOutlined, CheckCircleFilled, CloseCircleFilled, MinusCircleFilled, ApartmentOutlined, DownloadOutlined, UploadOutlined, FormatPainterOutlined, ClearOutlined, EyeOutlined } from "@ant-design/icons";
import { listEndpoints, importApiSpec, updateEndpoint, deleteEndpoint } from "../api/endpoints";
import { EndpointSchemaEditModal } from "../components/EndpointSchemaEditModal";
import { OpenApiCodeEditor } from "../components/OpenApiCodeEditor";
import { detectType, validateText, formatText } from "../utils/openapiContent";
import type { OpenApiLang } from "../utils/openapiContent";
import type { Endpoint } from "../types/models";
import { Loading, ErrorBlock, Empty } from "../components";
import { formatDateTime } from "../utils/labels";
import { filterByKeyword } from "../utils/search";
import { api } from "../api/client";

const API_BASE = import.meta.env.VITE_API_BASE_URL ?? "http://localhost:8000";
const METHODS = ["GET", "POST", "PUT", "PATCH", "DELETE"];
const TEMPLATE_URL = (pid: number, fmt: string) => `${API_BASE}/api/projects/${pid}/api-specs/template/${fmt}`;

interface PreviewItem {
  method: string;
  path: string;
  tags: string[];
  summary: string | null;
  description: string | null;
  operation_id: string | null;
}

export function EndpointList() {
  const { projectId } = useParams<{ projectId: string }>();
  const pid = Number(projectId);
  const [data, setData] = useState<Endpoint[] | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [filter, setFilter] = useState({ method: "", tag: "", search: "" });
  const [keyword, setKeyword] = useState("");
  const debounceRef = useRef<ReturnType<typeof setTimeout> | null>(null);
  const [importOpen, setImportOpen] = useState(false);
  const [specContent, setSpecContent] = useState("");
  const [specLang, setSpecLang] = useState<OpenApiLang>("yaml");
  const [fileName, setFileName] = useState("");
  const [preview, setPreview] = useState<PreviewItem[] | null>(null);
  const [previewLoading, setPreviewLoading] = useState(false);
  const [importing, setImporting] = useState(false);

  // warn when switching language after content is loaded
  const handleLangChange = (lang: OpenApiLang) => {
    if (specContent.trim() && lang !== specLang) {
      message.warning(`已切换为 ${lang.toUpperCase()} 模式，请确认内容格式正确`);
    }
    setSpecLang(lang);
  };

  // edit modal
  const [editOpen, setEditOpen] = useState(false);
  const [editing, setEditing] = useState<Endpoint | null>(null);
  const [schemaEndpoint, setSchemaEndpoint] = useState<Endpoint | null>(null);
  const [editForm, setEditForm] = useState({ method: "", path: "", summary: "", description: "" });

  const load = () => {
    const params: Record<string, string> = {};
    if (filter.method) params.method = filter.method;
    if (filter.tag) params.tag = filter.tag;
    listEndpoints(pid, params).then(setData).catch((e) => setError(e.message));
  };
  useEffect(load, [pid, filter]);

  // Local keyword filter (MVP frontend search)
  const filteredData = data
    ? filterByKeyword(data, keyword, (ep) => [ep.method, ep.path, ep.summary ?? "", (ep.tags ?? []).join(" ")])
    : null;

  const handleSearchChange = (v: string) => {
    setFilter((f) => ({ ...f, search: v }));
    if (debounceRef.current) clearTimeout(debounceRef.current);
    debounceRef.current = setTimeout(() => setKeyword(v), 300);
  };

  // ── import helpers ──

  const loadFileContent = (file: File) => {
    const lang = detectType(file.name);
    const reader = new FileReader();
    reader.onload = (e) => {
      setSpecContent(e.target?.result as string || "");
      setSpecLang(lang);
      setFileName(file.name);
      setPreview(null);
      message.success(`已加载 ${file.name}`);
    };
    reader.readAsText(file);
  };

  const handleFormat = () => {
    if (!specContent.trim()) { message.warning("内容为空"); return; }
    try {
      const formatted = formatText(specContent, specLang);
      setSpecContent(formatted);
      message.success("格式化成功");
    } catch (e) {
      message.error(`格式化失败：${(e as Error).message}`);
    }
  };

  const handlePreview = async () => {
    if (!specContent.trim()) { message.warning("内容为空"); return; }
    const check = validateText(specContent, specLang);
    if (!check.valid) { message.error(`语法错误：${check.error}`); return; }

    setPreviewLoading(true);
    try {
      const resp = await api.post<{ endpoints: PreviewItem[]; endpoint_count: number; title: string }>(
        `/api/projects/${pid}/api-specs/preview`,
        { name: fileName || "preview", spec_type: specLang === "json" ? "openapi_json" : "openapi_yaml", raw_content: specContent },
      );
      setPreview(resp.endpoints);
      message.success(`解析成功，共 ${resp.endpoint_count} 个接口`);
    } catch (e) {
      message.error(`预览失败：${(e as Error).message}`);
    } finally {
      setPreviewLoading(false);
    }
  };

  const handleImport = async () => {
    if (!specContent.trim()) { message.warning("请先加载或粘贴 OpenAPI 内容"); return; }
    // validate before import (no preview required)
    const check = validateText(specContent, specLang);
    if (!check.valid) { message.error(`内容校验失败：${check.error}`); return; }
    setImporting(true);
    try {
      const isJson = specLang === "json";
      await importApiSpec(pid, {
        name: fileName || "导入的接口文档",
        spec_type: isJson ? "openapi_json" : "openapi_yaml",
        raw_content: specContent,
      });
      setSpecContent(""); setFileName(""); setPreview(null); setImportOpen(false);
      message.success("导入成功"); load();
    } catch (e) {
      message.error(`导入失败：${(e as Error).message}`);
    } finally {
      setImporting(false);
    }
  };

  // ── toggle enable ──

  const handleToggleEnable = async (ep: Endpoint, checked: boolean) => {
    await updateEndpoint(ep.id, { enabled: checked });
    if (checked) message.success(`${ep.method} ${ep.path} 已启用`, 2);
    else message.error(`${ep.method} ${ep.path} 已禁用`, 2);
    load();
  };

  const handleEnableAll = async (enable: boolean) => {
    if (!data) return;
    const targets = data.filter((ep) => ep.enabled !== enable);
    for (const ep of targets) await updateEndpoint(ep.id, { enabled: enable });
    message[enable ? "success" : "error"](`已${enable ? "启用" : "禁用"} ${targets.length} 个接口`, 3);
    load();
  };

  // ── edit ──

  const openEdit = (ep: Endpoint) => {
    setEditing(ep);
    setEditForm({ method: ep.method, path: ep.path, summary: ep.summary || "", description: ep.description || "" });
    setEditOpen(true);
  };

  const handleEditSave = async () => {
    if (!editing) return;
    await updateEndpoint(editing.id, {
      method: editForm.method, path: editForm.path,
      summary: editForm.summary, description: editForm.description,
    });
    message.success("接口已更新"); setEditOpen(false); setEditing(null); load();
  };

  const handleDelete = async (id: number) => {
    await deleteEndpoint(id); message.success("接口已删除"); load();
  };

  if (error) return <ErrorBlock message={error} onRetry={load} />;
  if (!data) return <Loading />;

  return (
    <div>
      <div style={{ marginBottom: 24, display: "flex", justifyContent: "space-between", alignItems: "flex-start" }}>
        <div>
          <h1 className="page-title">接口资产</h1>
          <p className="page-subtitle">被测系统的 API 接口列表。导入 OpenAPI 文档可自动生成接口资产。</p>
        </div>
        <Space>
          <a href={TEMPLATE_URL(pid, "json")} download>
            <Button size="small" icon={<DownloadOutlined />}>JSON 模板</Button>
          </a>
          <a href={TEMPLATE_URL(pid, "yaml")} download>
            <Button size="small" icon={<DownloadOutlined />}>YAML 模板</Button>
          </a>
          <Button type="primary" icon={<ImportOutlined />} onClick={() => setImportOpen(true)}>导入 OpenAPI</Button>
        </Space>
      </div>

      {/* Import Modal */}
      <Modal title="导入 OpenAPI 接口文档" open={importOpen}
        onCancel={() => { setImportOpen(false); setPreview(null); }}
        footer={null} destroyOnClose width={960}>

        {/* toolbar — single row */}
        <div style={{ display: "flex", gap: 12, marginBottom: 12, alignItems: "center" }}>
          <code style={{
            background: specLang === "json" ? "#fef3c7" : "#dcfce7",
            color: specLang === "json" ? "#92400e" : "#166534",
            padding: "4px 12px", borderRadius: 8, fontWeight: 600, fontSize: 13, flexShrink: 0,
          }}>
            {specLang.toUpperCase()}
          </code>
          {fileName && (
            <code style={{ background: "#f0edff", color: "#6F5ED6", padding: "4px 12px", borderRadius: 8, fontSize: 13, flexShrink: 0, maxWidth: 160, overflow: "hidden", textOverflow: "ellipsis", whiteSpace: "nowrap" }}>
              {fileName}
            </code>
          )}
          <Select value={specLang} onChange={handleLangChange} size="small"
            disabled={!!fileName}
            style={{ width: 80, flexShrink: 0 }}
            options={[{ value: "json", label: "JSON" }, { value: "yaml", label: "YAML" }]} />
          <Button size="small" icon={<FormatPainterOutlined />} onClick={handleFormat}>格式化</Button>
          <Button size="small" icon={<ClearOutlined />}
            onClick={() => { setSpecContent(""); setFileName(""); setPreview(null); }}>清空</Button>
          <Button size="small" icon={<EyeOutlined />} onClick={handlePreview} loading={previewLoading}>预览</Button>
          {preview && <Button size="small" onClick={() => setPreview(null)}>编辑</Button>}

          {/* spacer */}
          <div style={{ flex: 1 }} />

          {/* compact upload dragger */}
          <Upload.Dragger
            accept=".json,.yaml,.yml"
            showUploadList={false}
            style={{ padding: "6px 14px", borderRadius: 14, width: 180, flexShrink: 0 }}
            beforeUpload={(file) => {
              if (specContent.trim()) {
                Modal.confirm({
                  title: "覆盖确认",
                  content: `已有内容将被 ${file.name} 覆盖，是否继续？`,
                  okText: "覆盖", cancelText: "取消",
                  onOk: () => loadFileContent(file),
                });
              } else {
                loadFileContent(file);
              }
              return false;
            }}>
            <Space size={4}>
              <UploadOutlined style={{ fontSize: 16, color: "#9B8AE8", opacity: 0.6 }} />
              <span style={{ fontSize: 12, color: "#6D6780", whiteSpace: "nowrap" }}>拖曳或点击上传</span>
            </Space>
          </Upload.Dragger>
        </div>

        {/* Monaco editor (hidden when previewing) */}
        {!preview && (
          <div style={{ marginBottom: 12 }}>
            <OpenApiCodeEditor value={specContent} language={specLang} onChange={setSpecContent} height={320} />
          </div>
        )}

        {/* Preview table */}
        {preview && (
          <div className="soft-card" style={{ padding: 0, marginBottom: 12 }}>
            <Table<PreviewItem> dataSource={preview} rowKey="path" size="small"
              pagination={false}
              columns={[
                { title: "方法", dataIndex: "method", width: 70, render: (v: string) => <Tag>{v}</Tag> },
                { title: "路径", dataIndex: "path", render: (v: string) => <code>{v}</code> },
                { title: "标签", dataIndex: "tags", width: 120, render: (v: string[]) => (v || []).join(", ") },
                { title: "摘要", dataIndex: "summary", width: 180, render: (v: string | null) => v || "-" },
                { title: "描述", dataIndex: "description", width: 200, render: (v: string | null) => v || "-" },
              ]}
            />
          </div>
        )}
        {!preview && !specContent && (
          <p className="muted" style={{ textAlign: "center", padding: 12 }}>上传文件或粘贴 OpenAPI 内容到编辑器中</p>
        )}

        {/* Import button — enabled when content exists */}
        <div style={{ display: "flex", justifyContent: "flex-end", borderTop: "1px solid #ebe7ff", paddingTop: 12 }}>
          <Button type="primary" onClick={handleImport} loading={importing}
            disabled={!specContent.trim()}>
            确认导入
          </Button>
        </div>
      </Modal>

      {/* Table toolbar */}
      <Space style={{ marginBottom: 16 }}>
        <Select placeholder="全部方法" allowClear style={{ width: 140 }} value={filter.method || undefined}
          onChange={(v) => setFilter({ ...filter, method: v || "" })}
          options={METHODS.map((m) => {
            const cmap: Record<string, string> = { GET: "#059669", POST: "#3b82f6", PUT: "#d97706", PATCH: "#8b5cf6", DELETE: "#ef4444" };
            return { value: m, label: <code style={{ background: cmap[m] || "#6b7280", color: "#fff", padding: "2px 8px", borderRadius: 4, fontWeight: 700, fontSize: 11 }}>{m}</code> };
          })} />
        <Input allowClear placeholder="搜索路径…" value={filter.search}
          onChange={(e) => handleSearchChange(e.target.value)} style={{ width: 240 }} />
      </Space>

      {!data ? <Loading /> : data.length === 0 ? <Empty message="暂无接口，请导入 OpenAPI 文档" /> : filteredData!.length === 0 ? <Empty message="暂无匹配的接口" /> : (
        <div className="soft-card" style={{ padding: 0 }}>
          <Table<Endpoint> dataSource={filteredData!} rowKey="id"
            pagination={{ defaultPageSize: 5, pageSizeOptions: [5, 10, 15], showSizeChanger: true, showTotal: (t: number) => `共 ${t} 条接口` }}
            columns={[
              {
                title: (() => {
                  const allOn = data.every((ep) => ep.enabled);
                  const allOff = data.every((ep) => !ep.enabled);
                  if (allOn) return <CheckCircleFilled style={{ color: "#5BB98C", fontSize: 19, cursor: "pointer" }} onClick={() => handleEnableAll(false)} title="全部禁用" />;
                  if (allOff) return <CloseCircleFilled style={{ color: "#E76F7A", fontSize: 19, cursor: "pointer" }} onClick={() => handleEnableAll(true)} title="全部启用" />;
                  return <MinusCircleFilled style={{ color: "#9A94AD", fontSize: 19, cursor: "pointer" }} onClick={() => handleEnableAll(true)} title="全部启用" />;
                })(),
                width: 60,
                render: (_, r) => (
                  <span onClick={() => handleToggleEnable(r, !r.enabled)} style={{ cursor: "pointer", fontSize: 18 }}>
                    {r.enabled ? <CheckCircleFilled style={{ color: "#5BB98C" }} /> : <CloseCircleFilled style={{ color: "#E76F7A" }} />}
                  </span>
                ),
              },
              { title: "方法", dataIndex: "method", width: 70, sorter: (a: Endpoint, b: Endpoint) => a.method.localeCompare(b.method),
                render: (v: string) => {
                  const cmap: Record<string, string> = { GET: "#059669", POST: "#3b82f6", PUT: "#d97706", PATCH: "#8b5cf6", DELETE: "#ef4444" };
                  return <code style={{ background: cmap[v] || "#6b7280", color: "#fff", padding: "2px 8px", borderRadius: 4, fontWeight: 700, fontSize: 12 }}>{v}</code>;
                } },
              { title: "路径", dataIndex: "path", sorter: (a: Endpoint, b: Endpoint) => a.path.localeCompare(b.path), render: (v: string) => <code>{v}</code> },
              { title: "摘要", dataIndex: "summary", width: 200, render: (v: string | null) => v || "-" },
              { title: "标签", dataIndex: "tags", width: 140, render: (v: string[]) => (v || []).join(", ") || "-" },
              { title: "创建时间", dataIndex: "created_at", width: 160, sorter: (a: Endpoint, b: Endpoint) => a.created_at.localeCompare(b.created_at),
                render: (v: string) => <code style={{ fontSize: 12, whiteSpace: "nowrap" }}>{formatDateTime(v)}</code> },
              {
                title: "操作", width: 170,
                render: (_, r) => (
                  <Space size="small">
                    <Button size="small" icon={<EditOutlined />} onClick={() => openEdit(r)} title="编辑" />
                    <Button size="small" icon={<ApartmentOutlined />} onClick={() => setSchemaEndpoint(r)} title="Schema" />
                    <Popconfirm title="确定删除？" onConfirm={() => handleDelete(r.id)}>
                      <Button danger size="small" icon={<DeleteOutlined />} />
                    </Popconfirm>
                  </Space>
                ),
              },
            ]}
          />
        </div>
      )}

      {/* Edit Modal */}
      <Modal title="编辑接口" open={editOpen} onOk={handleEditSave}
        onCancel={() => setEditOpen(false)} okText="保存" cancelText="取消" destroyOnClose width={640}>
        <Space direction="vertical" size="middle" style={{ width: "100%" }}>
          <div style={{ display: "flex", gap: 12 }}>
            <Select value={editForm.method} onChange={(v) => setEditForm({ ...editForm, method: v })} style={{ width: 110 }}
              options={METHODS.map((m) => ({ value: m, label: m }))} />
            <Input allowClear placeholder="路径" value={editForm.path}
              onChange={(e) => setEditForm({ ...editForm, path: e.target.value })} style={{ flex: 1 }} />
          </div>
          <Input allowClear placeholder="摘要" value={editForm.summary}
            onChange={(e) => setEditForm({ ...editForm, summary: e.target.value })} />
          <Input.TextArea allowClear placeholder="描述" value={editForm.description}
            onChange={(e) => setEditForm({ ...editForm, description: e.target.value })} rows={3} />
        </Space>
      </Modal>

      {schemaEndpoint && (
        <EndpointSchemaEditModal endpoint={schemaEndpoint} open={!!schemaEndpoint}
          onClose={() => setSchemaEndpoint(null)} onSaved={load} />
      )}
    </div>
  );
}
