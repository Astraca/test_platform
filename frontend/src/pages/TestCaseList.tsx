import { useEffect, useState } from "react";
import { useParams, Link } from "react-router-dom";
import { Table, Button, Select, Space, Popconfirm, message } from "antd";
import { PlusOutlined } from "@ant-design/icons";
import { listTestCases, createTestCase, deleteTestCase, approveTestCase, disableTestCase } from "../api/testCases";
import { listEndpoints } from "../api/endpoints";
import type { TestCase, Endpoint } from "../types/models";
import { StatusBadge, Loading, ErrorBlock, Empty } from "../components";
import { sourceLabel, caseTypeLabel } from "../utils/labels";

export function TestCaseList() {
  const { projectId } = useParams<{ projectId: string }>();
  const pid = Number(projectId);
  const [data, setData] = useState<TestCase[] | null>(null);
  const [eps, setEps] = useState<Endpoint[]>([]);
  const [error, setError] = useState<string | null>(null);
  const [filter, setFilter] = useState({ status: "", source: "", case_type: "" });

  const load = () => {
    const params: Record<string, string> = {};
    if (filter.status) params.status = filter.status;
    if (filter.source) params.source = filter.source;
    if (filter.case_type) params.case_type = filter.case_type;
    Promise.all([listTestCases(pid, params), listEndpoints(pid)])
      .then(([c, e]) => { setData(c); setEps(e); }).catch((e) => setError(e.message));
  };
  useEffect(load, [pid, filter]);

  const handleCreate = async () => {
    const name = prompt("用例名称：");
    if (!name) return;
    await createTestCase(pid, { name, case_type: "api", source: "manual", steps: [{ step_order: 1, name: "步骤 1", method: "GET", path: "/" }] });
    message.success("用例已创建");
    load();
  };

  const getEp = (id: number | null) => {
    const ep = eps.find((e) => e.id === id);
    return ep ? <code>{ep.method} {ep.path}</code> : "-";
  };

  if (error) return <ErrorBlock message={error} onRetry={load} />;
  if (!data) return <Loading />;

  return (
    <div>
      <div style={{ marginBottom: 24, display: "flex", justifyContent: "space-between", alignItems: "flex-start" }}>
        <div>
          <h1 style={{ fontSize: 24, fontWeight: 700, color: "#2e1065", margin: "0 0 8px" }}>测试用例</h1>
          <p style={{ color: "#7c3aed", margin: 0 }}>管理接口测试用例和流程测试用例。AI 生成的用例默认为"待审核"状态。</p>
        </div>
        <Button type="primary" icon={<PlusOutlined />} onClick={handleCreate}>新建用例</Button>
      </div>

      <Space wrap style={{ marginBottom: 16 }}>
        <Select placeholder="全部状态" allowClear style={{ width: 130 }} value={filter.status || undefined}
          onChange={(v) => setFilter({ ...filter, status: v || "" })}
          options={["draft","pending_review","approved","disabled"].map((s) => ({ value: s, label: s }))} />
        <Select placeholder="全部来源" allowClear style={{ width: 130 }} value={filter.source || undefined}
          onChange={(v) => setFilter({ ...filter, source: v || "" })}
          options={["manual","ai_generated","imported","testpack"].map((s) => ({ value: s, label: sourceLabel(s) }))} />
      </Space>

      {data.length === 0 ? <Empty message="暂无用例" /> : (
        <div style={{ background: "#fff", borderRadius: 14, boxShadow: "0 4px 20px rgba(124, 58, 237, 0.08)" }}>
          <Table<TestCase>
            dataSource={data} rowKey="id" pagination={{ pageSize: 20 }}
            columns={[
              { title: "名称", dataIndex: "name", render: (v, r) => <Link to={`test-cases/${r.id}`} style={{ fontWeight: 600, color: "#7c3aed" }}>{v}</Link> },
              { title: "状态", dataIndex: "status", width: 110, render: (v: string) => <StatusBadge status={v} /> },
              { title: "来源", dataIndex: "source", width: 90, render: (v: string) => sourceLabel(v) },
              { title: "类型", dataIndex: "case_type", width: 90, render: (v: string) => caseTypeLabel(v) },
              { title: "接口", width: 160, render: (_, r) => getEp(r.endpoint_id) },
              { title: "步骤", dataIndex: "steps", width: 60, render: (v: unknown[]) => v?.length ?? 0 },
              {
                title: "操作", width: 180,
                render: (_, r) => (
                  <Space size="small">
                    {r.status === "pending_review" && <Button size="small" onClick={() => approveTestCase(r.id).then(load)}>审核</Button>}
                    {r.status === "approved" && <Button size="small" onClick={() => disableTestCase(r.id).then(load)}>禁用</Button>}
                    <Popconfirm title="确定删除？" onConfirm={() => deleteTestCase(r.id).then(load)}>
                      <Button danger size="small">删除</Button>
                    </Popconfirm>
                  </Space>
                ),
              },
            ]}
          />
        </div>
      )}
    </div>
  );
}
