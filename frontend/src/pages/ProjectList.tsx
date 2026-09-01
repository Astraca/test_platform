import { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { Table, Button, Input, Select, Space, Popconfirm, Modal, Result, message } from "antd";
import { PlusOutlined, DeleteOutlined, EditOutlined, ExperimentOutlined } from "@ant-design/icons";
import { listProjects, createProject, updateProject, deleteProject } from "../api/projects";
import type { Project } from "../types/models";
import { Loading, ErrorBlock } from "../components";
import { formatDate } from "../utils/labels";

const PROJECT_TYPES = [
  { value: "generic_api", label: "通用 API", description: "仅维护接口资产和接口自动化测试。" },
  { value: "web_app", label: "Web 应用", description: "面向浏览器页面、交互流程和可视化验证。" },
  { value: "fullstack_app", label: "全栈应用", description: "同时维护前端可视化流程、后端接口和质量数据。" },
  { value: "research_analysis", label: "分析类系统", description: "用于导入对应测试包，不改变平台通用模型。" },
  { value: "demo_sut", label: "演示系统", description: "用于验证平台能力或培训，不作为生产项目分类。" },
];

function projectTypeDescription(projectType: string) {
  return PROJECT_TYPES.find((item) => item.value === projectType)?.description ?? "项目类型只用于分类和推荐资产。";
}

function projectTypeLabel(projectType: string) {
  return PROJECT_TYPES.find((item) => item.value === projectType)?.label ?? projectType;
}

export function ProjectList() {
  const [data, setData] = useState<Project[] | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [createOpen, setCreateOpen] = useState(false);
  const [createForm, setCreateForm] = useState({ name: "", project_type: "fullstack_app" });
  const [editOpen, setEditOpen] = useState(false);
  const [editForm, setEditForm] = useState({ id: 0, name: "", description: "", project_type: "fullstack_app" });

  const load = () => {
    listProjects().then(setData).catch((e) => setError(e.message));
  };
  useEffect(load, []);

  const handleCreate = async () => {
    if (!createForm.name.trim()) { message.warning("请输入项目名称"); return; }
    await createProject({ name: createForm.name.trim(), project_type: createForm.project_type });
    setCreateForm({ name: "", project_type: "fullstack_app" });
    setCreateOpen(false);
    message.success("项目已创建");
    load();
  };

  const handleDelete = async (id: number) => {
    await deleteProject(id); message.success("项目已删除"); load();
  };

  const openEdit = (p: Project) => {
    setEditForm({ id: p.id, name: p.name, description: p.description || "", project_type: p.project_type });
    setEditOpen(true);
  };

  const handleSaveEdit = async () => {
    if (!editForm.name.trim()) { message.warning("项目名称不能为空"); return; }
    await updateProject(editForm.id, {
      name: editForm.name.trim(),
      description: editForm.description.trim() || null,
      project_type: editForm.project_type,
    });
    message.success("项目已更新"); setEditOpen(false); load();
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
          <Button type="primary" icon={<PlusOutlined />} onClick={() => setCreateOpen(true)}>新建项目</Button>
        </Space>
      </div>

      <Modal title="新建项目" open={createOpen} onOk={handleCreate}
        onCancel={() => setCreateOpen(false)} okText="创建" cancelText="取消" destroyOnClose>
        <Space direction="vertical" size="middle" style={{ width: "100%" }}>
          <Input allowClear autoFocus placeholder="项目名称" value={createForm.name}
            onChange={(e) => setCreateForm({ ...createForm, name: e.target.value })} onPressEnter={handleCreate} />
          <Select value={createForm.project_type} onChange={(project_type) => setCreateForm({ ...createForm, project_type })}
            style={{ width: "100%" }} options={PROJECT_TYPES.map(({ value, label }) => ({ value, label }))} />
          <span className="field-help">{projectTypeDescription(createForm.project_type)}</span>
        </Space>
      </Modal>

      <Modal title="编辑项目" open={editOpen} onOk={handleSaveEdit}
        onCancel={() => setEditOpen(false)} okText="保存" cancelText="取消"
        destroyOnClose>
        <Space direction="vertical" size="middle" style={{ width: "100%" }}>
          <Input allowClear placeholder="项目名称" value={editForm.name}
            onChange={(e) => setEditForm({ ...editForm, name: e.target.value })} />
          <Input.TextArea allowClear placeholder="项目描述（可选）" value={editForm.description}
            onChange={(e) => setEditForm({ ...editForm, description: e.target.value })} rows={3} />
          <Select value={editForm.project_type} onChange={(v) => setEditForm({ ...editForm, project_type: v })}
            style={{ width: "100%" }} options={PROJECT_TYPES.map(({ value, label }) => ({ value, label }))} />
          <span className="field-help">{projectTypeDescription(editForm.project_type)}</span>
        </Space>
      </Modal>

      {data.length === 0 ? (
        <div className="soft-card" style={{ padding: 64, textAlign: "center" }}>
          <Result
            icon={<ExperimentOutlined style={{ fontSize: 64, color: "#9B8AE8", opacity: 0.5 }} />}
            title={<span style={{ fontSize: 20, fontWeight: 600, color: "#2F2B3F" }}>还没有项目</span>}
            subTitle={
              <span style={{ color: "#6D6780", fontSize: 14 }}>
                在上方输入项目名称并点击"创建项目"开始。
              </span>
            }
          />
        </div>
      ) : (
        <div className="soft-card" style={{ padding: 0 }}>
          <Table<Project> dataSource={data} rowKey="id"
            pagination={{ defaultPageSize: 5, pageSizeOptions: [5, 10, 15], showSizeChanger: true, showTotal: (t) => `共 ${t} 个项目` }}
          columns={[
            { title: "ID", dataIndex: "id", width: 64 },
            { title: "名称", dataIndex: "name", render: (v, r) =>
              <Link to={`/projects/${r.id}`} style={{ fontWeight: 600, color: "#6F5ED6" }}>{v}</Link> },
            { title: "类型", dataIndex: "project_type", width: 160, render: (value: string) => projectTypeLabel(value) },
            { title: "描述", dataIndex: "description", width: 220, render: (v: string | null) =>
              <span style={{ color: v ? "#6D6780" : "#9A94AD" }}>{v || "—"}</span> },
            { title: "创建时间", dataIndex: "created_at", width: 170, render: (v: string) => formatDate(v) },
            { title: "操作", width: 130, render: (_, r) => (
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
      )}
    </div>
  );
}
