import { useEffect, useState } from "react";
import { useParams, Link } from "react-router-dom";
import { Table, Button, Input, Select, Space, Tag, message } from "antd";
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
      .then(([r, e, s]) => { setData(r); setEnvs(e); setSuites(s.items); })
      .catch((e) => setError(e.message));
  };
  useEffect(load, [pid]);

  const handleRun = async () => {
    if (!form.name.trim()) {
      message.warning("请输入执行名称");
      return;
    }
    const payload: Record<string, unknown> = { name: form.name.trim(), trigger_type: "manual" };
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
        <h1 className="page-title">测试执行</h1>
        <p className="page-subtitle">创建并执行测试运行。选择环境和套件后启动，异步执行并记录每一步结果。</p>
      </div>

      <div className="soft-toolbar" style={{ marginBottom: 20 }}>
        <Space wrap>
          <Input allowClear placeholder="执行名称" value={form.name}
            onChange={(e) => setForm({ ...form, name: e.target.value })}
            onPressEnter={handleRun} style={{ width: 200 }} />
          <Select placeholder="选择环境" style={{ width: 180 }} value={form.environment_id || undefined}
            onChange={(v) => setForm({ ...form, environment_id: v ?? 0 })} allowClear
            options={envs.map((e) => ({ value: e.id, label: e.name }))} />
          <Select placeholder="选择套件（可选）" style={{ width: 180 }} value={form.suite_id || undefined}
            onChange={(v) => setForm({ ...form, suite_id: v ?? 0 })} allowClear
            options={suites.map((s) => ({ value: s.id, label: s.name }))} />
          <Button type="primary" icon={<PlayCircleOutlined />} onClick={handleRun}>执行</Button>
        </Space>
      </div>

      {data.length === 0 ? <Empty message="暂无执行记录" /> : (
        <div className="soft-card" style={{ padding: 0 }}>
          <Table<RunList> dataSource={data} rowKey="id" pagination={{ defaultPageSize: 5, pageSizeOptions: [5, 10, 15], showSizeChanger: true, showTotal: (t: number) => `共 ${t} 条` }}
            columns={[
              { title: "名称", dataIndex: "name", render: (v, r) => <Link to={`test-runs/${r.id}`} style={{ fontWeight: 600, color: "#6F5ED6" }}>{v}</Link> },
              { title: "状态", dataIndex: "status", width: 100, render: (v: string) => <StatusBadge status={v} /> },
              { title: "通过", dataIndex: "passed_count", width: 60, render: (v: number) => <span style={{ color: "#5BB98C", fontWeight: 600 }}>{v}</span> },
              { title: "失败", dataIndex: "failed_count", width: 60, render: (v: number) => v > 0 ? <span style={{ color: "#E76F7A", fontWeight: 600 }}>{v}</span> : v },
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
      <h1 className="page-title">{run.name}</h1>
      <Space style={{ margin: "8px 0 20px" }}>
        <StatusBadge status={run.status} />
        <Tag>总数 {run.total_count}</Tag>
        <Tag color="success">通过 {run.passed_count}</Tag>
        <Tag color="error">失败 {run.failed_count}</Tag>
        <Tag>错误 {run.error_count}</Tag>
        <Tag>跳过 {run.skipped_count}</Tag>
      </Space>

      <h2 style={{ fontSize: 18, fontWeight: 600, color: "#2F2B3F", marginBottom: 12 }}>结果（{results.length}）</h2>
      {results.map((r) => (
        <div key={r.id} className="soft-card" style={{ marginBottom: 12, padding: 16 }}>
          <Space wrap>
            <StatusBadge status={r.status} />
            <span>用例 #{r.test_case_id}</span>
            {r.response_status_code && <Tag>HTTP {r.response_status_code}</Tag>}
            {r.response_time_ms && <span>{r.response_time_ms.toFixed(0)}ms</span>}
          </Space>
          {r.error_message && <p style={{ color: "#E76F7A", marginTop: 4 }}>{r.error_message}</p>}
          {r.assertion_results?.length > 0 && (
            <div style={{ marginTop: 8 }}>
              {r.assertion_results.map((a, i) => (
                <Tag key={i} color={a.passed ? "success" : "error"} style={{ marginBottom: 4 }}>[{a.type}] {a.message}</Tag>
              ))}
            </div>
          )}
        </div>
      ))}
    </div>
  );
}
