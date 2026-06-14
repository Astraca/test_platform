import { useEffect, useState } from "react";
import { useParams } from "react-router-dom";
import { listEndpoints, importApiSpec } from "../api/endpoints";
import type { Endpoint } from "../types/models";
import { Loading, ErrorBlock, Empty } from "../components";

export function EndpointList() {
  const { projectId } = useParams<{ projectId: string }>();
  const pid = Number(projectId);
  const [eps, setEps] = useState<Endpoint[]>([]);
  const [error, setError] = useState<string | null>(null);
  const [loading, setLoading] = useState(true);
  const [specContent, setSpecContent] = useState("");
  const [filter, setFilter] = useState({ method: "", tag: "" });

  const load = () => {
    setLoading(true);
    const params: Record<string, string> = {};
    if (filter.method) params.method = filter.method;
    if (filter.tag) params.tag = filter.tag;
    listEndpoints(pid, params).then(setEps).catch((e) => setError(e.message)).finally(() => setLoading(false));
  };
  useEffect(load, [pid, filter]);

  const handleImport = async () => {
    if (!specContent.trim()) return;
    try {
      JSON.parse(specContent);
      await importApiSpec(pid, { name: "Imported Spec", spec_type: "openapi_json", content: specContent });
      setSpecContent("");
      load();
    } catch {
      // Try YAML import
      await importApiSpec(pid, { name: "Imported Spec", spec_type: "openapi_yaml", content: specContent });
      setSpecContent("");
      load();
    }
  };

  if (loading) return <Loading />;
  if (error) return <ErrorBlock message={error} />;

  return (
    <div>
      <h1>Endpoints</h1>
      <details>
        <summary>Import OpenAPI</summary>
        <textarea rows={6} style={{ width: "100%" }} value={specContent} onChange={(e) => setSpecContent(e.target.value)} placeholder="Paste OpenAPI JSON or YAML..." />
        <button onClick={handleImport}>Import</button>
      </details>
      <div className="form-row" style={{ marginTop: 12 }}>
        <select value={filter.method} onChange={(e) => setFilter({ ...filter, method: e.target.value })}>
          <option value="">All Methods</option>
          {["GET","POST","PUT","PATCH","DELETE"].map((m) => <option key={m} value={m}>{m}</option>)}
        </select>
      </div>
      {eps.length === 0 ? (
        <Empty message="No endpoints. Import an OpenAPI spec to get started." />
      ) : (
        <table className="data-table">
          <thead>
            <tr><th>Method</th><th>Path</th><th>Summary</th><th>Tags</th><th>Enabled</th></tr>
          </thead>
          <tbody>
            {eps.map((ep) => (
              <tr key={ep.id}>
                <td><code>{ep.method}</code></td>
                <td><code>{ep.path}</code></td>
                <td>{ep.summary ?? "-"}</td>
                <td>{(ep.tags ?? []).join(", ")}</td>
                <td>{ep.enabled ? "✓" : "✗"}</td>
              </tr>
            ))}
          </tbody>
        </table>
      )}
    </div>
  );
}
