import { useEffect, useState } from "react";
import { useParams, Link } from "react-router-dom";
import { Table, Button, Input, Select, Space, Card, Tag, message } from "antd";
import { PlayCircleOutlined } from "@ant-design/icons";
import { listTestRuns, createTestRun, getRunResults, getTestRun } from "../api/testRuns";
import { listEnvironments } from "../api/environments";
import { listTestSuites } from "../api/testSuites";
import type { TestRun, TestResult } from "../types/models";
import { StatusBadge, Loading, ErrorBlock, Empty } from "../components";
import { formatDateTime } from "../utils/labels";

interface RunList extends TestRun { results?: never }

export function TestRunList() {
  const { projectId } = useParams<{ projectId: string }>();
  const pid = Number(projectId);
  const [data, setData] = useState<RunList[] | null>(null);
  const [envs, setEnvs] = useState<{ id: number; name: string }[]>([]);
  const [suites, setSuites] = useState<{ id: number; name: string }[]>([]);
  const [error, setError] = useState<string | null>(null);
  const [form, setForm] = useState({ name: "", environment_id: 0, suite_id: 0 });

  const load = () => {
    Promise.all([listTestRuns(pid), listEnvironments(pid), listTestSuites(pid)])
      .then(([r, e, s]) => { setData(r); setEnvs(e); setSuites(s); })
      .catch((e) => setError(e.message));
  };
  useEffect(load, [pid]);

  const handleRun = async () => {
    if (!form.name) return;
    const payload: Record<string, unknown> = { name: form.name, trigger_type: "manual" };
    if (form.environment_id) payload.environment_id = form.environment_id;
    if (form.suite_id) payload.suite_id = form.suite_id;
    await createTestRun(pid, payload);
    message.success("运行已创建");
    load();
  };

  if (error) return <ErrorBlock message={error} onRetry={load} />;
  if (!data) return <Loading />;

  return (
    <div>
      <div style={{ marginBottom: 24 }}>
        <h1 style={{ fontSize: 24, fontWeight: 700, color: "#2e1065", margin: "0 0 8px" }}>测试执行</h1>
        <p style={{ color: "#7c3aed", margin: 0 }}>创建并执行测试运行。选择环境和套件后启动，异步执行并记录每一步结果。</p>
      </div>

      <Card title="新建执行" style={{ marginBottom: 20, borderRadius: 14, boxShadow: "0 4px 20px rgba(124, 58, 237, 0.08)" }}>
        <Space wrap>
          <Input placeholder="执行名称" value={form.name} onChange={(e) => setForm({ ...form, name: e.target.value })} style={{ width: 200 }} />
          <Select placeholder="选择环境" style={{ width: 180 }} value={form.environment_id || undefined}
            onChange={(v) => setForm({ ...form, environment_id: v ?? 0 })} allowClear
            options={envs.map((e) => ({ value: e.id, label: e.name }))} />
          <Select placeholder="选择套件（可选）" style={{ width: 180 }} value={form.suite_id || undefined}
            onChange={(v) => setForm({ ...form, suite_id: v ?? 0 })} allowClear
            options={suites.map((s) => ({ value: s.id, label: s.name }))} />
          <Button type="primary" icon={<PlayCircleOutlined />} onClick={handleRun}>执行</Button>
        </Space>
      </Card>

      {data.length === 0 ? <Empty message="暂无执行记录" /> : (
        <div style={{ background: "#fff", borderRadius: 14, boxShadow: "0 4px 20px rgba(124, 58, 237, 0.08)" }}>
          <Table<RunList>
            dataSource={data} rowKey="id" pagination={{ pageSize: 15 }}
            columns={[
              { title: "名称", dataIndex: "name", render: (v, r) => <Link to={`test-runs/${r.id}`} style={{ fontWeight: 600, color: "#7c3aed" }}>{v}</Link> },
              { title: "状态", dataIndex: "status", width: 100, render: (v: string) => <StatusBadge status={v} /> },
              { title: "通过", dataIndex: "passed_count", width: 60, render: (v: number) => <span style={{ color: "#10b981", fontWeight: 600 }}>{v}</span> },
              { title: "失败", dataIndex: "failed_count", width: 60, render: (v: number) => v > 0 ? <span style={{ color: "#ef4444", fontWeight: 600 }}>{v}</span> : v },
              { title: "错误", dataIndex: "error_count", width: 60 },
              { title: "时间", dataIndex: "started_at", width: 170, render: (v: string | null) => formatDateTime(v) },
            ]}
          />
        </div>
      )}
    </div>
  );
}

export function TestRunDetail() {
  const { projectId, runId } = useParams<{ projectId: string; runId: string }>();
  const pid = Number(projectId);
  const rid = Number(runId);
  const [run, setRun] = useState<TestRun | null>(null);
  const [results, setResults] = useState<TestResult[]>([]);
  const [error, setError] = useState<string | null>(null);

  const load = () => {
    Promise.all([getTestRun(rid), getRunResults(rid)])
      .then(([r, rs]) => { setRun(r); setResults(rs); })
      .catch((e) => setError(e.message));
  };
  useEffect(load, [rid]);

  if (error) return <ErrorBlock message={error} onRetry={load} />;
  if (!run) return <Loading />;

  return (
    <div>
      <Link to={`/projects/${pid}/test-runs`} style={{ display: "inline-block", marginBottom: 16 }}>← 返回</Link>
      <h1 style={{ fontSize: 24, fontWeight: 700, color: "#2e1065", margin: "0 0 8px" }}>{run.name}</h1>
      <Space style={{ marginBottom: 20 }}>
        <StatusBadge status={run.status} />
        <Tag>总数 {run.total_count}</Tag>
        <Tag color="success">通过 {run.passed_count}</Tag>
        <Tag color="error">失败 {run.failed_count}</Tag>
        <Tag>错误 {run.error_count}</Tag>
        <Tag>跳过 {run.skipped_count}</Tag>
      </Space>

      <h2 style={{ fontSize: 18, fontWeight: 600, color: "#2e1065", marginBottom: 12 }}>结果（{results.length}）</h2>
      {results.map((r) => (
        <Card key={r.id} size="small" style={{ marginBottom: 10, borderRadius: 12, boxShadow: "0 2px 12px rgba(124, 58, 237, 0.05)" }}>
          <Space wrap>
            <StatusBadge status={r.status} />
            <span>用例 #{r.test_case_id}</span>
            {r.response_status_code && <Tag>HTTP {r.response_status_code}</Tag>}
            {r.response_time_ms && <span>{r.response_time_ms.toFixed(0)}ms</span>}
          </Space>
          {r.error_message && <p style={{ color: "#ef4444", marginTop: 4 }}>{r.error_message}</p>}
          {r.assertion_results?.length > 0 && (
            <div style={{ marginTop: 8 }}>
              {r.assertion_results.map((a, i) => (
                <Tag key={i} color={a.passed ? "success" : "error"} style={{ marginBottom: 4 }}>[{a.type}] {a.message}</Tag>
              ))}
            </div>
          )}
        </Card>
      ))}
    </div>
  );
}
