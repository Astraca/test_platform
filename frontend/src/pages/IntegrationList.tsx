import { useEffect, useMemo, useState } from "react";
import {
  Alert,
  Button,
  Card,
  Col,
  Drawer,
  Empty as AntEmpty,
  Input,
  Row,
  Select,
  Space,
  Tag,
  Typography,
  message,
} from "antd";
import { CheckCircleOutlined, CodeOutlined, PlayCircleOutlined, PlusOutlined } from "@ant-design/icons";
import { listIntegrations, validateIntegrationConfig } from "../api/integrations";
import type { Integration, IntegrationAction } from "../types/models";
import { ErrorBlock, Loading } from "../components";

const { Text, Paragraph } = Typography;

const kindLabel: Record<string, string> = {
  portal_api: "门户 API",
  portal_remote: "门户 + 远程节点",
};

export function IntegrationList() {
  const [items, setItems] = useState<Integration[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [selected, setSelected] = useState<Integration | null>(null);
  const [action, setAction] = useState<IntegrationAction | null>(null);
  const [rowsText, setRowsText] = useState("[{}]");
  const [validation, setValidation] = useState<string | null>(null);
  const [validating, setValidating] = useState(false);

  const load = () => {
    setLoading(true);
    listIntegrations()
      .then((data) => { setItems(data); setError(null); })
      .catch((e: Error) => setError(e.message))
      .finally(() => setLoading(false));
  };

  useEffect(load, []);

  const actionOptions = useMemo(
    () => selected?.actions.map((item) => ({ label: item.name, value: item.id })) ?? [],
    [selected],
  );

  const openDraft = (integration: Integration) => {
    setSelected(integration);
    setAction(integration.actions[0] ?? null);
    setRowsText("[{}]");
    setValidation(null);
  };

  const handleValidate = async () => {
    if (!selected || !action) return;
    let rows: Record<string, unknown>[];
    try {
      const parsed: unknown = JSON.parse(rowsText);
      if (!Array.isArray(parsed) || parsed.some((row) => !row || typeof row !== "object" || Array.isArray(row))) {
        throw new Error("配置必须是对象数组");
      }
      rows = parsed as Record<string, unknown>[];
    } catch (e) {
      setValidation(`JSON 格式错误：${(e as Error).message}`);
      return;
    }

    setValidating(true);
    try {
      const result = await validateIntegrationConfig(selected.id, action.id, rows);
      setValidation(result.valid ? `校验通过，共 ${result.row_count} 行` : result.errors.join("；"));
      if (result.valid) message.success("配置草稿校验通过");
    } catch (e) {
      setValidation(`校验失败：${(e as Error).message}`);
    } finally {
      setValidating(false);
    }
  };

  if (error) return <ErrorBlock message={error} onRetry={load} />;
  if (loading) return <Loading />;

  return (
    <div className="integration-page">
      <div className="page-heading-row">
        <div>
          <h1 className="page-title">自动化集成</h1>
          <p className="page-subtitle">统一管理既有自动化脚本。原项目代码保持独立，平台只负责目录、配置草稿和执行边界。</p>
        </div>
        <Tag color="green" icon={<CheckCircleOutlined />}>已纳入 3 个集成</Tag>
      </div>

      <Alert
        showIcon
        type="info"
        message="安全边界"
        description="当前页面只校验手动或 AI 生成的配置，不执行远程操作，也不会读取旧项目中的凭据、日志和运行产物。"
        style={{ marginBottom: 18 }}
      />

      {items.length === 0 ? <AntEmpty description="暂无集成项目" /> : (
        <Row gutter={[16, 16]}>
          {items.map((integration) => (
            <Col key={integration.id} xs={24} sm={12} xl={8}>
              <Card className="integration-card" hoverable>
                <div className="integration-card-head">
                  <div>
                    <Text strong className="integration-card-title">{integration.name}</Text>
                    <div className="integration-card-meta">
                      <Tag>{kindLabel[integration.kind] ?? integration.kind}</Tag>
                      <Tag>v{integration.version}</Tag>
                    </div>
                  </div>
                  <CodeOutlined className="integration-card-icon" />
                </div>
                <Paragraph ellipsis={{ rows: 2 }} className="integration-card-description">{integration.description}</Paragraph>
                <div className="integration-card-footer">
                  <Text type="secondary">{integration.actions.length} 个动作</Text>
                  <Button type="primary" icon={<PlusOutlined />} onClick={() => openDraft(integration)}>配置草稿</Button>
                </div>
              </Card>
            </Col>
          ))}
        </Row>
      )}

      <Drawer
        title={selected ? `${selected.name} · 配置草稿` : "配置草稿"}
        open={selected !== null}
        onClose={() => setSelected(null)}
        width="min(560px, 100vw)"
        destroyOnClose
      >
        {selected && (
          <Space direction="vertical" size={18} style={{ width: "100%" }}>
            <div>
              <Text type="secondary">旧项目目录</Text>
              <div className="integration-path">{selected.source_path}</div>
            </div>
            <div>
              <Text strong>选择动作</Text>
              <Select
                value={action?.id}
                options={actionOptions}
                style={{ width: "100%", marginTop: 8 }}
                onChange={(value) => setAction(selected.actions.find((item) => item.id === value) ?? null)}
              />
            </div>
            {action && (
              <div className="integration-fields">
                <Text strong>输入字段</Text>
                <div className="integration-field-list">
                  {action.fields.length === 0 ? <Text type="secondary">该动作使用完整配置字段，暂未展开表单。</Text> : action.fields.map((field) => (
                    <Tag key={field.name} color={field.required ? "purple" : "default"}>
                      {field.label}{field.required ? " · 必填" : ""}
                    </Tag>
                  ))}
                </div>
                <Text type="secondary">可先使用 JSON 数组编辑器，后续会根据字段 Schema 自动生成表单。</Text>
                <Input.TextArea
                  value={rowsText}
                  onChange={(event) => setRowsText(event.target.value)}
                  autoSize={{ minRows: 8, maxRows: 18 }}
                  spellCheck={false}
                  style={{ marginTop: 8, fontFamily: "ui-monospace, SFMono-Regular, Menlo, monospace" }}
                />
              </div>
            )}
            <Button type="primary" icon={<PlayCircleOutlined />} loading={validating} onClick={handleValidate}>
              校验配置
            </Button>
            {validation && <Alert type={validation.startsWith("校验通过") ? "success" : "warning"} message={validation} showIcon />}
          </Space>
        )}
      </Drawer>
    </div>
  );
}
