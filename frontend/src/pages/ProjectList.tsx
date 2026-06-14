import { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { Table, Button, Input, Space, Popconfirm, message } from "antd";
import { PlusOutlined, DeleteOutlined, EditOutlined } from "@ant-design/icons";
import { listProjects, createProject, updateProject, deleteProject } from "../api/projects";
import type { Project } from "../types/models";
import { Loading, ErrorBlock } from "../components";
import { formatDate } from "../utils/labels";

const PROJECT_TYPES = ["generic_api", "web_app", "fullstack_app", "research_analysis", "demo_sut"];

export function ProjectList() {
  const [data, setData] = useState<Project[] | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [name, setName] = useState("");
  const [editing, setEditing] = useState<Project | null>(null);
  const [editForm, setEditForm] = useState({ name: "", description: "", project_type: "generic_api" });

  const load = () => {
    listProjects().then(setData).catch((e) => setError(e.message));
  };
  useEffect(load, []);

  const handleCreate = async () => {
    if (!name.trim()) {
      message.warning("请输入项目名称");
      return;
    }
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

  const openEdit = (p: Project) => {
    setEditing(p);
    setEditForm({ name: p.name, description: p.description || "", project_type: p.project_type });
  };

  const handleSaveEdit = async () => {
    if (!editing) return;
    if (!editForm.name.trim()) {
      message.warning("项目名称不能为空");
      return;
    }
    await updateProject(editing.id, {
      name: editForm.name.trim(),
      description: editForm.description.trim() || null,
      project_type: editForm.project_type,
    });
    message.success("项目已更新");
    setEditing(null);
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

      {editing && (
        <div className="soft-card" style={{ marginBottom: 20, padding: 24 }}>
          <h3 style={{ margin: "0 0 16px", fontWeight: 600, color: "#2F2B3F" }}>编辑项目</h3>
          <Space direction="vertical" size="middle" style={{ width: "100%" }}>
            <Input placeholder="项目名称" value={editForm.name}
              onChange={(e) => setEditForm({ ...editForm, name: e.target.value })} />
            <Input.TextArea placeholder="项目描述（可选）" value={editForm.description}
              onChange={(e) => setEditForm({ ...editForm, description: e.target.value })} rows={2} />
            <select value={editForm.project_type} onChange={(e) => setEditForm({ ...editForm, project_type: e.target.value })}
              style={{ padding: "8px 12px", borderRadius: 12, border: "1px solid #ded8fa", fontSize: 14, width: 220 }}>
              {PROJECT_TYPES.map((t) => <option key={t} value={t}>{t}</option>)}
            </select>
            <Space>
              <Button type="primary" onClick={handleSaveEdit}>保存</Button>
              <Button onClick={() => setEditing(null)}>取消</Button>
            </Space>
          </Space>
        </div>
      )}

      <div className="soft-card" style={{ padding: 0 }}>
        <Table<Project> dataSource={data} rowKey="id" pagination={false}
          columns={[
            { title: "ID", dataIndex: "id", width: 64 },
            { title: "名称", dataIndex: "name", render: (v, r) =>
              <Link to={`/projects/${r.id}`} style={{ fontWeight: 600, color: "#6F5ED6" }}>{v}</Link> },
            { title: "类型", dataIndex: "project_type", width: 160 },
            { title: "描述", dataIndex: "description", width: 200, render: (v: string | null) =>
              <span style={{ color: v ? "#6D6780" : "#9A94AD" }}>{v || "—"}</span> },
            { title: "创建时间", dataIndex: "created_at", width: 180, render: (v: string) => formatDate(v) },
            { title: "操作", width: 140, render: (_, r) => (
              <Space>
                <Button size="small" icon={<EditOutlined />} onClick={() => openEdit(r)} />
                <Popconfirm title="确定删除此项目？" onConfirm={() => handleDelete(r.id)}>
                  <Button danger size="small" icon={<DeleteOutlined />} />
                </Popconfirm>
              </Space>
            )},
          ]}
        />
      </div>
    </div>
  );
}
