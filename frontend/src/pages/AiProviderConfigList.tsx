import { useCallback, useEffect, useState } from "react";
import { useParams } from "react-router-dom";
import { Button, Divider, Drawer, Empty, Input, InputNumber, Popconfirm, Select, Space, Switch, Table, Tag, Tooltip, message } from "antd";
import { DeleteOutlined, EditOutlined, PlusOutlined, SaveOutlined } from "@ant-design/icons";
import { createAiProviderConfig, deleteAiProviderConfig, listAiProviderConfigs, updateAiProviderConfig } from "../api/aiProviderConfigs";
import type { AiProviderConfig } from "../types/models";
import { ErrorBlock, Loading } from "../components";

type Provider = AiProviderConfig["provider"];

interface PromptRow {
  id: string;
  scope: string;
  customScope: string;
  prompt: string;
}

interface ProviderForm {
  name: string;
  provider: Provider;
  endpoint_url: string;
  model_identifier: string;
  credential_ref: string;
  temperature_milli: number;
  system_prompt: string;
  promptRows: PromptRow[];
  is_default: boolean;
}

const promptScopes = [
  { value: "generate_test_cases", label: "用例生成" },
  { value: "summarize_failure", label: "失败摘要" },
  { value: "summarize_quality", label: "质量分析" },
  { value: "integration_template", label: "CSV / 集成模板" },
  { value: "custom", label: "自定义模块" },
];

const newPromptRow = (): PromptRow => ({
  id: crypto.randomUUID(), scope: "generate_test_cases", customScope: "", prompt: "",
});

function parsePromptRows(templates: Record<string, string>): PromptRow[] {
  return Object.entries(templates).map(([scope, prompt]) => ({
    id: crypto.randomUUID(),
    scope: promptScopes.some((item) => item.value === scope && scope !== "custom") ? scope : "custom",
    customScope: promptScopes.some((item) => item.value === scope && scope !== "custom") ? "" : scope,
    prompt,
  }));
}

const emptyForm = (): ProviderForm => ({
  name: "本地模型",
  provider: "openai_compatible",
  endpoint_url: "http://127.0.0.1:1234/v1",
  model_identifier: "",
  credential_ref: "",
  temperature_milli: 200,
  system_prompt: "你是软件测试助手。输出必须遵循请求的 JSON Schema，不得将推测视为事实。",
  promptRows: [
    { ...newPromptRow(), prompt: "基于接口定义生成覆盖正常、边界和异常情况的测试用例草稿。" },
    { id: crypto.randomUUID(), scope: "summarize_failure", customScope: "", prompt: "基于已保存的失败证据总结现象、可能原因和建议检查项。" },
  ],
  is_default: false,
});

function promptCount(templates: Record<string, string>): number {
  return Object.keys(templates).length;
}

export function AiProviderConfigList() {
  const { projectId } = useParams<{ projectId: string }>();
  const pid = Number(projectId);
  const [configs, setConfigs] = useState<AiProviderConfig[] | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [drawerOpen, setDrawerOpen] = useState(false);
  const [editing, setEditing] = useState<AiProviderConfig | null>(null);
  const [form, setForm] = useState<ProviderForm>(emptyForm());
  const [saving, setSaving] = useState(false);

  const load = useCallback(
    () => listAiProviderConfigs(pid)
      .then((data) => { setConfigs(data); setError(null); })
      .catch((e: Error) => setError(e.message)),
    [pid],
  );
  useEffect(() => { void load(); }, [load]);

  const openCreate = () => {
    setEditing(null);
    setForm(emptyForm());
    setDrawerOpen(true);
  };
  const openEdit = (config: AiProviderConfig) => {
    setEditing(config);
    setForm({
      name: config.name, provider: config.provider, endpoint_url: config.endpoint_url ?? "",
      model_identifier: config.model_identifier ?? "", credential_ref: config.credential_ref ?? "",
      temperature_milli: config.temperature_milli, system_prompt: config.system_prompt ?? "",
      promptRows: parsePromptRows(config.prompt_templates), is_default: config.is_default,
    });
    setDrawerOpen(true);
  };
  const updatePrompt = (id: string, changes: Partial<PromptRow>) => {
    setForm({ ...form, promptRows: form.promptRows.map((row) => row.id === id ? { ...row, ...changes } : row) });
  };
  const deleteConfig = (configId: number) => {
    void deleteAiProviderConfig(configId).then(load).catch((e: Error) => message.error(e.message));
  };
  const removePrompt = (id: string) => {
    setForm({ ...form, promptRows: form.promptRows.filter((row) => row.id !== id) });
  };
  const addPrompt = () => {
    setForm({ ...form, promptRows: [...form.promptRows, newPromptRow()] });
  };
  const configColumns = [
    { title: "名称", dataIndex: "name" },
    { title: "Provider", dataIndex: "provider", render: (value: string) => <Tag color={value === "mock" ? "default" : "purple"}>{value}</Tag> },
    { title: "模型", dataIndex: "model_identifier", render: (value: string | null) => value || "—" },
    { title: "Prompt", width: 90, render: (_: unknown, record: AiProviderConfig) => `${promptCount(record.prompt_templates)} 项` },
    { title: "默认", dataIndex: "is_default", width: 90, render: (value: boolean) => value ? <Tag color="green">默认</Tag> : "—" },
    { title: "操作", width: 115, render: (_: unknown, record: AiProviderConfig) => <Space size="small"><Tooltip title="编辑"><Button size="small" icon={<EditOutlined />} onClick={() => openEdit(record)} /></Tooltip><Popconfirm title="删除此 AI 配置？" onConfirm={() => deleteConfig(record.id)}><Tooltip title="删除"><Button size="small" danger icon={<DeleteOutlined />} /></Tooltip></Popconfirm></Space> },
  ];
  const promptColumns = [
    { title: "作用模块", width: 180, render: (_: unknown, row: PromptRow) => <Select value={row.scope} onChange={(scope: string) => updatePrompt(row.id, { scope })} options={promptScopes} style={{ width: "100%" }} /> },
    { title: "自定义作用域", width: 180, render: (_: unknown, row: PromptRow) => row.scope === "custom" ? <Input value={row.customScope} onChange={(e) => updatePrompt(row.id, { customScope: e.target.value })} placeholder="例如 session_script" /> : "—" },
    { title: "Prompt", render: (_: unknown, row: PromptRow) => <Input.TextArea value={row.prompt} onChange={(e) => updatePrompt(row.id, { prompt: e.target.value })} autoSize={{ minRows: 2, maxRows: 6 }} placeholder="该模块的任务提示词" /> },
    { title: "操作", width: 58, render: (_: unknown, row: PromptRow) => <Tooltip title="删除"><Button size="small" danger icon={<DeleteOutlined />} onClick={() => removePrompt(row.id)} /></Tooltip> },
  ];
  const save = async () => {
    if (!form.name.trim()) { message.warning("请填写配置名称"); return; }
    if (form.provider !== "mock" && (!form.endpoint_url.trim() || !form.model_identifier.trim())) {
      message.warning("本地或兼容接口需要填写服务地址和模型标识");
      return;
    }
    const promptTemplates: Record<string, string> = {};
    for (const row of form.promptRows) {
      const scope = row.scope === "custom" ? row.customScope.trim() : row.scope;
      if (!scope && !row.prompt.trim()) continue;
      if (!scope || !row.prompt.trim()) { message.warning("每条 Prompt 都需要作用域和内容"); return; }
      if (promptTemplates[scope]) { message.warning("Prompt 作用域不能重复"); return; }
      promptTemplates[scope] = row.prompt.trim();
    }
    const payload = {
      name: form.name.trim(), provider: form.provider,
      endpoint_url: form.endpoint_url.trim() || null,
      model_identifier: form.model_identifier.trim() || null,
      credential_ref: form.credential_ref.trim() || null,
      temperature_milli: form.temperature_milli,
      system_prompt: form.system_prompt.trim() || null,
      prompt_templates: promptTemplates,
      is_default: form.is_default,
    };
    setSaving(true);
    try {
      if (editing) await updateAiProviderConfig(editing.id, payload);
      else await createAiProviderConfig(pid, payload);
      message.success(editing ? "AI 配置已更新" : "AI 配置已保存");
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
        <h1 className="page-title">AI 配置</h1>
        <Button type="primary" icon={<PlusOutlined />} onClick={openCreate}>新建 AI 配置</Button>
      </div>
      {configs.length === 0 ? <Empty description="暂无 AI 配置" /> : <div className="soft-card" style={{ padding: 0 }}><Table<AiProviderConfig> dataSource={configs} rowKey="id" pagination={{ pageSize: 8, showSizeChanger: false }} columns={configColumns} /></div>}
      <Drawer title={editing ? "编辑 AI 配置" : "新建 AI 配置"} open={drawerOpen} onClose={() => setDrawerOpen(false)} width="min(880px, 100vw)" destroyOnClose>
        <Space direction="vertical" size={16} style={{ width: "100%" }}>
          <div className="config-form-row">
            <Input value={form.name} onChange={(e) => setForm({ ...form, name: e.target.value })} placeholder="配置名称" />
            <Select value={form.provider} onChange={(provider: Provider) => setForm({ ...form, provider })} options={[{ value: "mock", label: "Mock" }, { value: "openai_compatible", label: "OpenAI 兼容接口" }, { value: "ollama", label: "Ollama" }]} />
            <Space className="temperature-control"><span>温度</span><InputNumber min={0} max={2000} value={form.temperature_milli} onChange={(temperature_milli) => setForm({ ...form, temperature_milli: temperature_milli ?? 200 })} /></Space>
          </div>
          {form.provider !== "mock" ? <div className="config-form-row ai-connection-row">
            <Input value={form.endpoint_url} onChange={(e) => setForm({ ...form, endpoint_url: e.target.value })} placeholder="服务地址，例如 http://127.0.0.1:1234/v1" />
            <Input value={form.model_identifier} onChange={(e) => setForm({ ...form, model_identifier: e.target.value })} placeholder="模型标识" />
            <Input value={form.credential_ref} onChange={(e) => setForm({ ...form, credential_ref: e.target.value })} placeholder="API Key 引用（可选，例如 secret://local-ai-key）" />
          </div> : null}
          <Divider plain>Prompt</Divider>
          <Input.TextArea value={form.system_prompt} onChange={(e) => setForm({ ...form, system_prompt: e.target.value })} autoSize={{ minRows: 3, maxRows: 6 }} placeholder="全局系统提示词（可选）" />
          <Table<PromptRow> dataSource={form.promptRows} rowKey="id" pagination={false} size="small" columns={promptColumns} />
          <Button icon={<PlusOutlined />} onClick={addPrompt}>添加 Prompt</Button>
          <Space><Switch checked={form.is_default} onChange={(is_default) => setForm({ ...form, is_default })} /><span>设为项目默认</span></Space>
          <div style={{ textAlign: "center" }}><Button type="primary" icon={<SaveOutlined />} loading={saving} onClick={save}>保存 AI 配置</Button></div>
        </Space>
      </Drawer>
    </div>
  );
}
