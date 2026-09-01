import { useEffect, useState } from "react";
import { useParams } from "react-router-dom";
import { Collapse, Table, Button, Input, Select, Space, Popconfirm, Modal, Switch, message, Tooltip } from "antd";
import { PlusOutlined, DeleteOutlined, EditOutlined } from "@ant-design/icons";
import { listEnvironments, createEnvironment, updateEnvironment, deleteEnvironment, setDefaultEnvironment } from "../api/environments";
import type { Environment } from "../types/models";
import { Loading, ErrorBlock, Empty } from "../components";
import { authTypeLabel, formatDateTime } from "../utils/labels";

type AuthType = "none" | "bearer_token" | "api_key_header" | "cookie" | "basic_auth";

interface EnvForm {
  name: string;
  base_url: string;
  auth_type: AuthType;
  token: string;
  api_key: string;
  username: string;
  password: string;
  cookie: string;
  variables_text: string;
}

const emptyAuth = { token: "", api_key: "", username: "", password: "", cookie: "" };
const emptyForm: EnvForm = { name: "", base_url: "", auth_type: "none", variables_text: "{}", ...emptyAuth };

const authOptions = [
  { value: "none", label: "无认证", hint: "请求不附加凭据，适用于受控内网、IP 白名单或公开接口。" },
  { value: "bearer_token", label: "Bearer Token", hint: "在 Authorization 请求头携带短期访问令牌，适合现代登录或服务令牌。" },
  { value: "api_key_header", label: "API Key", hint: "在固定请求头携带服务密钥，适合系统间调用；需按公司密钥策略轮换。" },
  { value: "basic_auth", label: "Basic Auth", hint: "每次请求携带用户名和密码，只建议用于 HTTPS 下的兼容系统。" },
  { value: "cookie", label: "Cookie", hint: "携带浏览器会话 Cookie，适合需复用门户登录态的可视化流程。" },
];

function authHint(authType: AuthType): string {
  return authOptions.find((item) => item.value === authType)?.hint ?? "";
}

function buildAuthConfig(f: EnvForm): Record<string, string> {
  switch (f.auth_type) {
    case "bearer_token": return { token: f.token };
    case "api_key_header": return { header_name: "X-API-Key", api_key: f.api_key };
    case "basic_auth": return { username: f.username, password: f.password };
    case "cookie": return { cookie: f.cookie };
    default: return {};
  }
}

function validateAuth(f: EnvForm): boolean {
  if (f.auth_type === "bearer_token" && f.token.trim().length < 8) { message.warning("Token 长度不足，建议至少 8 个字符"); return false; }
  if (f.auth_type === "api_key_header" && f.api_key.trim().length < 8) { message.warning("API Key 长度不足，建议至少 8 个字符"); return false; }
  if (f.auth_type === "basic_auth") {
    if (!f.username.trim()) { message.warning("请输入用户名"); return false; }
    if (f.password.trim().length < 4) { message.warning("密码长度不足"); return false; }
  }
  return true;
}

function parseVariables(text: string): Record<string, string> | null {
  try {
    const parsed: unknown = JSON.parse(text || "{}");
    if (!parsed || typeof parsed !== "object" || Array.isArray(parsed)) throw new Error("必须是对象");
    return Object.fromEntries(Object.entries(parsed).map(([key, value]) => [key, String(value)]));
  } catch (error) {
    message.warning(`环境变量格式错误：${error instanceof Error ? error.message : "必须是 JSON 对象"}`);
    return null;
  }
}

function AuthFields({ form, onChange }: { form: EnvForm; onChange: (f: EnvForm) => void }) {
  return (
    <>
      {form.auth_type === "bearer_token" && (
        <Input allowClear placeholder="Token 值" value={form.token}
          onChange={(e) => onChange({ ...form, token: e.target.value })} style={{ width: 220 }} />
      )}
      {form.auth_type === "api_key_header" && (
        <Input allowClear placeholder="API Key 值（请求头 X-API-Key）" value={form.api_key}
          onChange={(e) => onChange({ ...form, api_key: e.target.value })} style={{ width: 240 }} />
      )}
      {form.auth_type === "basic_auth" && (
        <>
          <Input allowClear placeholder="用户名" value={form.username}
            onChange={(e) => onChange({ ...form, username: e.target.value })} style={{ width: 130 }} />
          <Input.Password allowClear placeholder="密码" value={form.password}
            onChange={(e) => onChange({ ...form, password: e.target.value })} style={{ width: 150 }} />
        </>
      )}
      {form.auth_type === "cookie" && (
        <Input allowClear placeholder="Cookie 字符串" value={form.cookie}
          onChange={(e) => onChange({ ...form, cookie: e.target.value })} style={{ width: 300 }} />
      )}
    </>
  );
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

  const [form, setForm] = useState<EnvForm>({ ...emptyForm });
  const [isDefault, setIsDefault] = useState(false);

  const [editOpen, setEditOpen] = useState(false);
  const [editing, setEditing] = useState<Environment | null>(null);
  const [editForm, setEditForm] = useState<EnvForm>({ ...emptyForm });
  const [confirmOpen, setConfirmOpen] = useState(false);

  const load = () => {
    listEnvironments(pid).then(setData).catch((e) => setError(e.message));
  };
  useEffect(load, [pid]);

  const handleCreate = async () => {
    if (!form.name.trim()) { message.warning("请输入环境名称"); return; }
    if (!form.base_url.trim()) { message.warning("请输入 Base URL"); return; }
    if (!validateAuth(form)) return;
    const variables = parseVariables(form.variables_text);
    if (variables === null) return;
    await createEnvironment(pid, {
      name: form.name.trim(), base_url: form.base_url.trim(),
      auth_type: form.auth_type, auth_config: buildAuthConfig(form),
      variables,
      is_default: isDefault,
    });
    setForm({ ...emptyForm }); setIsDefault(false);
    message.success("环境已创建"); load();
  };

  const handleSetDefault = async (env: Environment) => {
    if (env.is_default) return;
    await setDefaultEnvironment(env.id);
    message.success(`已将 ${env.name} 设为默认环境`);
    load();
  };

  const openEdit = (env: Environment) => {
    setEditing(env);
    setEditForm({
      name: env.name, base_url: env.base_url, auth_type: env.auth_type as AuthType,
      variables_text: JSON.stringify(env.variables ?? {}, null, 2),
      ...emptyAuth,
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
    if (!validateAuth(editForm)) return;
    const variables = parseVariables(editForm.variables_text);
    if (variables === null) return;
    await updateEnvironment(editing.id, {
      name: editForm.name.trim(), base_url: editForm.base_url.trim(),
      auth_type: editForm.auth_type, auth_config: buildAuthConfig(editForm),
      variables,
    });
    message.success("环境已更新");
    setConfirmOpen(false); setEditing(null);
    load();
  };

  const handleDelete = async (id: number) => {
    const result = await deleteEnvironment(id);
    if (result?.new_default) {
      message.info(`已删除，${result.new_default} 已自动设为默认环境`, 3);
    } else {
      message.success("环境已删除");
    }
    load();
  };

  if (error) return <ErrorBlock message={error} onRetry={load} />;
  if (!data) return <Loading />;

  return (
    <div>
      <div style={{ marginBottom: 24 }}>
        <h1 className="page-title">测试环境</h1>
      </div>

      <div className="soft-toolbar" style={{ marginBottom: 20 }}>
        <Space wrap>
          <Input allowClear placeholder="环境名称" value={form.name}
            onChange={(e) => setForm({ ...form, name: e.target.value })}
            onPressEnter={handleCreate} style={{ width: 130 }} />
          <Input allowClear placeholder="Base URL" value={form.base_url}
            onChange={(e) => setForm({ ...form, base_url: e.target.value })}
            onPressEnter={handleCreate} style={{ width: 230 }} />
          <Select value={form.auth_type} onChange={(auth_type: AuthType) => setForm({ ...form, auth_type, variables_text: auth_type === "none" ? "{}" : form.variables_text })} style={{ width: 150 }} options={authOptions.map(({ value, label }) => ({ value, label }))} />
          <AuthFields form={form} onChange={setForm} />
          <Space>
            <Switch checked={isDefault} onChange={setIsDefault} />
            <span style={{ fontSize: 13, color: "#6D6780" }}>设为默认</span>
          </Space>
          <Button type="primary" icon={<PlusOutlined />} onClick={handleCreate}>创建</Button>
        </Space>
        <div className="field-help" style={{ marginTop: 10 }}>{authHint(form.auth_type)}</div>
        {form.auth_type !== "none" && <Collapse size="small" ghost style={{ marginTop: 8 }} items={[{
          key: "variables",
          label: "扩展变量",
          children: <Input.TextArea value={form.variables_text} onChange={(e) => setForm({ ...form, variables_text: e.target.value })} autoSize={{ minRows: 2, maxRows: 5 }} placeholder='JSON，例如 {"tenant":"test"}' />,
        }]} />}
      </div>

      <Modal title="编辑环境" open={editOpen} onOk={handleEditSave}
        onCancel={() => setEditOpen(false)} okText="下一步" cancelText="取消" destroyOnClose>
        <Space direction="vertical" size="middle" style={{ width: "100%" }}>
          <Input allowClear placeholder="环境名称" value={editForm.name}
            onChange={(e) => setEditForm({ ...editForm, name: e.target.value })} />
          <Input allowClear placeholder="Base URL" value={editForm.base_url}
            onChange={(e) => setEditForm({ ...editForm, base_url: e.target.value })} />
          <Select value={editForm.auth_type} onChange={(auth_type: AuthType) => setEditForm({ ...editForm, auth_type })}
            style={{ width: "100%" }}
            options={authOptions.map(({ value, label }) => ({ value, label }))} />
          <span className="field-help">{authHint(editForm.auth_type)}</span>
          <Space wrap><AuthFields form={editForm} onChange={setEditForm} /></Space>
          {editForm.auth_type !== "none" && <Input.TextArea value={editForm.variables_text}
            onChange={(e) => setEditForm({ ...editForm, variables_text: e.target.value })}
            autoSize={{ minRows: 3, maxRows: 6 }} placeholder='扩展变量 JSON，例如 {"tenant":"test"}' />}
        </Space>
      </Modal>

      <Modal title="确认修改" open={confirmOpen} onOk={doEditSave}
        onCancel={() => setConfirmOpen(false)} okText="确认保存" cancelText="取消">
        <p>确定要更新环境 <strong>{editing?.name}</strong> 的配置吗？</p>
        <p className="page-subtitle">认证凭据修改后立即生效，旧凭据将被覆盖。</p>
      </Modal>

      {data.length === 0 ? <Empty message="暂无测试环境" /> : (
        <div className="soft-card" style={{ padding: 0 }}>
          <Table<Environment> dataSource={data} rowKey="id"
            pagination={{
              defaultPageSize: 5,
              pageSizeOptions: [5, 10, 15],
              showSizeChanger: true,
              showTotal: (t) => `共 ${t} 个环境`,
              style: { textAlign: "center" },
            }}
            columns={[
              { title: "名称", dataIndex: "name", width: 120, sorter: (a: Environment, b: Environment) => a.name.localeCompare(b.name, undefined, { numeric: true }) },
              { title: "Base URL", dataIndex: "base_url", width: 220, sorter: (a: Environment, b: Environment) => a.base_url.localeCompare(b.base_url),
                render: (v: string) => <code style={{ fontSize: 12 }}>{v}</code> },
              { title: "认证", dataIndex: "auth_type", width: 110, sorter: (a: Environment, b: Environment) => a.auth_type.localeCompare(b.auth_type),
                render: (v: string) => authTypeLabel(v) },
              { title: "凭据", width: 180, render: (_, r) => <MaskedAuthCell env={r} /> },
              { title: "变量", width: 100, render: (_, r) => Object.keys(r.variables ?? {}).length || "—" },
              { title: "创建时间", dataIndex: "created_at", width: 160, sorter: (a: Environment, b: Environment) => a.created_at.localeCompare(b.created_at),
                render: (v: string) => <code style={{ fontSize: 12 }}>{formatDateTime(v)}</code> },
              { title: "默认", width: 80, render: (_, r) => (
                <Switch size="small" checked={r.is_default} disabled={r.is_default}
                  onChange={() => handleSetDefault(r)} />
              )},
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
