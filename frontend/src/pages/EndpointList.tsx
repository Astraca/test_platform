import { useEffect, useState } from "react";
import { useParams } from "react-router-dom";
import { Table, Select, Button, Space, Modal, Input, Popconfirm, Upload, message } from "antd";
import { ImportOutlined, EditOutlined, DeleteOutlined, CheckCircleFilled, CloseCircleFilled, MinusCircleFilled, ApartmentOutlined, DownloadOutlined, UploadOutlined } from "@ant-design/icons";
import { listEndpoints, importApiSpec, updateEndpoint, deleteEndpoint } from "../api/endpoints";
import { EndpointSchemaEditModal } from "../components/EndpointSchemaEditModal";
import type { Endpoint } from "../types/models";
import { Loading, ErrorBlock, Empty } from "../components";
import { formatDateTime } from "../utils/labels";

const API_BASE = import.meta.env.VITE_API_BASE_URL ?? "http://localhost:8000";
const METHODS = ["GET", "POST", "PUT", "PATCH", "DELETE"];

const TEMPLATES = [
  { name: "openapi_template_basic.json", label: "基础模板 (JSON)", format: "json" },
  { name: "openapi_template_basic.yaml", label: "基础模板 (YAML)", format: "yaml" },
  { name: "openapi_template_research_analysis.json", label: "科研分析示例 (JSON)", format: "json" },
  { name: "openapi_template_research_analysis.yaml", label: "科研分析示例 (YAML)", format: "yaml" },
];

export function EndpointList() {
  const { projectId } = useParams<{ projectId: string }>();
  const pid = Number(projectId);
  const [data, setData] = useState<Endpoint[] | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [filter, setFilter] = useState({ method: "", tag: "", search: "" });
  const [importOpen, setImportOpen] = useState(false);
  const [specContent, setSpecContent] = useState("");

  // edit modal
  const [editOpen, setEditOpen] = useState(false);
  const [editing, setEditing] = useState<Endpoint | null>(null);
  const [schemaEndpoint, setSchemaEndpoint] = useState<Endpoint | null>(null);
  const [editForm, setEditForm] = useState({ method: "", path: "", summary: "", description: "" });

  const load = () => {
    const params: Record<string, string> = {};
    if (filter.method) params.method = filter.method;
    if (filter.tag) params.tag = filter.tag;
    if (filter.search) params.path = filter.search;
    listEndpoints(pid, params).then(setData).catch((e) => setError(e.message));
  };
  useEffect(load, [pid, filter]);

  const handleImport = async () => {
    if (!specContent.trim()) { message.warning("请粘贴 OpenAPI 内容"); return; }
    const isJson = specContent.trim().startsWith("{");
    await importApiSpec(pid, { name: "导入的接口文档", spec_type: isJson ? "openapi_json" : "openapi_yaml", raw_content: specContent });
    setSpecContent(""); setImportOpen(false);
    message.success("导入成功"); load();
  };

  // ── toggle enable ──

  const handleToggleEnable = async (ep: Endpoint, checked: boolean) => {
    await updateEndpoint(ep.id, { enabled: checked });
    if (checked) {
      message.success(`${ep.method} ${ep.path} 已启用`, 2);
    } else {
      message.error(`${ep.method} ${ep.path} 已禁用`, 2);
    }
    load();
  };

  const handleEnableAll = async (enable: boolean) => {
    if (!data) return;
    const targets = data.filter((ep) => ep.enabled !== enable);
    for (const ep of targets) {
      await updateEndpoint(ep.id, { enabled: enable });
    }
    if (enable) {
      message.success(`已启用 ${targets.length} 个接口`, 3);
    } else {
      message.error(`已禁用 ${targets.length} 个接口`, 3);
    }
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
    message.success("接口已更新");
    setEditOpen(false); setEditing(null); load();
  };

  // ── delete ──

  const handleDelete = async (id: number) => {
    await deleteEndpoint(id);
    message.success("接口已删除"); load();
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
        <Button type="primary" icon={<ImportOutlined />} onClick={() => setImportOpen(true)}>导入 OpenAPI</Button>
      </div>

      <Modal title="导入 OpenAPI 接口文档" open={importOpen}
        onCancel={() => setImportOpen(false)} footer={null} destroyOnClose width={700}>
        <div style={{ marginBottom: 16 }}>
          <div style={{ fontSize: 13, color: "#6D6780", marginBottom: 8 }}>
            动态模板（自动填入当前项目名称和默认环境地址）：
          </div>
          <Space wrap>
            <a href={`${API_BASE}/api/projects/${pid}/api-specs/template/json`} download>
              <Button size="small" type="primary" icon={<DownloadOutlined />}>JSON 模板</Button>
            </a>
            <a href={`${API_BASE}/api/projects/${pid}/api-specs/template/yaml`} download>
              <Button size="small" type="primary" icon={<DownloadOutlined />}>YAML 模板</Button>
            </a>
          </Space>
        </div>

        <div style={{ marginBottom: 16, borderTop: "1px solid #ebe7ff", paddingTop: 16 }}>
          <div style={{ fontSize: 13, color: "#6D6780", marginBottom: 8 }}>静态示例模板：</div>
          <Space wrap>
            {TEMPLATES.map((t) => (
              <a key={t.name} href={`${API_BASE}/api/api-specs/templates/${t.name}`} download>
                <Button size="small" icon={<DownloadOutlined />}>{t.label}</Button>
              </a>
            ))}
          </Space>
          <p style={{ fontSize: 12, color: "#9A94AD", marginTop: 8 }}>
            模板仅为示例，可替换为任意被测系统接口。
          </p>
        </div>
        <div style={{ borderTop: "1px solid #ebe7ff", paddingTop: 16 }}>
          <div style={{ fontSize: 13, color: "#6D6780", marginBottom: 8 }}>上传文件或粘贴内容：</div>
          <Space wrap style={{ marginBottom: 12 }}>
            <Upload accept=".json,.yaml,.yml" showUploadList={false}
              beforeUpload={(file) => {
                const reader = new FileReader();
                reader.onload = (e) => setSpecContent(e.target?.result as string || "");
                reader.readAsText(file);
                return false;
              }}>
              <Button icon={<UploadOutlined />}>选择文件</Button>
            </Upload>
            {specContent && <span style={{ fontSize: 12, color: "#6D6780" }}>已加载 {specContent.length.toLocaleString()} 字符</span>}
          </Space>
          <textarea rows={10} style={{ width: "100%", borderRadius: 12, border: "1px solid #ded8fa", padding: 12, fontFamily: "monospace", fontSize: 13, background: "#fafafa" }}
            value={specContent} onChange={(e) => setSpecContent(e.target.value)}
            placeholder="或直接粘贴 OpenAPI JSON / YAML 内容…" />
          <div style={{ marginTop: 12, display: "flex", gap: 8 }}>
            <Button type="primary" onClick={handleImport}>导入</Button>
            {specContent && <Button onClick={() => setSpecContent("")}>清空</Button>}
          </div>
        </div>
      </Modal>

      <Space style={{ marginBottom: 16 }}>
        <Select placeholder="全部方法" allowClear style={{ width: 130 }} value={filter.method || undefined}
          onChange={(v) => setFilter({ ...filter, method: v || "" })} options={METHODS.map((m) => ({ value: m, label: m }))} />
        <Input allowClear placeholder="搜索路径…" value={filter.search}
          onChange={(e) => setFilter({ ...filter, search: e.target.value })}
          style={{ width: 240 }} />
      </Space>

      {data.length === 0 ? <Empty message="暂无接口，请导入 OpenAPI 文档" /> : (
        <div className="soft-card" style={{ padding: 0 }}>
          <Table<Endpoint> dataSource={data} rowKey="id"
            pagination={{ defaultPageSize: 5, pageSizeOptions: [5, 10, 15], showSizeChanger: true }}
            columns={[
              {
                title: (() => {
                  const allOn = data.every((ep) => ep.enabled);
                  const allOff = data.every((ep) => !ep.enabled);
                  if (allOn) {
                    return <CheckCircleFilled style={{ color: "#5BB98C", fontSize: 19, cursor: "pointer" }}
                      onClick={() => handleEnableAll(false)} title="全部禁用" />;
                  }
                  if (allOff) {
                    return <CloseCircleFilled style={{ color: "#E76F7A", fontSize: 19, cursor: "pointer" }}
                      onClick={() => handleEnableAll(true)} title="全部启用" />;
                  }
                  return <MinusCircleFilled style={{ color: "#9A94AD", fontSize: 19, cursor: "pointer" }}
                    onClick={() => handleEnableAll(true)} title="全部启用" />;
                })(),
                width: 60,
                render: (_, r) => (
                  <span onClick={() => handleToggleEnable(r, !r.enabled)} style={{ cursor: "pointer", fontSize: 18 }}>
                    {r.enabled
                      ? <CheckCircleFilled style={{ color: "#5BB98C" }} />
                      : <CloseCircleFilled style={{ color: "#E76F7A" }} />
                    }
                  </span>
                ),
              },
              { title: "方法", dataIndex: "method", width: 70, sorter: (a: Endpoint, b: Endpoint) => a.method.localeCompare(b.method),
                render: (v: string) => <code style={{ color: "#6F5ED6", fontWeight: 600 }}>{v}</code> },
              { title: "路径", dataIndex: "path", sorter: (a: Endpoint, b: Endpoint) => a.path.localeCompare(b.path),
                render: (v: string) => <code>{v}</code> },
              { title: "摘要", dataIndex: "summary", width: 200, render: (v: string | null) => v || "-" },
              { title: "标签", dataIndex: "tags", width: 140, render: (v: string[]) => (v || []).join(", ") || "-" },
              { title: "创建时间", dataIndex: "created_at", width: 150, sorter: (a: Endpoint, b: Endpoint) => a.created_at.localeCompare(b.created_at),
                render: (v: string) => <code style={{ fontSize: 12 }}>{formatDateTime(v)}</code> },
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

      {/* edit modal */}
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
        <EndpointSchemaEditModal
          endpoint={schemaEndpoint}
          open={!!schemaEndpoint}
          onClose={() => setSchemaEndpoint(null)}
          onSaved={load}
        />
      )}
    </div>
  );
}
