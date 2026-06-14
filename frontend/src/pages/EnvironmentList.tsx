import { useEffect, useState } from "react";
import { useParams } from "react-router-dom";
import { Table, Button, Input, Select, Space, Popconfirm, message, Card } from "antd";
import { PlusOutlined, DeleteOutlined } from "@ant-design/icons";
import { listEnvironments, createEnvironment, deleteEnvironment } from "../api/environments";
import type { Environment } from "../types/models";
import { StatusBadge, Loading, ErrorBlock, Empty } from "../components";
import { authTypeLabel } from "../utils/labels";

export function EnvironmentList() {
  const { projectId } = useParams<{ projectId: string }>();
  const pid = Number(projectId);
  const [data, setData] = useState<Environment[] | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [form, setForm] = useState({ name: "", base_url: "", auth_type: "none" });

  const load = () => {
    listEnvironments(pid).then(setData).catch((e) => setError(e.message));
  };
  useEffect(load, [pid]);

  const handleCreate = async () => {
    if (!form.name || !form.base_url) return;
    await createEnvironment(pid, form);
    setForm({ name: "", base_url: "", auth_type: "none" });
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
        <h1 style={{ fontSize: 24, fontWeight: 700, color: "#2e1065", margin: "0 0 8px" }}>测试环境</h1>
        <p style={{ color: "#7c3aed", margin: 0 }}>配置被测系统的基础地址和认证方式。敏感认证内容由后端脱敏保存和展示。</p>
      </div>

      <Card
        title="新增环境"
        style={{ marginBottom: 20, borderRadius: 14, boxShadow: "0 4px 20px rgba(124, 58, 237, 0.08)" }}
      >
        <Space wrap>
          <Input placeholder="环境名称" value={form.name} onChange={(e) => setForm({ ...form, name: e.target.value })} style={{ width: 160 }} />
          <Input placeholder="http://localhost:8000" value={form.base_url} onChange={(e) => setForm({ ...form, base_url: e.target.value })} style={{ width: 260 }} />
          <Select value={form.auth_type} onChange={(v) => setForm({ ...form, auth_type: v })} style={{ width: 160 }} options={[
            { value: "none", label: "无认证" },
            { value: "bearer_token", label: "Bearer Token" },
            { value: "api_key_header", label: "API Key" },
            { value: "basic_auth", label: "Basic Auth" },
          ]} />
          <Button type="primary" icon={<PlusOutlined />} onClick={handleCreate}>创建环境</Button>
        </Space>
      </Card>

      {data.length === 0 ? <Empty message="暂无测试环境" /> : (
        <div style={{ background: "#fff", borderRadius: 14, boxShadow: "0 4px 20px rgba(124, 58, 237, 0.08)" }}>
          <Table<Environment>
            dataSource={data}
            rowKey="id"
            pagination={false}
            columns={[
              { title: "名称", dataIndex: "name", width: 160 },
              { title: "Base URL", dataIndex: "base_url", render: (v: string) => <code>{v}</code> },
              { title: "认证", dataIndex: "auth_type", width: 120, render: (v: string) => authTypeLabel(v) },
              { title: "默认", width: 80, render: (_, r) => r.is_default ? <StatusBadge status="passed" /> : <span className="muted">否</span> },
              {
                title: "操作", width: 80,
                render: (_, r) => (
                  <Popconfirm title="确定删除？" onConfirm={() => handleDelete(r.id)}>
                    <Button danger size="small" icon={<DeleteOutlined />} />
                  </Popconfirm>
                ),
              },
            ]}
          />
        </div>
      )}
    </div>
  );
}
