import { useEffect, useState, useMemo } from "react";
import { useParams } from "react-router-dom";
import { Table, Button, Input, Select, Space, Tag, Tooltip, message, Drawer, Descriptions } from "antd";
import { PlayCircleOutlined, EyeOutlined } from "@ant-design/icons";
import { listTestRuns, createTestRun, getTestRun, getRunResults } from "../api/testRuns";
import { listEnvironments } from "../api/environments";
import { listTestSuites } from "../api/testSuites";
import type { TestRun, TestResult, Environment, TestSuite } from "../types/models";
import { ErrorBlock, Empty } from "../components";
import { formatDateTime } from "../utils/labels";
import { filterByKeyword } from "../utils/search";

const RUNNER_READY = false;

const RUN_STATUS_STYLE: Record<string, { bg: string; color: string; label: string }> = {
  pending: { bg: "#F1F1F4", color: "#8B8797", label: "等待中" },
  running: { bg: "#F0EDFF", color: "#6F5ED6", label: "运行中" },
  passed: { bg: "#EAF8F1", color: "#2F8F66", label: "通过" },
  failed: { bg: "#FFECEF", color: "#D94A5D", label: "失败" },
  error: { bg: "#FFF4DE", color: "#B7791F", label: "错误" },
  canceled: { bg: "#F1F1F4", color: "#8B8797", label: "已取消" },
  skipped: { bg: "#F2F0FA", color: "#6D6780", label: "跳过" },
};

function runStatusTag(status: string) {
  const s = RUN_STATUS_STYLE[status] ?? { bg: "#F1F1F4", color: "#8B8797", label: status };
  return <Tag style={{ background: s.bg, color: s.color, border: "none", borderRadius: 6, fontWeight: 500, padding: "1px 10px" }}>{s.label}</Tag>;
}

export function TestRunList() {
  const { projectId } = useParams<{ projectId: string }>();
  const pid = Number(projectId);
  const [data, setData] = useState<TestRun[]>([]);
  const [envs, setEnvs] = useState<Environment[]>([]);
  const [suites, setSuites] = useState<TestSuite[]>([]);
  const [error, setError] = useState<string | null>(null);
  const [loading, setLoading] = useState(true);
  const [form, setForm] = useState({ name: "", environment_id: 0, suite_id: 0 });
  const [keyword, setKeyword] = useState("");
  const [filterStatus, setFilterStatus] = useState("");

  // Detail drawer
  const [detailOpen, setDetailOpen] = useState(false);
  const [detailRun, setDetailRun] = useState<TestRun | null>(null);
  const [detailResults, setDetailResults] = useState<TestResult[]>([]);

  const load = () => {
    setLoading(true);
    Promise.all([listTestRuns(pid), listEnvironments(pid), listTestSuites(pid, { page: "1", page_size: "200" })])
      .then(([r, e, s]) => {
        setData(r);
        setEnvs(e);
        setSuites(s.items.filter((s: TestSuite) => s.status !== "disabled"));
        // Auto-select default env
        const defaultEnv = e.find((env: Environment) => env.is_default);
        if (defaultEnv && form.environment_id === 0) {
          setForm((f) => ({ ...f, environment_id: defaultEnv.id }));
        }
        setError(null);
      })
      .catch((e) => setError(e.message))
      .finally(() => setLoading(false));
  };
  useEffect(load, [pid]);

  const activeSuites = useMemo(() => suites.filter((s) => s.status !== "disabled"), [suites]);

  const canRun =
    RUNNER_READY &&
    form.name.trim().length > 0 &&
    form.environment_id > 0 &&
    form.suite_id > 0;

  const runTooltip = !RUNNER_READY
    ? "测试执行器尚未接入，暂不能执行"
    : !form.name.trim()
    ? "请输入执行名称"
    : form.environment_id === 0
    ? "请选择测试环境"
    : form.suite_id === 0
    ? "请选择测试套件"
    : envs.length === 0
    ? "请先创建测试环境"
    : activeSuites.length === 0
    ? "暂无可执行套件"
    : "创建并执行测试";

  const handleRun = async () => {
    if (!canRun) { message.warning(runTooltip); return; }
    const payload: Record<string, unknown> = { name: form.name.trim(), trigger_type: "manual" };
    if (form.environment_id) payload.environment_id = form.environment_id;
    if (form.suite_id) payload.suite_id = form.suite_id;
    try {
      await createTestRun(pid, payload);
      message.success("执行已创建");
      load();
    } catch (e) {
      message.error(`创建失败：${(e as Error).message}`);
    }
  };

  const openDetail = async (r: TestRun) => {
    try {
      const [run, results] = await Promise.all([getTestRun(r.id), getRunResults(r.id)]);
      setDetailRun(run);
      setDetailResults(results);
      setDetailOpen(true);
    } catch (e) {
      message.error(`加载失败：${(e as Error).message}`);
    }
  };

  // Filter logic
  const filteredData = useMemo(() => {
    let items = filterByKeyword(data, keyword, (r) => [
      r.name, r.environment_name ?? "", r.suite_name ?? "", r.status,
    ]);
    if (filterStatus) items = items.filter((r) => r.status === filterStatus);
    return items;
  }, [data, keyword, filterStatus]);

  if (error) return <ErrorBlock message={error} onRetry={load} />;

  return (
    <div>
      <div style={{ marginBottom: 24 }}>
        <h1 className="page-title">测试执行</h1>
        <p className="page-subtitle">创建并执行测试运行。选择环境和套件后启动，按序执行并记录每一步结果。</p>
      </div>

      {/* Execution controls */}
      <div className="soft-toolbar" style={{ marginBottom: 20 }}>
        <Space wrap>
          <Input allowClear placeholder="执行名称" value={form.name}
            onChange={(e) => setForm({ ...form, name: e.target.value })} style={{ width: 200 }} />
          <Select placeholder={envs.length === 0 ? "请先创建测试环境" : "选择环境"} style={{ width: 180 }}
            value={form.environment_id || undefined}
            onChange={(v) => setForm({ ...form, environment_id: v ?? 0 })}
            disabled={envs.length === 0}
            options={envs.map((e) => ({ value: e.id, label: <span>{e.name}{e.is_default ? <Tag style={{ marginLeft: 6, fontSize: 10 }} color="purple">默认</Tag> : null}</span> }))} />
          <Select placeholder={activeSuites.length === 0 ? "暂无可执行套件" : "选择套件"} style={{ width: 240 }}
            value={form.suite_id || undefined}
            onChange={(v) => setForm({ ...form, suite_id: v ?? 0 })}
            disabled={activeSuites.length === 0}
            options={activeSuites.map((s) => ({ value: s.id, label: `${s.name}（${s.case_count} 个用例）` }))} />
          <Tooltip title={runTooltip}>
            <Button type="primary" icon={<PlayCircleOutlined />} onClick={handleRun} disabled={!canRun}>执行</Button>
          </Tooltip>
        </Space>
      </div>

      {/* Filter */}
      <div style={{ marginBottom: 16, display: "flex", gap: 12, flexWrap: "wrap", justifyContent: "flex-end" }}>
        <Input allowClear placeholder="搜索执行名称…" value={keyword}
          onChange={(e) => setKeyword(e.target.value)} style={{ width: 220 }} />
        <Select placeholder="全部状态" allowClear style={{ width: 130 }}
          value={filterStatus || undefined} onChange={(v) => setFilterStatus(v ?? "")}
          options={Object.entries(RUN_STATUS_STYLE).map(([k, v]) => ({ value: k, label: v.label }))} />
      </div>

      {/* Table */}
      {!loading && data.length === 0 ? (
        <Empty message="暂无执行记录" />
      ) : (
        <div className="soft-card" style={{ padding: 0 }}>
          <Table<TestRun> dataSource={filteredData} rowKey="id"
            pagination={{ defaultPageSize: 10, pageSizeOptions: [10, 20, 50], showSizeChanger: true, showTotal: (t: number) => `共 ${t} 条执行记录` }}
            columns={[
              {
                title: "名称", dataIndex: "name",
                render: (v: string, r: TestRun) => (
                  <a onClick={() => openDetail(r)} style={{ fontWeight: 600, color: "#6F5ED6", cursor: "pointer" }}>{v}</a>
                ),
              },
              { title: "环境", dataIndex: "environment_name", width: 120, render: (v: string | null) => v || "-" },
              { title: "套件", dataIndex: "suite_name", width: 140, render: (v: string | null) => v || "-" },
              { title: "状态", dataIndex: "status", width: 90, render: (v: string) => runStatusTag(v) },
              { title: "通过", dataIndex: "passed_count", width: 60, render: (v: number) => <span style={{ display: "block", color: "#2F8F66", fontWeight: 700, textAlign: "center" }}>{v}</span> },
              { title: "失败", dataIndex: "failed_count", width: 60, render: (v: number) => <span style={{ display: "block", color: v > 0 ? "#D94A5D" : "#9A94AD", fontWeight: 700, textAlign: "center" }}>{v}</span> },
              { title: "错误", dataIndex: "error_count", width: 60, render: (v: number) => <span style={{ display: "block", color: v > 0 ? "#B7791F" : "#9A94AD", fontWeight: 700, textAlign: "center" }}>{v}</span> },
              { title: "跳过", dataIndex: "skipped_count", width: 60, render: (v: number) => <span style={{ display: "block", color: v > 0 ? "#6D6780" : "#9A94AD", fontWeight: 700, textAlign: "center" }}>{v}</span> },
              { title: "开始时间", dataIndex: "started_at", width: 170, sorter: (a: TestRun, b: TestRun) => (a.started_at ?? "").localeCompare(b.started_at ?? ""),
                render: (v: string | null) => <code style={{ fontSize: 12, whiteSpace: "nowrap" }}>{formatDateTime(v)}</code> },
              {
                title: "操作", width: 60,
                render: (_: unknown, r: TestRun) => (
                  <Tooltip title="查看详情"><Button size="small" icon={<EyeOutlined />} onClick={() => openDetail(r)} /></Tooltip>
                ),
              },
            ]}
          />
        </div>
      )}

      {/* Detail Drawer */}
      <Drawer title={detailRun?.name || "执行详情"} open={detailOpen} onClose={() => setDetailOpen(false)} width={800} destroyOnClose>
        {detailRun && (
          <div>
            <Descriptions column={2} size="small" bordered style={{ marginBottom: 24 }}>
              <Descriptions.Item label="名称">{detailRun.name}</Descriptions.Item>
              <Descriptions.Item label="状态">{runStatusTag(detailRun.status)}</Descriptions.Item>
              <Descriptions.Item label="环境">{detailRun.environment_name || "-"}</Descriptions.Item>
              <Descriptions.Item label="套件">{detailRun.suite_name || "-"}</Descriptions.Item>
              <Descriptions.Item label="开始时间">{formatDateTime(detailRun.started_at)}</Descriptions.Item>
              <Descriptions.Item label="结束时间">{formatDateTime(detailRun.finished_at)}</Descriptions.Item>
            </Descriptions>

            <Space style={{ marginBottom: 20 }}>
              <Tag>总数 {detailRun.total_count}</Tag>
              <Tag color="success">通过 {detailRun.passed_count}</Tag>
              <Tag color="error">失败 {detailRun.failed_count}</Tag>
              <Tag color="warning">错误 {detailRun.error_count}</Tag>
              <Tag>跳过 {detailRun.skipped_count}</Tag>
            </Space>

            <h3 style={{ fontSize: 16, fontWeight: 600, color: "#2F2B3F", marginBottom: 12 }}>结果（{detailResults.length}）</h3>
            {detailResults.length === 0 ? (
              <Empty message="暂无执行结果" />
            ) : (
              detailResults.map((r) => (
                <div key={r.id} style={{ background: "#faf8ff", border: "1px solid #ebe7ff", borderRadius: 12, padding: 14, marginBottom: 10 }}>
                  <Space wrap>
                    {runStatusTag(r.status)}
                    <span>用例 #{r.test_case_id}</span>
                    {r.response_status_code && <Tag>HTTP {r.response_status_code}</Tag>}
                    {r.response_time_ms && <span style={{ fontSize: 12, color: "#6D6780" }}>{r.response_time_ms.toFixed(0)}ms</span>}
                  </Space>
                  {r.error_message && <p style={{ color: "#D94A5D", marginTop: 6, fontSize: 12 }}>{r.error_message}</p>}
                  {r.assertion_results?.length > 0 && (
                    <div style={{ marginTop: 8 }}>
                      {r.assertion_results.map((a, i) => (
                        <Tag key={i} color={a.passed ? "success" : "error"} style={{ marginBottom: 4 }}>
                          [{a.type}] {a.message ?? (a.passed ? "通过" : "失败")}
                        </Tag>
                      ))}
                    </div>
                  )}
                </div>
              ))
            )}
          </div>
        )}
      </Drawer>
    </div>
  );
}

// Detail page still supported via direct route
export function TestRunDetail() {
  const { runId } = useParams<{ projectId: string; runId: string }>();
  const rid = Number(runId);
  const [run, setRun] = useState<TestRun | null>(null);
  const [results, setResults] = useState<TestResult[]>([]);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    if (!rid) return;
    Promise.all([getTestRun(rid), getRunResults(rid)])
      .then(([r, rs]) => { setRun(r); setResults(rs); })
      .catch((e) => setError(e.message));
  }, [rid]);

  if (error) return <ErrorBlock message={error} />;
  if (!run) return <div>加载中…</div>;

  return (
    <div>
      <h1 className="page-title" style={{ marginBottom: 8 }}>{run.name}</h1>
      <Descriptions column={2} size="small" bordered style={{ marginBottom: 24 }}>
        <Descriptions.Item label="状态">{runStatusTag(run.status)}</Descriptions.Item>
        <Descriptions.Item label="触发方式">{run.trigger_type}</Descriptions.Item>
        <Descriptions.Item label="开始时间">{formatDateTime(run.started_at)}</Descriptions.Item>
        <Descriptions.Item label="结束时间">{formatDateTime(run.finished_at)}</Descriptions.Item>
      </Descriptions>
      <Space style={{ marginBottom: 20 }}>
        <Tag>总数 {run.total_count}</Tag>
        <Tag color="success">通过 {run.passed_count}</Tag>
        <Tag color="error">失败 {run.failed_count}</Tag>
        <Tag color="warning">错误 {run.error_count}</Tag>
        <Tag>跳过 {run.skipped_count}</Tag>
      </Space>
      <h3 style={{ fontSize: 16, fontWeight: 600, color: "#2F2B3F", marginBottom: 12 }}>结果（{results.length}）</h3>
      {results.length === 0 ? <Empty message="暂无执行结果" /> : results.map((r) => (
        <div key={r.id} style={{ background: "#faf8ff", border: "1px solid #ebe7ff", borderRadius: 12, padding: 14, marginBottom: 10 }}>
          <Space wrap>
            {runStatusTag(r.status)}
            <span>用例 #{r.test_case_id}</span>
            {r.response_status_code && <Tag>HTTP {r.response_status_code}</Tag>}
            {r.response_time_ms && <span style={{ fontSize: 12, color: "#6D6780" }}>{r.response_time_ms.toFixed(0)}ms</span>}
          </Space>
          {r.error_message && <p style={{ color: "#D94A5D", marginTop: 6, fontSize: 12 }}>{r.error_message}</p>}
          {r.assertion_results?.length > 0 && (
            <div style={{ marginTop: 8 }}>
              {r.assertion_results.map((a, i) => (
                <Tag key={i} color={a.passed ? "success" : "error"}>[{a.type}] {a.message ?? (a.passed ? "通过" : "失败")}</Tag>
              ))}
            </div>
          )}
        </div>
      ))}
    </div>
  );
}
