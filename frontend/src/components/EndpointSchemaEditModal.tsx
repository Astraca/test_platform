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
/** Deep-search for the first {type:object, properties:{...}} inside any nested structure */
function findObjectSchema(obj: unknown, depth = 0): Record<string, unknown> | null {
  if (!obj || typeof obj !== "object" || depth > 8) return null;
  const o = obj as Record<string, unknown>;

  // Direct JSON Schema
  if (o.type === "object" && o.properties && typeof o.properties === "object") return o;

  // Recurse into common wrapper keys (including new standardized format)
  for (const key of ["body", "schema", "items", "content", "requestBody", "responses"]) {
    const v = o[key];
    if (v && typeof v === "object") {
      const found = findObjectSchema(v, depth + 1);
      if (found) return found;
    }
  }

  // Check if this object has numeric keys (like "200") → response wrapper
  const keys = Object.keys(o);
  const numericKeys = keys.filter((k) => /^\d/.test(k));
  for (const k of numericKeys) {
    const found = findObjectSchema(o[k], depth + 1);
    if (found) return found;
  }

  // Recurse into any sub-object that might contain a schema
  for (const [k, v] of Object.entries(o)) {
    if (v && typeof v === "object" && !Array.isArray(v) && !numericKeys.includes(k)) {
      const found = findObjectSchema(v, depth + 1);
      if (found) return found;
    }
  }

  return null;
}

/** Build FieldRows from parameters (array or standardized {path:{}, query:{}} format) */
function paramsToRows(raw: Record<string, unknown> | null | undefined): FieldRow[] {
  if (!raw || typeof raw !== "object") return [];

  // New standardized format: { parameters: { path: {...}, query: {...} } }
  const params = (raw as Record<string, unknown>).parameters;
  if (params && typeof params === "object" && !Array.isArray(params)) {
    const rows: FieldRow[] = [];
    let idx = 0;
    for (const [, locMap] of Object.entries(params as Record<string, Record<string, unknown>>)) {
      if (!locMap || typeof locMap !== "object") continue;
      for (const [name, def] of Object.entries(locMap)) {
        const d = (def || {}) as Record<string, unknown>;
        rows.push({
          key: String(idx++),
          name,
          type: String((d.schema as Record<string, unknown> | undefined)?.type || "string"),
          required: Boolean(d.required),
          description: String(d.description || ""),
          example: String(d.example || ""),
        });
      }
    }
    if (rows.length > 0) return rows;
  }

  // Old format: { parameters: [...] }
  const arr = (raw as Record<string, unknown>).parameters;
  if (!Array.isArray(arr)) return [];
  let idx = 0;
  return arr
    .filter((p: Record<string, unknown>) => p && p.name && p.in !== "header")
    .map((p: Record<string, unknown>) => {
      const schema = (p.schema || {}) as Record<string, unknown>;
      return {
        key: String(idx++),
        name: String(p.name || ""),
        type: String(schema.type || "string"),
        required: Boolean(p.required),
        description: String(p.description || ""),
        example: String(schema.example || p.example || ""),
      };
    });
}

function schemaToRows(schema: Record<string, unknown> | null | undefined): FieldRow[] {
  if (!schema || typeof schema !== "object") return [];

  // Try to find a JSON Schema anywhere in the structure
  const inner = findObjectSchema(schema);
  if (inner) {
    const props = inner.properties as Record<string, Record<string, unknown>> | undefined;
    if (props) {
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
  }

  // Fallback: try extracting OpenAPI parameters
  return paramsToRows(schema);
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
      render: (_: unknown, r: FieldRow) =>
        r.name.trim() ? (
          <Popconfirm title="删除？" onConfirm={() => deleteRow(rows, setRows, r.key)}>
            <Button size="small" danger icon={<DeleteOutlined />} />
          </Popconfirm>
        ) : (
          <Button size="small" danger icon={<DeleteOutlined />}
            onClick={() => deleteRow(rows, setRows, r.key)} />
        ),
    },
  ];

  const tabContent = (rows: FieldRow[], setRows: (r: FieldRow[]) => void) => (
    <div>
      {rows.length === 0 && (
        <p className="muted" style={{ textAlign: "center", padding: 24 }}>
          暂无字段 — 导入的 OpenAPI 中可能未包含 JSON Schema 定义，或该接口为 GET 请求无请求体。
          <br />
          点击下方按钮可手动添加字段。
        </p>
      )}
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
    <Modal title="编辑 Schema" open={open} onOk={handleSave} onCancel={onClose}
      okText="保存" cancelText="取消" confirmLoading={saving}
      destroyOnClose width={860}>
      <div style={{ marginBottom: 16, display: "flex", gap: 8, alignItems: "center" }}>
        <code style={{ background: methodColor(endpoint.method), color: "#fff", padding: "3px 10px", borderRadius: 6, fontWeight: 700, fontSize: 13 }}>
          {endpoint.method}
        </code>
        <code style={{ background: "#f0edff", color: "#6F5ED6", padding: "3px 10px", borderRadius: 6, fontSize: 13 }}>
          {endpoint.path}
        </code>
      </div>
      <Tabs items={[
        { key: "request", label: "请求 Schema", children: tabContent(reqRows, setReqRows) },
        { key: "response", label: "响应 Schema", children: tabContent(respRows, setRespRows) },
      ]} />
    </Modal>
  );

function methodColor(m: string): string {
  const map: Record<string, string> = { GET: "#059669", POST: "#3b82f6", PUT: "#d97706", PATCH: "#8b5cf6", DELETE: "#ef4444" };
  return map[m] || "#6b7280";
}
}
