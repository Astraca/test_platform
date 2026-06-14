import { useEffect, useState } from "react";
import { useParams } from "react-router-dom";
import { listTestSuites, createTestSuite, deleteTestSuite, addCaseToSuite } from "../api/testSuites";
import { listTestCases } from "../api/testCases";
import type { TestSuite, TestCase } from "../types/models";
import { Loading, ErrorBlock, Empty } from "../components";

export function TestSuiteList() {
  const { projectId } = useParams<{ projectId: string }>();
  const pid = Number(projectId);
  const [suites, setSuites] = useState<TestSuite[]>([]);
  const [cases, setCases] = useState<TestCase[]>([]);
  const [error, setError] = useState<string | null>(null);
  const [loading, setLoading] = useState(true);

  const load = () => {
    setLoading(true);
    Promise.all([listTestSuites(pid), listTestCases(pid)])
      .then(([s, c]) => { setSuites(s); setCases(c); })
      .catch((e) => setError(e.message))
      .finally(() => setLoading(false));
  };
  useEffect(load, [pid]);

  const handleCreate = async () => {
    const name = prompt("Suite name:");
    if (!name) return;
    await createTestSuite(pid, { name, source: "manual" });
    load();
  };

  const handleAddCase = async (suiteId: number) => {
    const caseId = prompt("Test case ID to add:");
    if (!caseId) return;
    await addCaseToSuite(suiteId, { test_case_id: Number(caseId), enabled: true });
    load();
  };

  if (loading) return <Loading />;
  if (error) return <ErrorBlock message={error} />;

  return (
    <div>
      <h1>Test Suites</h1>
      <button onClick={handleCreate}>+ New Suite</button>
      {suites.length === 0 ? (
        <Empty message="No test suites yet." />
      ) : (
        suites.map((s) => (
          <div key={s.id} className="card" style={{ marginTop: 12, padding: 12, border: "1px solid #e5e7eb", borderRadius: 8 }}>
            <h3>{s.name} <small style={{ fontWeight: 400 }}>({s.source})</small></h3>
            <p>{s.description}</p>
            <p>Tags: {(s.tags ?? []).join(", ") || "none"}</p>
            <p>Cases: {s.case_links?.length ?? 0}</p>
            {s.case_links && s.case_links.length > 0 && (
              <ul>
                {s.case_links.map((link) => {
                  const tc = cases.find((c) => c.id === link.test_case_id);
                  return (
                    <li key={link.id}>
                      #{link.execution_order}: {tc?.name ?? `Case ${link.test_case_id}`} {!link.enabled && "(disabled)"}
                    </li>
                  );
                })}
              </ul>
            )}
            <button onClick={() => handleAddCase(s.id)}>Add Case</button>
            <button className="btn-danger" style={{ marginLeft: 8 }} onClick={() => { if (confirm("Delete?")) deleteTestSuite(s.id).then(load); }}>Delete</button>
          </div>
        ))
      )}
    </div>
  );
}
