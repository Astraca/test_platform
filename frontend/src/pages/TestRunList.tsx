import { useEffect, useState } from "react";
import { useParams, Link } from "react-router-dom";
import { listTestRuns, createTestRun, getRunResults, getTestRun } from "../api/testRuns";
import { listEnvironments } from "../api/environments";
import { listTestSuites } from "../api/testSuites";
import type { TestRun, TestResult } from "../types/models";
import { StatusBadge, Loading, ErrorBlock, Empty } from "../components";

interface RunList extends TestRun { results?: never }

export function TestRunList() {
  const { projectId } = useParams<{ projectId: string }>();
  const pid = Number(projectId);
  const [runs, setRuns] = useState<RunList[]>([]);
  const [error, setError] = useState<string | null>(null);
  const [loading, setLoading] = useState(true);
  const [form, setForm] = useState({ name: "", environment_id: 0, suite_id: 0 });
  const [envs, setEnvs] = useState<{ id: number; name: string }[]>([]);
  const [suites, setSuites] = useState<{ id: number; name: string }[]>([]);

  const load = () => {
    setLoading(true);
    Promise.all([listTestRuns(pid), listEnvironments(pid), listTestSuites(pid)])
      .then(([r, e, s]) => { setRuns(r); setEnvs(e); setSuites(s); })
      .catch((e) => setError(e.message))
      .finally(() => setLoading(false));
  };
  useEffect(load, [pid]);

  const handleRun = async () => {
    if (!form.name) return;
    const payload: Record<string, unknown> = { name: form.name, trigger_type: "manual" };
    if (form.environment_id) payload.environment_id = form.environment_id;
    if (form.suite_id) payload.suite_id = form.suite_id;
    await createTestRun(pid, payload);
    load();
  };

  if (loading) return <Loading />;
  if (error) return <ErrorBlock message={error} />;

  return (
    <div>
      <h1>Test Runs</h1>
      <div className="form-row">
        <input value={form.name} onChange={(e) => setForm({ ...form, name: e.target.value })} placeholder="Run name" />
        <select value={form.environment_id} onChange={(e) => setForm({ ...form, environment_id: Number(e.target.value) })}>
          <option value={0}>Any environment</option>
          {envs.map((e) => <option key={e.id} value={e.id}>{e.name}</option>)}
        </select>
        <select value={form.suite_id} onChange={(e) => setForm({ ...form, suite_id: Number(e.target.value) })}>
          <option value={0}>No suite</option>
          {suites.map((s) => <option key={s.id} value={s.id}>{s.name}</option>)}
        </select>
        <button onClick={handleRun}>Run</button>
      </div>
      {runs.length === 0 ? (
        <Empty message="No test runs yet." />
      ) : (
        <table className="data-table">
          <thead>
            <tr><th>Name</th><th>Status</th><th>Passed</th><th>Failed</th><th>Error</th><th>Started</th></tr>
          </thead>
          <tbody>
            {runs.map((r) => (
              <tr key={r.id}>
                <td><Link to={`/projects/${pid}/test-runs/${r.id}`}>{r.name}</Link></td>
                <td><StatusBadge status={r.status} /></td>
                <td>{r.passed_count}</td>
                <td>{r.failed_count}</td>
                <td>{r.error_count}</td>
                <td>{r.started_at ? new Date(r.started_at).toLocaleString() : "-"}</td>
              </tr>
            ))}
          </tbody>
        </table>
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
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    setLoading(true);
    Promise.all([getTestRun(rid), getRunResults(rid)])
      .then(([r, rs]) => { setRun(r); setResults(rs); })
      .catch((e) => setError(e.message))
      .finally(() => setLoading(false));
  }, [rid]);

  if (loading) return <Loading />;
  if (error) return <ErrorBlock message={error} />;
  if (!run) return <ErrorBlock message="Run not found" />;

  return (
    <div>
      <Link to={`/projects/${pid}/test-runs`}>← Back</Link>
      <h1>{run.name}</h1>
      <StatusBadge status={run.status} />
      <div className="metric-grid" style={{ marginTop: 12 }}>
        <span>Total: {run.total_count}</span>
        <span>Passed: {run.passed_count}</span>
        <span>Failed: {run.failed_count}</span>
        <span>Errors: {run.error_count}</span>
        <span>Skipped: {run.skipped_count}</span>
      </div>

      <h2>Results ({results.length})</h2>
      {results.map((r) => (
        <div key={r.id} className="card" style={{ marginBottom: 8, padding: 12, border: "1px solid #e5e7eb", borderRadius: 8 }}>
          <StatusBadge status={r.status} />{" "}
          <span>Case #{r.test_case_id}</span>
          {r.response_status_code && <span> | HTTP {r.response_status_code}</span>}
          {r.response_time_ms && <span> | {r.response_time_ms.toFixed(0)}ms</span>}
          {r.error_message && <p className="status-error">{r.error_message}</p>}
          {r.assertion_results?.length > 0 && (
            <ul style={{ fontSize: "0.8rem" }}>
              {r.assertion_results.map((a, i) => (
                <li key={i} style={{ color: a.passed ? "#22c55e" : "#ef4444" }}>
                  [{a.type}] {a.message}
                </li>
              ))}
            </ul>
          )}
          {r.response_body_truncated && (
            <details>
              <summary>Response Body</summary>
              <pre style={{ fontSize: "0.7rem", maxHeight: 200, overflow: "auto" }}>{r.response_body_truncated}</pre>
            </details>
          )}
        </div>
      ))}
    </div>
  );
}
