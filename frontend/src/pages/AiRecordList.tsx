import { useEffect, useState } from "react";
import { useParams } from "react-router-dom";
import { listAiRecords, generateTestCases, reviewAiRecord } from "../api/other";
import { listEndpoints } from "../api/endpoints";
import type { AiRecord, Endpoint } from "../types/models";
import { StatusBadge, Loading, ErrorBlock, Empty } from "../components";

export function AiRecordList() {
  const { projectId } = useParams<{ projectId: string }>();
  const pid = Number(projectId);
  const [records, setRecords] = useState<AiRecord[]>([]);
  const [, setEps] = useState<Endpoint[]>([]);
  const [error, setError] = useState<string | null>(null);
  const [loading, setLoading] = useState(true);

  const load = () => {
    setLoading(true);
    Promise.all([listAiRecords(pid), listEndpoints(pid)])
      .then(([r, e]) => { setRecords(r); setEps(e); })
      .catch((er) => setError(er.message))
      .finally(() => setLoading(false));
  };
  useEffect(load, [pid]);

  const handleGenerate = async () => {
    const epId = prompt("Endpoint ID to generate cases for:");
    if (!epId) return;
    const count = Number(prompt("How many cases? (1-10)", "3")) || 3;
    await generateTestCases(pid, Number(epId), Math.min(count, 10));
    load();
  };

  if (loading) return <Loading />;
  if (error) return <ErrorBlock message={error} />;

  return (
    <div>
      <h1>AI Records</h1>
      <button onClick={handleGenerate}>Generate Test Cases</button>
      {records.length === 0 ? (
        <Empty message="No AI records yet." />
      ) : (
        <table className="data-table">
          <thead>
            <tr><th>Task</th><th>Related</th><th>Review</th><th>Created</th><th></th></tr>
          </thead>
          <tbody>
            {records.map((r) => (
              <tr key={r.id}>
                <td>{r.task_type}</td>
                <td>{r.related_type} #{r.related_id}</td>
                <td><StatusBadge status={r.review_status} /></td>
                <td>{new Date(r.created_at).toLocaleString()}</td>
                <td>
                  {r.review_status === "pending_review" && (
                    <>
                      <button onClick={() => reviewAiRecord(r.id, "accept").then(load)}>Accept</button>
                      <button className="btn-danger" style={{ marginLeft: 4 }} onClick={() => reviewAiRecord(r.id, "reject").then(load)}>Reject</button>
                    </>
                  )}
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      )}
    </div>
  );
}
