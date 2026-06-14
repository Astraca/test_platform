import { useEffect, useState } from "react";
import { useParams } from "react-router-dom";
import { listEnvironments, createEnvironment, deleteEnvironment } from "../api/environments";
import type { Environment } from "../types/models";
import { Loading, ErrorBlock, Empty, StatusBadge } from "../components";

export function EnvironmentList() {
  const { projectId } = useParams<{ projectId: string }>();
  const pid = Number(projectId);
  const [envs, setEnvs] = useState<Environment[]>([]);
  const [error, setError] = useState<string | null>(null);
  const [loading, setLoading] = useState(true);
  const [form, setForm] = useState({ name: "", base_url: "", auth_type: "none" });

  const load = () => {
    setLoading(true);
    listEnvironments(pid).then(setEnvs).catch((e) => setError(e.message)).finally(() => setLoading(false));
  };
  useEffect(load, [pid]);

  const handleCreate = async () => {
    if (!form.name || !form.base_url) return;
    await createEnvironment(pid, form);
    setForm({ name: "", base_url: "", auth_type: "none" });
    load();
  };

  const handleDelete = async (id: number) => {
    if (!confirm("Delete this environment?")) return;
    await deleteEnvironment(id);
    load();
  };

  if (loading) return <Loading />;
  if (error) return <ErrorBlock message={error} />;

  return (
    <div>
      <h1>Environments</h1>
      <div className="form-row">
        <input value={form.name} onChange={(e) => setForm({ ...form, name: e.target.value })} placeholder="Name" />
        <input value={form.base_url} onChange={(e) => setForm({ ...form, base_url: e.target.value })} placeholder="Base URL" />
        <select value={form.auth_type} onChange={(e) => setForm({ ...form, auth_type: e.target.value })}>
          <option value="none">No Auth</option>
          <option value="bearer_token">Bearer Token</option>
          <option value="api_key_header">API Key Header</option>
          <option value="basic_auth">Basic Auth</option>
        </select>
        <button onClick={handleCreate}>Create</button>
      </div>
      {envs.length === 0 ? (
        <Empty message="No environments yet." />
      ) : (
        <table className="data-table">
          <thead>
            <tr><th>Name</th><th>Base URL</th><th>Auth</th><th>Default</th><th></th></tr>
          </thead>
          <tbody>
            {envs.map((env) => (
              <tr key={env.id}>
                <td>{env.name}</td>
                <td>{env.base_url}</td>
                <td>{env.auth_type}</td>
                <td>{env.is_default ? <StatusBadge status="passed" /> : ""}</td>
                <td><button className="btn-danger" onClick={() => handleDelete(env.id)}>Delete</button></td>
              </tr>
            ))}
          </tbody>
        </table>
      )}
    </div>
  );
}
