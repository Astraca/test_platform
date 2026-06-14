import { useEffect, useState } from "react";
import { useParams, useNavigate } from "react-router-dom";
import { getTestCase, updateTestCase } from "../api/testCases";
import { listEndpoints } from "../api/endpoints";
import type { TestCase, Endpoint, TestStep, AssertionDef, ExtractorDef } from "../types/models";
import { StatusBadge, Loading, ErrorBlock } from "../components";

export function TestCaseDetail() {
  const { projectId, caseId } = useParams<{ projectId: string; caseId: string }>();
  const pid = Number(projectId);
  const cid = Number(caseId);
  const nav = useNavigate();
  const [tc, setTc] = useState<TestCase | null>(null);
  const [eps, setEps] = useState<Endpoint[]>([]);
  const [error, setError] = useState<string | null>(null);
  const [loading, setLoading] = useState(true);

  const load = () => {
    setLoading(true);
    Promise.all([getTestCase(cid), listEndpoints(pid)])
      .then(([c, e]) => { setTc(c); setEps(e); })
      .catch((e) => setError(e.message))
      .finally(() => setLoading(false));
  };
  useEffect(load, [cid, pid]);

  const handleSave = async (updates: Partial<TestCase>) => {
    await updateTestCase(cid, updates);
    load();
  };

  if (loading) return <Loading />;
  if (error) return <ErrorBlock message={error} />;
  if (!tc) return <ErrorBlock message="Test case not found" />;

  return (
    <div>
      <button onClick={() => nav(`/projects/${pid}/test-cases`)}>← Back</button>
      <h1>{tc.name}</h1>
      <div className="form-row">
        <label>Status: <StatusBadge status={tc.status} /></label>
        <label>Source: {tc.source}</label>
        <label>Priority: {tc.priority}</label>
        <select value={tc.endpoint_id ?? ""} onChange={(e) => handleSave({ endpoint_id: e.target.value ? Number(e.target.value) : null })}>
          <option value="">No endpoint</option>
          {eps.map((ep) => <option key={ep.id} value={ep.id}>{ep.method} {ep.path}</option>)}
        </select>
      </div>
      <p>{tc.description}</p>
      <p>Tags: {(tc.tags ?? []).join(", ") || "none"}</p>

      <h2>Steps ({tc.steps?.length ?? 0})</h2>
      {tc.steps?.map((step, i) => (
        <StepCard key={step.id ?? i} step={step} index={i} />
      ))}
    </div>
  );
}

function StepCard({ step, index }: { step: TestStep; index: number }) {
  return (
    <div className="card" style={{ marginBottom: 12, padding: 12, border: "1px solid #e5e7eb", borderRadius: 8 }}>
      <h3>Step {index + 1}: {step.name}</h3>
      <code>{step.method} {step.path}</code>
      <div style={{ marginTop: 8 }}>
        <strong>Headers:</strong> <pre style={{ fontSize: "0.75rem" }}>{JSON.stringify(step.headers, null, 2)}</pre>
      </div>
      {step.request_body && Object.keys(step.request_body).length > 0 && (
        <div>
          <strong>Body:</strong> <pre style={{ fontSize: "0.75rem" }}>{JSON.stringify(step.request_body, null, 2)}</pre>
        </div>
      )}
      <AssertionList assertions={step.assertions} />
      <ExtractorList extractors={step.extractors} />
      {step.continue_on_failure && <p style={{ color: "#f59e0b" }}>⚠ Continues on failure</p>}
      {step.timeout_seconds && <p>Timeout: {step.timeout_seconds}s</p>}
    </div>
  );
}

function AssertionList({ assertions }: { assertions: AssertionDef[] }) {
  if (!assertions?.length) return null;
  return (
    <div>
      <strong>Assertions:</strong>
      <ul>
        {assertions.map((a, i) => (
          <li key={i} style={{ fontSize: "0.8rem" }}>
            [{a.type}] {a.operator ?? ""} {JSON.stringify(a.expected)}{" "}
            {a.path ? `@ ${a.path}` : ""}
          </li>
        ))}
      </ul>
    </div>
  );
}

function ExtractorList({ extractors }: { extractors: ExtractorDef[] }) {
  if (!extractors?.length) return null;
  return (
    <div>
      <strong>Extractors:</strong>
      <ul>
        {extractors.map((e, i) => (
          <li key={i} style={{ fontSize: "0.8rem" }}>
            {e.name} ← {e.source}:{e.path}
          </li>
        ))}
      </ul>
    </div>
  );
}
