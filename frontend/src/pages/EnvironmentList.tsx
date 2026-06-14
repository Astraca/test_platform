import { useEffect, useState } from "react";
import { useParams } from "react-router-dom";
import { Table, Button, Input, Select, Space, Popconfirm, message } from "antd";
import { PlusOutlined, DeleteOutlined } from "@ant-design/icons";
import { listEnvironments, createEnvironment, deleteEnvironment } from "../api/environments";
import type { Environment } from "../types/models";
import { StatusBadge, Loading, ErrorBlock, Empty } from "../components";
import { authTypeLabel } from "../utils/labels";

type AuthType = "none" | "bearer_token" | "api_key_header" | "cookie" | "basic_auth";

export function EnvironmentList() {
  const { projectId } = useParams<{ projectId: string }>();
  const pid = Number(projectId);
  const [data, setData] = useState<Environment[] | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [form, setForm] = useState({
    name: "", base_url: "", auth_type: "none" as AuthType,
    token: "", header_name: "X-API-Key", api_key: "",
    username: "", password: "", cookie: "",
  });

  const load = () => {
    listEnvironments(pid).then(setData).catch((e) => setError(e.message));
  };
  useEffect(load, [pid]);

  const buildAuthConfig = (): Record<string, string> => {
    switch (form.auth_type) {
      case "bearer_token": return { token: form.token };
      case "api_key_header": return { header_name: form.header_name, api_key: form.api_key };
      case "basic_auth": return { username: form.username, password: form.password };
      case "cookie": return { cookie: form.cookie };
      default: return {};
    }
  };

  const handleCreate = async () => {
    if (!form.name.trim()) { message.warning("请输入环境名称"); return; }
    if (!form.base_url.trim()) { message.warning("请输入 Base URL"); return; }
    if (form.auth_type === "bearer_token" && !form.token.trim()) { message.warning("请输入 Token"); return; }
    if (form.auth_type === "api_key_header" && !form.api_key.trim()) { message.warning("请输入 API Key"); return; }
    if (form.auth_type === "basic_auth" && (!form.username.trim() || !form.password.trim())) { message.warning("请输入用户名和密码"); return; }
    await createEnvironment(pid, {
      name: form.name.trim(),
      base_url: form.base_url.trim(),
      auth_type: form.auth_type,
      auth_config: buildAuthConfig(),
    });
    setForm({
      name: "", base_url: "", auth_type: "none",
      token: "", header_name: "X-API-Key", api_key: "",
      username: "", password: "", cookie: "",
    });
    message.success("环境已创建");
    load();
  };

  const handleDelete = async (id: number) => {
    await deleteEnvironment(id);
    message.success("环境已删除");
    load();
  };

  if (error) return <ErrorBlock message={error} onRetry={load} />;
  if (!data) return <Loading />;

  return (
    <div>
      <div style={{ marginBottom: 24 }}>
        <h1 className="page-title">测试环境</h1>
        <p className="page-subtitle">配置被测系统的基础地址和认证方式。认证凭据加密存储在服务端，列表展示为脱敏值。</p>
      </div>

      <div className="soft-toolbar" style={{ marginBottom: 20 }}>
        <Space wrap>
          <Input placeholder="环境名称" value={form.name}
            onChange={(e) => setForm({ ...form, name: e.target.value })}
            onPressEnter={handleCreate} style={{ width: 140 }} />
          <Input placeholder="Base URL，例如 http://localhost:8000" value={form.base_url}
            onChange={(e) => setForm({ ...form, base_url: e.target.value })}
            onPressEnter={handleCreate} style={{ width: 260 }} />
          <Select value={form.auth_type} onChange={(v) => setForm({ ...form, auth_type: v })} style={{ width: 140 }}
            options={[
              { value: "none", label: "无认证" },
              { value: "bearer_token", label: "Bearer Token" },
              { value: "api_key_header", label: "API Key 请求头" },
              { value: "basic_auth", label: "Basic Auth" },
              { value: "cookie", label: "Cookie" },
            ]} />

          {form.auth_type === "bearer_token" && (
            <Input placeholder="Token 值" value={form.token}
              onChange={(e) => setForm({ ...form, token: e.target.value })}
              onPressEnter={handleCreate} style={{ width: 220 }} />
          )}
          {form.auth_type === "api_key_header" && (
            <>
              <Input placeholder="请求头名称" value={form.header_name}
                onChange={(e) => setForm({ ...form, header_name: e.target.value })}
                style={{ width: 140 }} />
              <Input placeholder="API Key 值" value={form.api_key}
                onChange={(e) => setForm({ ...form, api_key: e.target.value })}
                onPressEnter={handleCreate} style={{ width: 200 }} />
            </>
          )}
          {form.auth_type === "basic_auth" && (
            <>
              <Input placeholder="用户名" value={form.username}
                onChange={(e) => setForm({ ...form, username: e.target.value })}
                style={{ width: 140 }} />
              <Input.Password placeholder="密码" value={form.password}
                onChange={(e) => setForm({ ...form, password: e.target.value })}
                onPressEnter={handleCreate} style={{ width: 160 }} />
            </>
          )}
          {form.auth_type === "cookie" && (
            <Input placeholder="Cookie 字符串" value={form.cookie}
              onChange={(e) => setForm({ ...form, cookie: e.target.value })}
              onPressEnter={handleCreate} style={{ width: 300 }} />
          )}

          <Button type="primary" icon={<PlusOutlined />} onClick={handleCreate}>创建环境</Button>
        </Space>
      </div>

      {data.length === 0 ? <Empty message="暂无测试环境" /> : (
        <div className="soft-card" style={{ padding: 0 }}>
          <Table<Environment> dataSource={data} rowKey="id" pagination={false}
            columns={[
              { title: "名称", dataIndex: "name", width: 140 },
              { title: "Base URL", dataIndex: "base_url", render: (v: string) => <code>{v}</code> },
              { title: "认证", dataIndex: "auth_type", width: 140, render: (v: string) => authTypeLabel(v) },
              { title: "默认", width: 60, render: (_, r) => r.is_default ? <StatusBadge status="passed" /> : <span className="muted">否</span> },
              { title: "操作", width: 80, render: (_, r) => (
                <Popconfirm title="确定删除？" onConfirm={() => handleDelete(r.id)}>
                  <Button danger size="small" icon={<DeleteOutlined />} />
                </Popconfirm>
              )},
            ]}
          />
        </div>
      )}
    </div>
  );
}
