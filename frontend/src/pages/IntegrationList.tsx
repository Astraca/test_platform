import { useEffect, useMemo, useState } from "react";
import { useParams } from "react-router-dom";
import {
  Alert,
  Button,
  Card,
  Col,
  Drawer,
  Empty as AntEmpty,
  Input,
  Modal,
  Popconfirm,
  Row,
  Select,
  Space,
  Table,
  Tag,
  Tooltip,
  Typography,
  message,
} from "antd";
import {
  CheckCircleOutlined,
  CodeOutlined,
  CopyOutlined,
  DeleteOutlined,
  DownloadOutlined,
  EditOutlined,
  PlusOutlined,
  RobotOutlined,
  SaveOutlined,
} from "@ant-design/icons";
import {
  createProjectIntegrationConfig,
  deleteProjectIntegrationConfig,
  downloadIntegrationConfigCsv,
  generateProjectIntegrationConfig,
  listIntegrationTemplates,
  listIntegrations,
  listProjectIntegrationConfigs,
  updateProjectIntegrationConfig,
  validateIntegrationConfig,
} from "../api/integrations";
import type {
  Integration,
  IntegrationAction,
  IntegrationConfig,
  IntegrationTemplate,
} from "../types/models";
import { ErrorBlock, Loading } from "../components";

const { Text, Paragraph } = Typography;
type TemplateRow = Record<string, string>;

const kindLabel: Record<string, string> = {
  portal_api: "门户 API",
  portal_remote: "门户 + 远程节点",
};

function asRows(content: Record<string, unknown>): TemplateRow[] {
  const rows = content.rows;
  if (!Array.isArray(rows)) return [];
  return rows
    .filter((row): row is Record<string, unknown> => Boolean(row) && typeof row === "object" && !Array.isArray(row))
    .map((row) => Object.fromEntries(Object.entries(row).map(([key, value]) => [key, value == null ? "" : String(value)])));
}

function columnsFor(action: IntegrationAction | null, rows: TemplateRow[], savedColumns: string[] = []): string[] {
  const declared = action?.fields.map((field) => field.name) ?? [];
  const extras = rows.flatMap((row) => Object.keys(row));
  return [...new Set([...savedColumns, ...declared, ...extras])];
}

function emptyRow(columns: string[]): TemplateRow {
  return Object.fromEntries(columns.map((column) => [column, ""]));
}

export function IntegrationList() {
  const [items, setItems] = useState<Integration[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [selected, setSelected] = useState<Integration | null>(null);
  const [action, setAction] = useState<IntegrationAction | null>(null);
  const [editing, setEditing] = useState<IntegrationConfig | null>(null);
  const [rows, setRows] = useState<TemplateRow[]>([]);
  const [csvColumns, setCsvColumns] = useState<string[]>([]);
  const [templates, setTemplates] = useState<IntegrationTemplate[]>([]);
  const [templatePath, setTemplatePath] = useState<string | null>(null);
  const [configName, setConfigName] = useState("");
  const [validation, setValidation] = useState<string | null>(null);
  const [saving, setSaving] = useState(false);
  const [configs, setConfigs] = useState<IntegrationConfig[]>([]);
  const [aiOpen, setAiOpen] = useState(false);
  const [aiPrompt, setAiPrompt] = useState("");
  const [aiDefaults, setAiDefaults] = useState("{}");
  const { projectId: projectIdParam } = useParams<{ projectId: string }>();
  const projectId = projectIdParam ? Number(projectIdParam) : null;

  const loadCatalog = () => {
    setLoading(true);
    listIntegrations()
      .then((data) => { setItems(data); setError(null); })
      .catch((e: Error) => setError(e.message))
      .finally(() => setLoading(false));
  };
  const loadConfigs = () => {
    if (projectId === null || !Number.isInteger(projectId)) return;
    listProjectIntegrationConfigs(projectId).then(setConfigs).catch(() => setConfigs([]));
  };

  useEffect(loadCatalog, []);
  useEffect(loadConfigs, [projectId]);

  const tableColumns = useMemo(() => columnsFor(action, rows, csvColumns), [action, rows, csvColumns]);
  const actionOptions = useMemo(
    () => selected?.actions.map((item) => ({ label: item.name, value: item.id })) ?? [],
    [selected],
  );
  const fieldLabels = useMemo(
    () => new Map(action?.fields.map((field) => [field.name, `${field.label}${field.required ? " *" : ""}`]) ?? []),
    [action],
  );

  const openDraft = (integration: Integration) => {
    const firstAction = integration.actions[0] ?? null;
    setSelected(integration);
    setAction(firstAction);
    setEditing(null);
    setRows([]);
    setCsvColumns(firstAction?.fields.map((field) => field.name) ?? []);
    setConfigName(`${integration.name} 模板`);
    setTemplatePath(null);
    setValidation(null);
    listIntegrationTemplates(integration.id)
      .then((data) => setTemplates(data.filter((item) => item.content_format === "csv")))
      .catch(() => setTemplates([]));
  };

  const openExisting = (config: IntegrationConfig) => {
    const integration = items.find((item) => item.id === config.integration_id);
    if (!integration) return;
    const nextAction = integration.actions.find((item) => item.id === config.action_id) ?? null;
    setSelected(integration);
    setAction(nextAction);
    setEditing(config);
    setRows(asRows(config.content));
    setCsvColumns(config.csv_columns);
    setConfigName(config.name);
    setTemplatePath(config.template_path);
    setValidation(null);
    listIntegrationTemplates(integration.id)
      .then((data) => setTemplates(data.filter((item) => item.content_format === "csv")))
      .catch(() => setTemplates([]));
  };

  const loadTemplate = (path: string) => {
    const template = templates.find((item) => item.path === path);
    if (!template) return;
    const templateRows = asRows(template.content);
    setTemplatePath(path);
    setRows(templateRows);
    setCsvColumns(columnsFor(action, templateRows));
    setValidation(null);
  };

  const updateCell = (index: number, column: string, value: string) => {
    setRows((current) => current.map((row, rowIndex) => rowIndex === index ? { ...row, [column]: value } : row));
  };
  const addRow = () => setRows((current) => [...current, emptyRow(tableColumns)]);
  const duplicateRow = (index: number) => setRows((current) => {
    const next = [...current];
    next.splice(index + 1, 0, { ...current[index] });
    return next;
  });
  const removeRow = (index: number) => setRows((current) => current.filter((_, rowIndex) => rowIndex !== index));

  const handleValidate = async () => {
    if (!selected || !action) return;
    try {
      const result = await validateIntegrationConfig(selected.id, action.id, rows);
      setValidation(result.valid ? `校验通过，共 ${result.row_count} 行` : result.errors.join("；"));
      if (result.valid) message.success("表格校验通过");
    } catch (e) {
      setValidation(`校验失败：${(e as Error).message}`);
    }
  };

  const handleSave = async () => {
    if (!projectId || !selected || !action || !configName.trim()) {
      message.warning("请在项目内填写模板名称后保存");
      return;
    }
    const content = { rows };
    setSaving(true);
    try {
      if (editing) {
        await updateProjectIntegrationConfig(editing.id, {
          name: configName.trim(), content, csv_columns: tableColumns,
          review_status: editing.review_status,
        });
        message.success("模板已更新");
      } else {
        await createProjectIntegrationConfig(projectId, {
          integration_id: selected.id,
          action_id: action.id,
          name: configName.trim(),
          source: "manual",
          content_format: "csv",
          template_path: templatePath,
          content,
          csv_columns: tableColumns,
          description: null,
        });
        message.success("模板已保存");
      }
      loadConfigs();
      setSelected(null);
    } catch (e) {
      message.error(`保存失败：${(e as Error).message}`);
    } finally {
      setSaving(false);
    }
  };

  const approveTemplate = async () => {
    if (!editing) return;
    try {
      await updateProjectIntegrationConfig(editing.id, {
        content: { rows }, csv_columns: tableColumns, review_status: "approved",
      });
      message.success("模板已审核通过");
      loadConfigs();
      setSelected(null);
    } catch (e) {
      message.error(`无法审核：${(e as Error).message}`);
    }
  };

  const createAiDraft = async () => {
    if (!projectId || !selected || !action) return;
    let defaultValues: Record<string, unknown>;
    try {
      const parsed: unknown = JSON.parse(aiDefaults);
      if (!parsed || typeof parsed !== "object" || Array.isArray(parsed)) throw new Error("默认值必须是对象");
      defaultValues = parsed as Record<string, unknown>;
    } catch (e) {
      message.error(`默认值格式错误：${(e as Error).message}`);
      return;
    }
    try {
      const draft = await generateProjectIntegrationConfig(projectId, {
        integration_id: selected.id, action_id: action.id,
        name: configName.trim() || `${selected.name} AI 模板`,
        prompt: aiPrompt, default_values: defaultValues,
      });
      setAiOpen(false);
      setAiPrompt("");
      setAiDefaults("{}");
      message.success("AI 草稿已生成，等待审核");
      loadConfigs();
      openExisting(draft);
    } catch (e) {
      message.error(`生成失败：${(e as Error).message}`);
    }
  };

  if (error) return <ErrorBlock message={error} onRetry={loadCatalog} />;
  if (loading) return <Loading />;

  return (
    <div className="integration-page">
      <div className="page-heading-row">
        <div>
          <h1 className="page-title">CSV 模板</h1>
          <p className="page-subtitle">维护供批量子脚本使用的行数据，不包含 Base URL、账号或密码。</p>
        </div>
        <Tag color="green" icon={<CheckCircleOutlined />}>已纳入 {items.length} 个集成</Tag>
      </div>

      <Alert showIcon type="info" message="CSV 仅供子脚本使用" description="Base URL、账号、密码和其他运行参数请在“基本配置”中以 INI、.env、YAML 或 TOML 维护。当前页面不会执行门户操作。" style={{ marginBottom: 18 }} />

      {items.length === 0 ? <AntEmpty description="暂无集成项目" /> : (
        <Row gutter={[16, 16]}>
          {items.map((integration) => (
            <Col key={integration.id} xs={24} sm={12} xl={8}>
              <Card className="integration-card" hoverable>
                <div className="integration-card-head">
                  <div>
                    <Text strong className="integration-card-title">{integration.name}</Text>
                    <div className="integration-card-meta"><Tag>{kindLabel[integration.kind] ?? integration.kind}</Tag><Tag>v{integration.version}</Tag></div>
                  </div>
                  <CodeOutlined className="integration-card-icon" />
                </div>
                <Paragraph ellipsis={{ rows: 2 }} className="integration-card-description">{integration.description}</Paragraph>
                <div className="integration-card-footer"><Text type="secondary">{integration.actions.length} 个动作</Text><Button type="primary" icon={<PlusOutlined />} onClick={() => openDraft(integration)}>新建模板</Button></div>
              </Card>
            </Col>
          ))}
        </Row>
      )}

      {projectId !== null && (
        <Card title="项目 CSV 模板" style={{ marginTop: 20 }}>
          <Table<IntegrationConfig>
            dataSource={configs} rowKey="id" size="middle"
            locale={{ emptyText: "暂无已保存模板" }}
            pagination={{ pageSize: 8, showSizeChanger: false }}
            columns={[
              { title: "名称", dataIndex: "name", render: (value: string, record) => <Button type="link" style={{ padding: 0 }} onClick={() => openExisting(record)}>{value}</Button> },
              { title: "来源", dataIndex: "source", width: 110, render: (value: string) => <Tag color={value === "ai_generated" ? "purple" : "blue"}>{value === "ai_generated" ? "AI 草稿" : "手工"}</Tag> },
              { title: "状态", dataIndex: "review_status", width: 120, render: (value: string) => <Tag color={value === "approved" ? "green" : value === "rejected" ? "red" : "gold"}>{value === "approved" ? "已审核" : value === "rejected" ? "已拒绝" : "待审核"}</Tag> },
              { title: "版本", dataIndex: "template_version", width: 80, render: (value: number) => `v${value}` },
              { title: "行数", width: 80, render: (_, record) => asRows(record.content).length },
              { title: "操作", width: 150, render: (_, record) => <Space size="small"><Tooltip title="编辑"><Button icon={<EditOutlined />} size="small" onClick={() => openExisting(record)} /></Tooltip><Tooltip title="导出 CSV"><Button icon={<DownloadOutlined />} size="small" onClick={() => downloadIntegrationConfigCsv(record.id, record.name).catch((e: Error) => message.error(e.message))} /></Tooltip><Popconfirm title="删除此模板？" onConfirm={() => deleteProjectIntegrationConfig(record.id).then(loadConfigs).catch((e: Error) => message.error(e.message))}><Tooltip title="删除"><Button danger icon={<DeleteOutlined />} size="small" /></Tooltip></Popconfirm></Space> },
            ]}
          />
        </Card>
      )}

      <Drawer title={editing ? `编辑模板 · v${editing.template_version}` : "新建批量模板"} open={selected !== null} onClose={() => setSelected(null)} width="min(1180px, 100vw)" destroyOnClose>
        {selected && (
          <Space direction="vertical" size={16} style={{ width: "100%" }}>
            <Space wrap style={{ width: "100%" }}>
              <Select value={action?.id} options={actionOptions} style={{ minWidth: 160 }} onChange={(value) => { const next = selected.actions.find((item) => item.id === value) ?? null; setAction(next); setCsvColumns(columnsFor(next, rows, csvColumns)); }} />
              <Input value={configName} onChange={(event) => setConfigName(event.target.value)} placeholder="模板名称" style={{ width: 240 }} />
              {templates.length > 0 && !editing && <Select allowClear value={templatePath ?? undefined} placeholder="导入示例" options={templates.map((item) => ({ label: item.name, value: item.path }))} onChange={(value) => value ? loadTemplate(value) : setTemplatePath(null)} style={{ minWidth: 160 }} />}
              <Button icon={<RobotOutlined />} disabled={!projectId || !action} onClick={() => setAiOpen(true)}>AI 生成草稿</Button>
              <Button icon={<PlusOutlined />} onClick={addRow}>添加行</Button>
              <Button onClick={handleValidate}>校验</Button>
              <Button type="primary" icon={<SaveOutlined />} loading={saving} onClick={handleSave}>保存</Button>
              {editing?.review_status === "pending_review" && <Button type="primary" ghost onClick={approveTemplate}>审核通过</Button>}
            </Space>
            {validation && <Alert type={validation.startsWith("校验通过") ? "success" : "warning"} message={validation} showIcon />}
            <Table<TemplateRow>
              dataSource={rows} rowKey={(_, index) => String(index)} size="small" scroll={{ x: "max-content" }} pagination={false}
              locale={{ emptyText: "暂无行，可添加或导入示例模板" }}
              columns={[
                ...tableColumns.map((column) => ({ title: fieldLabels.get(column) ?? column, dataIndex: column, width: 180, render: (value: string, _row: TemplateRow, index: number) => <Input value={value ?? ""} onChange={(event) => updateCell(index, column, event.target.value)} /> })),
                { title: "操作", width: 90, fixed: "right" as const, render: (_: unknown, _row: TemplateRow, index: number) => <Space size={2}><Tooltip title="复制行"><Button icon={<CopyOutlined />} size="small" onClick={() => duplicateRow(index)} /></Tooltip><Tooltip title="删除行"><Button danger icon={<DeleteOutlined />} size="small" onClick={() => removeRow(index)} /></Tooltip></Space> },
              ]}
            />
          </Space>
        )}
      </Drawer>

      <Modal title="AI 生成批量草稿" open={aiOpen} onCancel={() => setAiOpen(false)} onOk={createAiDraft} okText="生成草稿" destroyOnClose>
        <Space direction="vertical" style={{ width: "100%" }}>
          <Input value={aiPrompt} onChange={(event) => setAiPrompt(event.target.value)} placeholder="例如：生成 qa1 到 qa20 的测试账号" />
          <Input.TextArea value={aiDefaults} onChange={(event) => setAiDefaults(event.target.value)} autoSize={{ minRows: 4, maxRows: 8 }} spellCheck={false} placeholder='其他列默认值，例如 {"所属部门ID":"1","用户密码":"secret://initial-password"}' />
        </Space>
      </Modal>
    </div>
  );
}
