import { useCallback, useEffect, useState } from "react";
import { useParams } from "react-router-dom";
import { Button, Drawer, Empty, Input, Popconfirm, Select, Space, Table, Tag, Tooltip, message } from "antd";
import { DeleteOutlined, DownloadOutlined, EditOutlined, PlusOutlined, SaveOutlined } from "@ant-design/icons";
import {
  createIntegrationRuntimeConfig,
  deleteIntegrationRuntimeConfig,
  downloadIntegrationRuntimeConfig,
  listIntegrationRuntimeConfigs,
  listIntegrations,
  updateIntegrationRuntimeConfig,
} from "../api/integrations";
import type { Integration, IntegrationRuntimeConfig } from "../types/models";
import { ErrorBlock, Loading, OpenApiCodeEditor } from "../components";

type ConfigFormat = IntegrationRuntimeConfig["config_format"];

interface RuntimeForm {
  integration_id: string;
  name: string;
  config_format: ConfigFormat;
  content: string;
  description: string;
}

const formatOptions = [
  { value: "ini", label: "INI (.ini)" },
  { value: "dotenv", label: "环境变量 (.env)" },
  { value: "yaml", label: "YAML (.yaml)" },
  { value: "toml", label: "TOML (.toml)" },
];

function editorLanguage(format: ConfigFormat): string {
  if (format === "yaml") return "yaml";
  return "ini";
}

function starterContent(format: ConfigFormat): string {
  const password = "secret://portal-password";
  if (format === "dotenv") return `BASE_URL=https://portal.example.com\nUSERNAME=operator\nPASSWORD=${password}\nTIMEOUT=60\n`;
  if (format === "yaml") return `portal:\n  base_url: https://portal.example.com\n  username: operator\n  password: ${password}\n  timeout: 60\n`;
  if (format === "toml") return `[portal]\nbase_url = "https://portal.example.com"\nusername = "operator"\npassword = "${password}"\ntimeout = 60\n`;
  return `[portal]\nbase_url = https://portal.example.com\nusername = operator\npassword = ${password}\ntimeout = 60\n`;
}

const emptyForm = (): RuntimeForm => ({
  integration_id: "",
  name: "",
  config_format: "ini",
  content: starterContent("ini"),
  description: "",
});

export function IntegrationRuntimeConfigList() {
  const { projectId } = useParams<{ projectId: string }>();
  const pid = Number(projectId);
  const [configs, setConfigs] = useState<IntegrationRuntimeConfig[] | null>(null);
  const [integrations, setIntegrations] = useState<Integration[]>([]);
  const [error, setError] = useState<string | null>(null);
  const [drawerOpen, setDrawerOpen] = useState(false);
  const [editing, setEditing] = useState<IntegrationRuntimeConfig | null>(null);
  const [form, setForm] = useState<RuntimeForm>(emptyForm());
  const [saving, setSaving] = useState(false);

  const load = useCallback(() => {
    return Promise.all([listIntegrationRuntimeConfigs(pid), listIntegrations()])
      .then(([runtimeConfigs, catalog]) => { setConfigs(runtimeConfigs); setIntegrations(catalog); setError(null); })
      .catch((e: Error) => setError(e.message));
  }, [pid]);
  useEffect(() => { void load(); }, [load]);

  const openCreate = () => {
    const next = emptyForm();
    next.integration_id = integrations[0]?.id ?? "";
    setEditing(null);
    setForm(next);
    setDrawerOpen(true);
  };
  const openEdit = (config: IntegrationRuntimeConfig) => {
    setEditing(config);
    setForm({
      integration_id: config.integration_id,
      name: config.name,
      config_format: config.config_format,
      content: config.content,
      description: config.description ?? "",
    });
    setDrawerOpen(true);
  };
  const save = async () => {
    if (!form.integration_id || !form.name.trim() || !form.content.trim()) {
      message.warning("请填写集成、名称和配置内容");
      return;
    }
    setSaving(true);
    try {
      if (editing) {
        await updateIntegrationRuntimeConfig(editing.id, {
          name: form.name.trim(), config_format: form.config_format,
          content: form.content, description: form.description.trim() || null,
        });
      } else {
        await createIntegrationRuntimeConfig(pid, {
          integration_id: form.integration_id, name: form.name.trim(),
          config_format: form.config_format, content: form.content,
          description: form.description.trim() || null,
        });
      }
      message.success(editing ? "运行配置已更新" : "运行配置已保存");
      setDrawerOpen(false);
      load();
    } catch (e) {
      message.error(`保存失败：${(e as Error).message}`);
    } finally {
      setSaving(false);
    }
  };

  if (error) return <ErrorBlock message={error} onRetry={load} />;
  if (!configs) return <Loading />;

  return (
    <div>
      <div className="page-heading-row">
        <h1 className="page-title">基本配置</h1>
        <Button type="primary" icon={<PlusOutlined />} onClick={openCreate}>新建配置</Button>
      </div>
      {configs.length === 0 ? <Empty description="暂无基本配置" /> : (
        <div className="soft-card" style={{ padding: 0 }}>
          <Table<IntegrationRuntimeConfig> dataSource={configs} rowKey="id" pagination={{ pageSize: 8, showSizeChanger: false }} columns={[
            { title: "名称", dataIndex: "name" },
            { title: "集成", dataIndex: "integration_id", render: (value: string) => <Tag>{value}</Tag> },
            { title: "格式", dataIndex: "config_format", width: 100, render: (value: string) => <Tag color="blue">{value}</Tag> },
            { title: "操作", width: 150, render: (_, record) => <Space size="small"><Tooltip title="编辑"><Button size="small" icon={<EditOutlined />} onClick={() => openEdit(record)} /></Tooltip><Tooltip title="下载"><Button size="small" icon={<DownloadOutlined />} onClick={() => downloadIntegrationRuntimeConfig(record.id, record.name).catch((e: Error) => message.error(e.message))} /></Tooltip><Popconfirm title="删除此基本配置？" onConfirm={() => deleteIntegrationRuntimeConfig(record.id).then(load).catch((e: Error) => message.error(e.message))}><Tooltip title="删除"><Button size="small" danger icon={<DeleteOutlined />} /></Tooltip></Popconfirm></Space> },
          ]} />
        </div>
      )}
      <Drawer title={editing ? "编辑基本配置" : "新建基本配置"} open={drawerOpen} onClose={() => setDrawerOpen(false)} width="min(760px, 100vw)" destroyOnClose>
        <Space direction="vertical" size={16} style={{ width: "100%" }}>
          <div className="config-form-row">
            <Input value={form.name} onChange={(e) => setForm({ ...form, name: e.target.value })} placeholder="配置名称" />
            <Select value={form.integration_id} options={integrations.map((item) => ({ value: item.id, label: item.name }))} onChange={(value) => setForm({ ...form, integration_id: value })} placeholder="门户用户管理" />
            <Select className="config-format-select" value={form.config_format} options={formatOptions} onChange={(value: ConfigFormat) => setForm({ ...form, config_format: value, content: editing ? form.content : starterContent(value) })} />
          </div>
          <OpenApiCodeEditor value={form.content} onChange={(content) => setForm({ ...form, content })} language={editorLanguage(form.config_format)} height={440} />
          <Input value={form.description} onChange={(e) => setForm({ ...form, description: e.target.value })} placeholder="说明（可选）" />
          <div style={{ textAlign: "center" }}><Button type="primary" icon={<SaveOutlined />} loading={saving} onClick={save}>保存配置</Button></div>
        </Space>
      </Drawer>
    </div>
  );
}
