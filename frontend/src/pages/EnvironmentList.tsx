import { useEffect, useState } from "react";
import { useParams } from "react-router-dom";
import { Table, Button, Input, Select, Space, Popconfirm, Modal, Tag, message, Tooltip } from "antd";
import { PlusOutlined, DeleteOutlined, EditOutlined } from "@ant-design/icons";
import { listEnvironments, createEnvironment, updateEnvironment, deleteEnvironment } from "../api/environments";
import type { Environment } from "../types/models";
import { Loading, ErrorBlock, Empty } from "../components";
import { authTypeLabel } from "../utils/labels";

type AuthType = "none" | "bearer_token" | "api_key_header" | "cookie" | "basic_auth";

interface AuthForm {
  token: string;
  api_key: string;
  username: string;
  password: string;
  cookie: string;
}

const emptyAuth: AuthForm = { token: "", api_key: "", username: "", password: "", cookie: "" };

function buildAuthConfig(auth: AuthForm, authType: AuthType): Record<string, string> {
  switch (authType) {
    case "bearer_token": return { token: auth.token };
    case "api_key_header": return { header_name: "X-API-Key", api_key: auth.api_key };
    case "basic_auth": return { username: auth.username, password: auth.password };
    case "cookie": return { cookie: auth.cookie };
    default: return {};
  }
}

function truncate(v: string, max = 18) {
  if (!v) return "—";
  return v.length > max ? v.slice(0, max) + "…" : v;
}

function MaskedAuthCell({ env }: { env: Environment }) {
  const cfg = env.auth_config_masked || {};
  const entries = Object.entries(cfg);
  if (entries.length === 0) return <span className="muted">—</span>;
  const text = entries.map(([k, v]) => `${k}: ${truncate(String(v))}`).join("，");
  return (
    <Tooltip title={entries.map(([k, v]) => `${k}: ${v}`).join("\n")}>
      <span style={{ fontSize: 12, fontFamily: "var(--font)", color: "#6F5ED6", cursor: "default" }}>
        {truncate(text, 28)}
      </span>
    </Tooltip>
  );
}

export function EnvironmentList() {
  const { projectId } = useParams<{ projectId: string }>();
  const pid = Number(projectId);
  const [data, setData] = useState<Environment[] | null>(null);
  const [error, setError] = useState<string | null>(null);

  // create form
  const [form, setForm] = useState({ name: "", base_url: "", auth_type: "none" as AuthType, ...emptyAuth });

  // edit modal
  const [editOpen, setEditOpen] = useState(false);
  const [editing, setEditing] = useState<Environment | null>(null);
  const [editForm, setEditForm] = useState({ name: "", base_url: "", auth_type: "none" as AuthType, ...emptyAuth });
  const [confirmOpen, setConfirmOpen] = useState(false);

  const load = () => {
    listEnvironments(pid).then(setData).catch((e) => setError(e.message));
  };
  useEffect(load, [pid]);

  // ── create ──

  const validateAuth = (auth: AuthForm, authType: AuthType): boolean => {
    if (authType === "bearer_token" && auth.token.trim().length < 8) {
      message.warning("Token 长度不足，建议至少 8 个字符"); return false;
    }
    if (authType === "api_key_header" && auth.api_key.trim().length < 8) {
      message.warning("API Key 长度不足，建议至少 8 个字符"); return false;
    }
    if (authType === "basic_auth") {
      if (!auth.username.trim()) { message.warning("请输入用户名"); return false; }
      if (auth.password.trim().length < 4) { message.warning("密码长度不足"); return false; }
    }
    return true;
  };

  const handleCreate = async () => {
    if (!form.name.trim()) { message.warning("请输入环境名称"); return; }
    if (!form.base_url.trim()) { message.warning("请输入 Base URL"); return; }
    if (!validateAuth(form, form.auth_type)) return;
    await createEnvironment(pid, {
      name: form.name.trim(), base_url: form.base_url.trim(),
      auth_type: form.auth_type, auth_config: buildAuthConfig(form, form.auth_type),
    });
    setForm({ name: "", base_url: "", auth_type: "none", ...emptyAuth });
    message.success("环境已创建"); load();
  };

  // ── edit ──

  const openEdit = (env: Environment) => {
    setEditing(env);
    setEditForm({
      name: env.name, base_url: env.base_url, auth_type: env.auth_type as AuthType,
      token: "", api_key: "", username: "", password: "", cookie: "",
    });
    setEditOpen(true);
  };

  const handleEditSave = () => {
    if (!editing) return;
    setEditOpen(false);
    setConfirmOpen(true);
  };

  const doEditSave = async () => {
    if (!editing) return;
    if (!editForm.name.trim()) { message.warning("名称不能为空"); return; }
    if (!editForm.base_url.trim()) { message.warning("Base URL 不能为空"); return; }
    if (!validateAuth(editForm, editForm.auth_type)) return;
    await updateEnvironment(editing.id, {
      name: editForm.name.trim(),
      base_url: editForm.base_url.trim(),
      auth_type: editForm.auth_type,
      auth_config: buildAuthConfig(editForm, editForm.auth_type),
    });
    message.success("环境已更新");
    setConfirmOpen(false);
    setEditing(null);
    load();
  };

  // ── delete ──

  const handleDelete = async (id: number) => {
    await deleteEnvironment(id);
    message.success("环境已删除"); load();
  };

  // ── shared auth fields ──

  const authFields = (f: typeof form | typeof editForm, setF: (v: typeof f) => void) => (
    <>
      {f.auth_type === "bearer_token" && (
        <Input allowClear placeholder="Token 值" value={f.token}
          onChange={(e) => setF({ ...f, token: e.target.value })} style={{ width: 220 }} />
      )}
      {f.auth_type === "api_key_header" && (
        <Input allowClear placeholder="API Key 值（请求头 X-API-Key）" value={f.api_key}
          onChange={(e) => setF({ ...f, api_key: e.target.value })} style={{ width: 240 }} />
      )}
      {f.auth_type === "basic_auth" && (
        <>
          <Input allowClear placeholder="用户名" value={f.username}
            onChange={(e) => setF({ ...f, username: e.target.value })} style={{ width: 130 }} />
          <Input.Password allowClear placeholder="密码" value={f.password}
            onChange={(e) => setF({ ...f, password: e.target.value })} style={{ width: 150 }} />
        </>
      )}
      {f.auth_type === "cookie" && (
        <Input allowClear placeholder="Cookie 字符串" value={f.cookie}
          onChange={(e) => setF({ ...f, cookie: e.target.value })} style={{ width: 300 }} />
      )}
    </>
  );

  // ── render ──

  if (error) return <ErrorBlock message={error} onRetry={load} />;
  if (!data) return <Loading />;

  return (
    <div>
      <div style={{ marginBottom: 24 }}>
        <h1 className="page-title">测试环境</h1>
        <p className="page-subtitle">配置被测系统的基础地址和认证方式。认证凭据加密存储，列表展示为脱敏值，鼠标悬停可查看完整内容。</p>
      </div>

      {/* create toolbar */}
      <div className="soft-toolbar" style={{ marginBottom: 20 }}>
        <Space wrap>
          <Input allowClear placeholder="环境名称" value={form.name}
            onChange={(e) => setForm({ ...form, name: e.target.value })}
            onPressEnter={handleCreate} style={{ width: 130 }} />
          <Input allowClear placeholder="Base URL" value={form.base_url}
            onChange={(e) => setForm({ ...form, base_url: e.target.value })}
            onPressEnter={handleCreate} style={{ width: 230 }} />
          <Select value={form.auth_type} onChange={(v) => setForm({ ...form, auth_type: v })} style={{ width: 130 }}
            options={[
              { value: "none", label: "无认证" }, { value: "bearer_token", label: "Bearer Token" },
              { value: "api_key_header", label: "API Key" }, { value: "basic_auth", label: "Basic Auth" },
              { value: "cookie", label: "Cookie" },
            ]} />
          {authFields(form, setForm)}
          <Button type="primary" icon={<PlusOutlined />} onClick={handleCreate}>创建</Button>
        </Space>
      </div>

      {/* edit modal */}
      <Modal title="编辑环境" open={editOpen} onOk={handleEditSave}
        onCancel={() => setEditOpen(false)} okText="下一步" cancelText="取消" destroyOnClose>
        <Space direction="vertical" size="middle" style={{ width: "100%" }}>
          <Input allowClear placeholder="环境名称" value={editForm.name}
            onChange={(e) => setEditForm({ ...editForm, name: e.target.value })} />
          <Input allowClear placeholder="Base URL" value={editForm.base_url}
            onChange={(e) => setEditForm({ ...editForm, base_url: e.target.value })} />
          <Select value={editForm.auth_type} onChange={(v) => setEditForm({ ...editForm, auth_type: v })}
            style={{ width: "100%" }}
            options={[
              { value: "none", label: "无认证" }, { value: "bearer_token", label: "Bearer Token" },
              { value: "api_key_header", label: "API Key" }, { value: "basic_auth", label: "Basic Auth" },
              { value: "cookie", label: "Cookie" },
            ]} />
          <Space wrap>{authFields(editForm, setEditForm as (v: typeof editForm) => void)}</Space>
        </Space>
      </Modal>

      {/* confirm dialog */}
      <Modal title="确认修改" open={confirmOpen} onOk={doEditSave}
        onCancel={() => setConfirmOpen(false)} okText="确认保存" cancelText="取消">
        <p>确定要更新环境 <strong>{editing?.name}</strong> 的配置吗？</p>
        <p className="page-subtitle">认证凭据修改后立即生效，旧凭据将被覆盖。</p>
      </Modal>

      {/* table */}
      {data.length === 0 ? <Empty message="暂无测试环境" /> : (
        <div className="soft-card" style={{ padding: 0 }}>
          <Table<Environment> dataSource={data} rowKey="id" pagination={false}
            columns={[
              { title: "名称", dataIndex: "name", width: 120 },
              { title: "Base URL", dataIndex: "base_url", width: 200, render: (v: string) => <code style={{ fontSize: 12 }}>{v}</code> },
              { title: "认证", dataIndex: "auth_type", width: 110, render: (v: string) => authTypeLabel(v) },
              { title: "凭据", width: 180, render: (_, r) => <MaskedAuthCell env={r} /> },
              { title: "默认", width: 60, render: (_, r) =>
                r.is_default ? <Tag color="purple">默认</Tag> : <span className="muted">—</span>
              },
              { title: "操作", width: 120, render: (_, r) => (
                <Space size="small">
                  <Button size="small" icon={<EditOutlined />} onClick={() => openEdit(r)} />
                  <Popconfirm title="确定删除？" onConfirm={() => handleDelete(r.id)}>
                    <Button danger size="small" icon={<DeleteOutlined />} />
                  </Popconfirm>
                </Space>
              )},
            ]}
          />
        </div>
      )}
    </div>
  );
}
