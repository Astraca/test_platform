import { useEffect, useState } from "react";
import { useParams, Link } from "react-router-dom";
import { listTestCases, createTestCase, deleteTestCase, approveTestCase, disableTestCase } from "../api/testCases";
import { listEndpoints } from "../api/endpoints";
import type { TestCase, Endpoint } from "../types/models";
import { StatusBadge, Loading, ErrorBlock, Empty } from "../components";

export function TestCaseList() {
  const { projectId } = useParams<{ projectId: string }>();
  const pid = Number(projectId);
  const [cases, setCases] = useState<TestCase[]>([]);
  const [eps, setEps] = useState<Endpoint[]>([]);
  const [error, setError] = useState<string | null>(null);
  const [loading, setLoading] = useState(true);
  const [filter, setFilter] = useState({ status: "", source: "", case_type: "" });

  const load = () => {
    setLoading(true);
    const params: Record<string, string> = {};
    if (filter.status) params.status = filter.status;
    if (filter.source) params.source = filter.source;
    if (filter.case_type) params.case_type = filter.case_type;
    Promise.all([
      listTestCases(pid, params),
      listEndpoints(pid),
    ]).then(([c, e]) => { setCases(c); setEps(e); }).catch((e) => setError(e.message)).finally(() => setLoading(false));
  };
  useEffect(load, [pid, filter]);

  const handleCreate = async () => {
    const name = prompt("Test case name:");
    if (!name) return;
    await createTestCase(pid, {
      name,
      case_type: "api",
      source: "manual",
      steps: [{ step_order: 1, name: "Step 1", method: "GET", path: "/" }],
    });
    load();
  };

  const getEndpointPath = (epId: number | null) => {
    if (!epId) return "-";
    const ep = eps.find((e) => e.id === epId);
    return ep ? `${ep.method} ${ep.path}` : "-";
  };

  if (loading) return <Loading />;
  if (error) return <ErrorBlock message={error} />;

  return (
    <div>
      <h1>Test Cases</h1>
      <div className="form-row">
        <button onClick={handleCreate}>+ New Case</button>
        <select value={filter.status} onChange={(e) => setFilter({ ...filter, status: e.target.value })}>
          <option value="">All Status</option>
          {["draft","pending_review","approved","disabled"].map((s) => <option key={s} value={s}>{s}</option>)}
        </select>
        <select value={filter.source} onChange={(e) => setFilter({ ...filter, source: e.target.value })}>
          <option value="">All Source</option>
          {["manual","ai_generated","imported","testpack"].map((s) => <option key={s} value={s}>{s}</option>)}
        </select>
      </div>
      {cases.length === 0 ? (
        <Empty message="No test cases yet." />
      ) : (
        <table className="data-table">
          <thead>
            <tr><th>Name</th><th>Status</th><th>Source</th><th>Type</th><th>Endpoint</th><th>Steps</th><th></th></tr>
          </thead>
          <tbody>
            {cases.map((c) => (
              <tr key={c.id}>
                <td><Link to={`/projects/${pid}/test-cases/${c.id}`}>{c.name}</Link></td>
                <td><StatusBadge status={c.status} /></td>
                <td>{c.source}</td>
                <td>{c.case_type}</td>
                <td style={{ fontSize: "0.8rem" }}>{getEndpointPath(c.endpoint_id)}</td>
                <td>{c.steps?.length ?? 0}</td>
                <td>
                  {c.status === "pending_review" && <button onClick={() => approveTestCase(c.id).then(load)} style={{ marginRight: 4 }}>Approve</button>}
                  {c.status === "approved" && <button onClick={() => disableTestCase(c.id).then(load)} style={{ marginRight: 4 }}>Disable</button>}
                  <button className="btn-danger" onClick={() => { if (confirm("Delete?")) deleteTestCase(c.id).then(load); }}>Del</button>
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      )}
    </div>
  );
}
