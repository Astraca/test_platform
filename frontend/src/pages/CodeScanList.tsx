import { useEffect, useState } from "react";
import { useParams } from "react-router-dom";
import { listCodeScans, createCodeScan } from "../api/other";
import type { CodeScanRun } from "../types/models";
import { StatusBadge, Loading, ErrorBlock, Empty } from "../components";

export function CodeScanList() {
  const { projectId } = useParams<{ projectId: string }>();
  const pid = Number(projectId);
  const [scans, setScans] = useState<CodeScanRun[]>([]);
  const [error, setError] = useState<string | null>(null);
  const [loading, setLoading] = useState(true);

  const load = () => {
    setLoading(true);
    listCodeScans(pid).then(setScans).catch((e) => setError(e.message)).finally(() => setLoading(false));
  };
  useEffect(load, [pid]);

  const handleScan = async (scanType: string) => {
    await createCodeScan(pid, { scan_type: scanType });
    load();
  };

  if (loading) return <Loading />;
  if (error) return <ErrorBlock message={error} />;

  return (
    <div>
      <h1>Code Scans</h1>
      <div className="form-row">
        <button onClick={() => handleScan("ruff")}>Run Ruff</button>
        <button onClick={() => handleScan("pytest")}>Run Pytest</button>
        <button onClick={() => handleScan("coverage")}>Run Coverage</button>
      </div>
      {scans.length === 0 ? (
        <Empty message="No scans yet." />
      ) : (
        <table className="data-table">
          <thead>
            <tr><th>Type</th><th>Status</th><th>Issues</th><th>Command</th><th>Finished</th></tr>
          </thead>
          <tbody>
            {scans.map((s) => (
              <tr key={s.id}>
                <td>{s.scan_type}</td>
                <td><StatusBadge status={s.status} /></td>
                <td>{s.issue_count}</td>
                <td style={{ fontSize: "0.75rem" }}><code>{s.command}</code></td>
                <td>{s.finished_at ? new Date(s.finished_at).toLocaleString() : "-"}</td>
              </tr>
            ))}
          </tbody>
        </table>
      )}
    </div>
  );
}
