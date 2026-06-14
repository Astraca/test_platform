import { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { Table, Button, Input, Space, Popconfirm, message } from "antd";
import { PlusOutlined, DeleteOutlined } from "@ant-design/icons";
import { listProjects, createProject, deleteProject } from "../api/projects";
import type { Project } from "../types/models";
import { Loading, ErrorBlock } from "../components";
import { formatDate } from "../utils/labels";

export function ProjectList() {
  const [data, setData] = useState<Project[] | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [name, setName] = useState("");

  const load = () => {
    listProjects().then(setData).catch((e) => setError(e.message));
  };
  useEffect(load, []);

  const handleCreate = async () => {
    if (!name.trim()) return;
    await createProject({ name: name.trim(), project_type: "generic_api" });
    setName("");
    message.success("项目已创建");
    load();
  };

  const handleDelete = async (id: number) => {
    await deleteProject(id);
    message.success("项目已删除");
    load();
  };

  if (error) return <ErrorBlock message={error} onRetry={load} />;
  if (!data) return <Loading />;

  return (
    <div>
      <div style={{ marginBottom: 24 }}>
        <h1 className="page-title">项目列表</h1>
        <p className="page-subtitle">管理被测系统项目，每个项目对应一个被测系统。</p>
      </div>

      <div className="soft-toolbar" style={{ marginBottom: 20 }}>
        <Space>
          <Input placeholder="输入项目名称" value={name}
            onChange={(e) => setName(e.target.value)} onPressEnter={handleCreate}
            style={{ width: 260 }} />
          <Button type="primary" icon={<PlusOutlined />} onClick={handleCreate}>创建项目</Button>
        </Space>
      </div>

      <div className="soft-card" style={{ padding: 0 }}>
        <Table<Project> dataSource={data} rowKey="id" pagination={false}
          columns={[
            { title: "ID", dataIndex: "id", width: 64 },
            { title: "名称", dataIndex: "name", render: (v, r) =>
              <Link to={`/projects/${r.id}`} style={{ fontWeight: 600, color: "#6F5ED6" }}>{v}</Link> },
            { title: "类型", dataIndex: "project_type", width: 140 },
            { title: "创建时间", dataIndex: "created_at", width: 180, render: (v: string) => formatDate(v) },
            { title: "操作", width: 100, render: (_, r) => (
              <Popconfirm title="确定删除此项目？" onConfirm={() => handleDelete(r.id)}>
                <Button danger size="small" icon={<DeleteOutlined />} />
              </Popconfirm>
            )},
          ]}
        />
      </div>
    </div>
  );
}
