import { useEffect, useState } from "react";
import { Modal, Tabs, Table, Button, Input, Select, Switch, Space, Popconfirm, message } from "antd";
import { PlusOutlined, DeleteOutlined } from "@ant-design/icons";
import type { Endpoint } from "../types/models";
import { updateEndpoint } from "../api/endpoints";

interface FieldRow {
  key: string;
  name: string;
  type: string;
  required: boolean;
  description: string;
  example: string;
}

const FIELD_TYPES = ["string", "number", "integer", "boolean", "array", "object"];

/** Convert OpenAPI schema to FieldRow[] */
/** Extract the first JSON body/response schema from various OpenAPI formats */
function extractJsonSchema(raw: Record<string, unknown> | null | undefined): Record<string, unknown> | null {
  if (!raw || typeof raw !== "object") return null;

  // 1) Already a JSON Schema: { type: "object", properties: {...} }
  if (raw.properties && typeof raw.properties === "object") return raw as Record<string, unknown>;

  // 2) OpenAPI requestBody: { requestBody: { content: { "application/json": { schema: {...} } } } }
  const rb = raw.requestBody as Record<string, unknown> | undefined;
  if (rb) {
    const content = rb.content as Record<string, Record<string, unknown>> | undefined;
    if (content) {
      const jsonContent = content["application/json"] || Object.values(content)[0];
      if (jsonContent?.schema) return jsonContent.schema as Record<string, unknown>;
    }
  }

  // 3) OpenAPI response: { "200": { content: { "application/json": { schema: {...} } } } }
  const statusCodes = Object.keys(raw).filter((k) => k.startsWith("2"));
  for (const code of statusCodes) {
    const resp = raw[code] as Record<string, unknown>;
    const content = resp?.content as Record<string, Record<string, unknown>> | undefined;
    if (content) {
      const jsonContent = content["application/json"] || Object.values(content)[0];
      if (jsonContent?.schema) return jsonContent.schema as Record<string, unknown>;
    }
  }

  return null;
}

function schemaToRows(schema: Record<string, unknown> | null | undefined): FieldRow[] {
  const inner = extractJsonSchema(schema);
  if (!inner) return [];
  const props = inner.properties as Record<string, Record<string, unknown>> | undefined;
  if (!props) return [];
  const required: string[] = (inner.required as string[]) || [];
  let idx = 0;
  return Object.entries(props).map(([name, def]) => ({
    key: String(idx++),
    name,
    type: String(def.type || "string"),
    required: required.includes(name),
    description: String(def.description || ""),
    example: String(def.example || ""),
  }));
}

/** Convert FieldRow[] back to OpenAPI schema */
function rowsToSchema(rows: FieldRow[]): Record<string, unknown> {
  const properties: Record<string, Record<string, unknown>> = {};
  const required: string[] = [];
  for (const r of rows) {
    if (!r.name.trim()) continue;
    properties[r.name] = { type: r.type };
    if (r.description) properties[r.name].description = r.description;
    if (r.example) properties[r.name].example = r.example;
    if (r.required) required.push(r.name);
  }
  return { type: "object", properties, required };
}

interface Props {
  endpoint: Endpoint;
  open: boolean;
  onClose: () => void;
  onSaved: () => void;
}

export function EndpointSchemaEditModal({ endpoint, open, onClose, onSaved }: Props) {
  const [reqRows, setReqRows] = useState<FieldRow[]>([]);
  const [respRows, setRespRows] = useState<FieldRow[]>([]);
  const [saving, setSaving] = useState(false);

  useEffect(() => {
    if (open) {
      setReqRows(schemaToRows(endpoint.request_schema));
      setRespRows(schemaToRows(endpoint.response_schema));
    }
  }, [open, endpoint]);

  const handleSave = async () => {
    setSaving(true);
    try {
      await updateEndpoint(endpoint.id, {
        request_schema: rowsToSchema(reqRows),
        response_schema: rowsToSchema(respRows),
      });
      message.success("Schema 已更新");
      onSaved();
      onClose();
    } catch {
      message.error("保存失败");
    } finally {
      setSaving(false);
    }
  };

  const addRow = (rows: FieldRow[], setRows: (r: FieldRow[]) => void) => {
    setRows([...rows, { key: String(Date.now()), name: "", type: "string", required: false, description: "", example: "" }]);
  };

  const updateRow = (rows: FieldRow[], setRows: (r: FieldRow[]) => void, key: string, patch: Partial<FieldRow>) => {
    setRows(rows.map((r) => (r.key === key ? { ...r, ...patch } : r)));
  };

  const deleteRow = (rows: FieldRow[], setRows: (r: FieldRow[]) => void, key: string) => {
    setRows(rows.filter((r) => r.key !== key));
  };

  const columns = (rows: FieldRow[], setRows: (r: FieldRow[]) => void) => [
    { title: "字段名", dataIndex: "name", width: 140,
      render: (_: unknown, r: FieldRow) => (
        <Input size="small" value={r.name} placeholder="fieldName"
          onChange={(e) => updateRow(rows, setRows, r.key, { name: e.target.value })} />
      ),
    },
    { title: "类型", dataIndex: "type", width: 110,
      render: (_: unknown, r: FieldRow) => (
        <Select size="small" value={r.type} onChange={(v) => updateRow(rows, setRows, r.key, { type: v })}
          style={{ width: 100 }} options={FIELD_TYPES.map((t) => ({ value: t, label: t }))} />
      ),
    },
    { title: "必填", dataIndex: "required", width: 60,
      render: (_: unknown, r: FieldRow) => (
        <Switch size="small" checked={r.required} onChange={(v) => updateRow(rows, setRows, r.key, { required: v })} />
      ),
    },
    { title: "描述", dataIndex: "description", width: 150,
      render: (_: unknown, r: FieldRow) => (
        <Input size="small" value={r.description} placeholder="描述"
          onChange={(e) => updateRow(rows, setRows, r.key, { description: e.target.value })} />
      ),
    },
    { title: "示例", dataIndex: "example", width: 120,
      render: (_: unknown, r: FieldRow) => (
        <Input size="small" value={r.example} placeholder="示例值"
          onChange={(e) => updateRow(rows, setRows, r.key, { example: e.target.value })} />
      ),
    },
    { title: "", width: 50,
      render: (_: unknown, r: FieldRow) => (
        <Popconfirm title="删除？" onConfirm={() => deleteRow(rows, setRows, r.key)}>
          <Button size="small" danger icon={<DeleteOutlined />} />
        </Popconfirm>
      ),
    },
  ];

  const tabContent = (rows: FieldRow[], setRows: (r: FieldRow[]) => void) => (
    <div>
      {rows.length === 0 && <p className="muted" style={{ textAlign: "center", padding: 24 }}>暂无字段，点击下方按钮新增</p>}
      <Table<FieldRow> dataSource={rows} rowKey="key" pagination={false} size="small"
        columns={columns(rows, setRows)} scroll={{ x: 700 }}
        locale={{ emptyText: "暂无字段" }} />
      <Button type="dashed" icon={<PlusOutlined />} onClick={() => addRow(rows, setRows)}
        style={{ marginTop: 12, width: "100%" }}>
        新增字段
      </Button>
    </div>
  );

  return (
    <Modal title={`编辑 Schema — ${endpoint.method} ${endpoint.path}`}
      open={open} onOk={handleSave} onCancel={onClose}
      okText="保存" cancelText="取消" confirmLoading={saving}
      destroyOnClose width={860}>
      <Tabs items={[
        { key: "request", label: "Request Schema", children: tabContent(reqRows, setReqRows) },
        { key: "response", label: "Response Schema", children: tabContent(respRows, setRespRows) },
      ]} />
    </Modal>
  );
}
