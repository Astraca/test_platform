import { useEffect, useState } from "react";
import { useParams } from "react-router-dom";
import { listAvailableTestPacks, importTestPack, applyTestPack, listImportedTestPacks } from "../api/other";
import type { TestPackInfo, TestPack } from "../types/models";
import { Loading, ErrorBlock, Empty } from "../components";

export function TestPackList() {
  const { projectId } = useParams<{ projectId: string }>();
  const pid = Number(projectId);
  const [available, setAvailable] = useState<TestPackInfo[]>([]);
  const [imported, setImported] = useState<TestPack[]>([]);
  const [error, setError] = useState<string | null>(null);
  const [loading, setLoading] = useState(true);
  const [msg, setMsg] = useState("");

  const load = () => {
    setLoading(true);
    Promise.all([listAvailableTestPacks(), listImportedTestPacks()])
      .then(([a, i]) => { setAvailable(a); setImported(i); })
      .catch((e) => setError(e.message))
      .finally(() => setLoading(false));
  };
  useEffect(load, [pid]);

  const handleImport = async (name: string) => {
    await importTestPack(name);
    load();
  };

  const handleApply = async (name: string) => {
    const result = await applyTestPack(pid, name);
    setMsg(`Created ${result.cases} cases, ${result.suites} suites. ${result.warnings.length > 0 ? "Warnings: " + result.warnings.join("; ") : ""}`);
    load();
  };

  if (loading) return <Loading />;
  if (error) return <ErrorBlock message={error} />;

  return (
    <div>
      <h1>Test Packs</h1>
      {msg && <p style={{ background: "#dbeafe", padding: 8, borderRadius: 4 }}>{msg}</p>}

      <h2>Available on Disk</h2>
      {available.length === 0 ? <Empty message="No test packs found." /> : (
        <table className="data-table">
          <thead><tr><th>Name</th><th>Version</th><th>Type</th><th></th></tr></thead>
          <tbody>
            {available.map((tp) => (
              <tr key={tp.name}>
                <td>{tp.name}</td><td>{tp.version}</td><td>{tp.target_type}</td>
                <td>
                  <button onClick={() => handleImport(tp.name)}>Import</button>
                  <button onClick={() => handleApply(tp.name)} style={{ marginLeft: 4 }}>Apply</button>
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      )}

      <h2>Imported</h2>
      {imported.length === 0 ? <Empty message="None imported." /> : (
        <table className="data-table">
          <thead><tr><th>Name</th><th>Version</th><th>Imported At</th></tr></thead>
          <tbody>
            {imported.map((tp) => (
              <tr key={tp.id}>
                <td>{tp.name}</td><td>{tp.version}</td>
                <td>{tp.imported_at ? new Date(tp.imported_at).toLocaleString() : "-"}</td>
              </tr>
            ))}
          </tbody>
        </table>
      )}
    </div>
  );
}
