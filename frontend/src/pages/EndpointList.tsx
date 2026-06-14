import { useEffect, useState } from "react";
import { useParams } from "react-router-dom";
import { Table, Select, Button, Card, message, Space } from "antd";
import { ImportOutlined } from "@ant-design/icons";
import { listEndpoints, importApiSpec } from "../api/endpoints";
import type { Endpoint } from "../types/models";
import { Loading, ErrorBlock, Empty } from "../components";

const METHODS = ["GET", "POST", "PUT", "PATCH", "DELETE"];

export function EndpointList() {
  const { projectId } = useParams<{ projectId: string }>();
  const pid = Number(projectId);
  const [data, setData] = useState<Endpoint[] | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [filter, setFilter] = useState({ method: "", tag: "" });
  const [showImport, setShowImport] = useState(false);
  const [specContent, setSpecContent] = useState("");

  const load = () => {
    const params: Record<string, string> = {};
    if (filter.method) params.method = filter.method;
    if (filter.tag) params.tag = filter.tag;
    listEndpoints(pid, params).then(setData).catch((e) => setError(e.message));
  };
  useEffect(load, [pid, filter]);

  const handleImport = async () => {
    if (!specContent.trim()) return;
    const isJson = specContent.trim().startsWith("{");
    await importApiSpec(pid, { name: "导入的接口文档", spec_type: isJson ? "openapi_json" : "openapi_yaml", raw_content: specContent });
    setSpecContent("");
    setShowImport(false);
    message.success("导入成功");
    load();
  };

  if (error) return <ErrorBlock message={error} onRetry={load} />;
  if (!data) return <Loading />;

  return (
    <div>
      <div style={{ marginBottom: 24, display: "flex", justifyContent: "space-between", alignItems: "flex-start" }}>
        <div>
          <h1 style={{ fontSize: 24, fontWeight: 700, color: "#2e1065", margin: "0 0 8px" }}>接口资产</h1>
          <p style={{ color: "#7c3aed", margin: 0 }}>被测系统的 API 接口列表。导入 OpenAPI 文档可自动生成接口资产。</p>
        </div>
        <Button type="primary" icon={<ImportOutlined />} onClick={() => setShowImport(!showImport)}>导入 OpenAPI</Button>
      </div>

      {showImport && (
        <Card title="导入 OpenAPI 文档" style={{ marginBottom: 16, borderRadius: 14, boxShadow: "0 4px 20px rgba(124, 58, 237, 0.08)" }}>
          <textarea rows={6} style={{ width: "100%", borderRadius: 8, border: "1px solid #ddd6fe", padding: 12, fontFamily: "monospace" }}
            value={specContent} onChange={(e) => setSpecContent(e.target.value)} placeholder="粘贴 OpenAPI JSON 或 YAML 内容..." />
          <Button type="primary" onClick={handleImport} style={{ marginTop: 12 }}>导入</Button>
        </Card>
      )}

      <Space style={{ marginBottom: 16 }}>
        <Select placeholder="全部方法" allowClear style={{ width: 130 }} value={filter.method || undefined}
          onChange={(v) => setFilter({ ...filter, method: v || "" })} options={METHODS.map((m) => ({ value: m, label: m }))} />
      </Space>

      {data.length === 0 ? <Empty message="暂无接口，请导入 OpenAPI 文档" /> : (
        <div style={{ background: "#fff", borderRadius: 14, boxShadow: "0 4px 20px rgba(124, 58, 237, 0.08)" }}>
          <Table<Endpoint>
            dataSource={data} rowKey="id" pagination={{ pageSize: 20 }}
            columns={[
              { title: "方法", dataIndex: "method", width: 80, render: (v: string) => <code style={{ color: "#7c3aed", fontWeight: 600 }}>{v}</code> },
              { title: "路径", dataIndex: "path", render: (v: string) => <code>{v}</code> },
              { title: "摘要", dataIndex: "summary", width: 200, render: (v: string | null) => v || "-" },
              { title: "标签", dataIndex: "tags", width: 160, render: (v: string[]) => (v || []).join(", ") || "-" },
              { title: "启用", dataIndex: "enabled", width: 70, render: (v: boolean) => v ? "✓" : "✗" },
            ]}
          />
        </div>
      )}
    </div>
  );
}
