import { useCallback, useEffect, useState } from "react";
import { useParams } from "react-router-dom";
import { Button, Drawer, Empty, Input, InputNumber, Popconfirm, Select, Space, Switch, Table, Tag, Tooltip, message } from "antd";
import { DeleteOutlined, EditOutlined, PlusOutlined, SaveOutlined } from "@ant-design/icons";
import { createAiProviderConfig, deleteAiProviderConfig, listAiProviderConfigs, updateAiProviderConfig } from "../api/aiProviderConfigs";
import type { AiProviderConfig } from "../types/models";
import { ErrorBlock, Loading } from "../components";

type Provider = AiProviderConfig["provider"];

interface ProviderForm {
  name: string;
  provider: Provider;
  endpoint_url: string;
  model_identifier: string;
  credential_ref: string;
  temperature_milli: number;
  system_prompt: string;
  case_prompt: string;
  failure_prompt: string;
  is_default: boolean;
}

const emptyForm = (): ProviderForm => ({
  name: "本地模型",
  provider: "openai_compatible",
  endpoint_url: "http://127.0.0.1:1234/v1",
  model_identifier: "",
  credential_ref: "",
  temperature_milli: 200,
  system_prompt: "你是软件测试助手。输出必须遵循请求的 JSON Schema，不得将推测视为事实。",
  case_prompt: "基于接口定义生成覆盖正常、边界和异常情况的测试用例草稿。",
  failure_prompt: "基于已保存的失败证据总结现象、可能原因和建议检查项。",
  is_default: false,
});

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
      case_prompt: config.prompt_templates.generate_test_cases ?? "",
      failure_prompt: config.prompt_templates.summarize_failure ?? "",
      is_default: config.is_default,
    });
    setDrawerOpen(true);
  };
  const save = async () => {
    if (!form.name.trim()) { message.warning("请填写配置名称"); return; }
    if (form.provider !== "mock" && (!form.endpoint_url.trim() || !form.model_identifier.trim())) {
      message.warning("本地或兼容接口需要填写服务地址和模型标识");
      return;
    }
    const payload = {
      name: form.name.trim(), provider: form.provider,
      endpoint_url: form.endpoint_url.trim() || null,
      model_identifier: form.model_identifier.trim() || null,
      credential_ref: form.credential_ref.trim() || null,
      temperature_milli: form.temperature_milli,
      system_prompt: form.system_prompt.trim() || null,
      prompt_templates: {
        generate_test_cases: form.case_prompt,
        summarize_failure: form.failure_prompt,
      },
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
        <div><h1 className="page-title">AI 配置</h1><p className="page-subtitle">配置 Mock、本地 Ollama 或 OpenAI 兼容模型端点，以及项目 Prompt 模板。</p></div>
        <Button type="primary" icon={<PlusOutlined />} onClick={openCreate}>新建 AI 配置</Button>
      </div>
      {configs.length === 0 ? <Empty description="暂无 AI 配置" /> : (
        <div className="soft-card" style={{ padding: 0 }}>
          <Table<AiProviderConfig> dataSource={configs} rowKey="id" pagination={{ pageSize: 8, showSizeChanger: false }} columns={[
            { title: "名称", dataIndex: "name" },
            { title: "Provider", dataIndex: "provider", render: (value: string) => <Tag color={value === "mock" ? "default" : "purple"}>{value}</Tag> },
            { title: "模型", dataIndex: "model_identifier", render: (value: string | null) => value || "—" },
            { title: "默认", dataIndex: "is_default", width: 90, render: (value: boolean) => value ? <Tag color="green">默认</Tag> : "—" },
            { title: "操作", width: 115, render: (_, record) => <Space size="small"><Tooltip title="编辑"><Button size="small" icon={<EditOutlined />} onClick={() => openEdit(record)} /></Tooltip><Popconfirm title="删除此 AI 配置？" onConfirm={() => deleteAiProviderConfig(record.id).then(load).catch((e: Error) => message.error(e.message))}><Tooltip title="删除"><Button size="small" danger icon={<DeleteOutlined />} /></Tooltip></Popconfirm></Space> },
          ]} />
        </div>
      )}
      <Drawer title={editing ? "编辑 AI 配置" : "新建 AI 配置"} open={drawerOpen} onClose={() => setDrawerOpen(false)} width="min(760px, 100vw)" destroyOnClose>
        <Space direction="vertical" size={16} style={{ width: "100%" }}>
          <Input value={form.name} onChange={(e) => setForm({ ...form, name: e.target.value })} placeholder="配置名称" />
          <Select value={form.provider} onChange={(value: Provider) => setForm({ ...form, provider: value })} options={[{ value: "mock", label: "Mock" }, { value: "openai_compatible", label: "OpenAI 兼容接口（LM Studio / vLLM / llama.cpp）" }, { value: "ollama", label: "Ollama" }]} />
          {form.provider !== "mock" && <><Input value={form.endpoint_url} onChange={(e) => setForm({ ...form, endpoint_url: e.target.value })} placeholder="服务地址，例如 http://127.0.0.1:1234/v1" /><Input value={form.model_identifier} onChange={(e) => setForm({ ...form, model_identifier: e.target.value })} placeholder="模型标识" /><Input value={form.credential_ref} onChange={(e) => setForm({ ...form, credential_ref: e.target.value })} placeholder="凭据引用（可选，例如 secret://local-ai-key）" /></>}
          <Space><span>温度（x1000）</span><InputNumber min={0} max={2000} value={form.temperature_milli} onChange={(value) => setForm({ ...form, temperature_milli: value ?? 200 })} /></Space>
          <Input.TextArea value={form.system_prompt} onChange={(e) => setForm({ ...form, system_prompt: e.target.value })} autoSize={{ minRows: 4, maxRows: 8 }} placeholder="系统 Prompt" />
          <Input.TextArea value={form.case_prompt} onChange={(e) => setForm({ ...form, case_prompt: e.target.value })} autoSize={{ minRows: 3, maxRows: 6 }} placeholder="用例生成 Prompt" />
          <Input.TextArea value={form.failure_prompt} onChange={(e) => setForm({ ...form, failure_prompt: e.target.value })} autoSize={{ minRows: 3, maxRows: 6 }} placeholder="失败摘要 Prompt" />
          <Space><Switch checked={form.is_default} onChange={(is_default) => setForm({ ...form, is_default })} /><span>设为项目默认</span></Space>
          <Button type="primary" icon={<SaveOutlined />} loading={saving} onClick={save}>保存 AI 配置</Button>
        </Space>
      </Drawer>
    </div>
  );
}
