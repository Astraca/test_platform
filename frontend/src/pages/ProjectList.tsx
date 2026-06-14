import { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { listProjects, createProject, deleteProject } from "../api/projects";
import type { Project } from "../types/models";
import { ErrorBlock, Loading, Empty } from "../components";

type State = { status: "loading" } | { status: "ready"; data: Project[] } | { status: "error"; message: string };

export function ProjectList() {
  const [state, setState] = useState<State>({ status: "loading" });
  const [name, setName] = useState("");

  const load = () => {
    setState({ status: "loading" });
    listProjects().then((d) => setState({ status: "ready", data: d })).catch((e) => setState({ status: "error", message: e.message }));
  };

  useEffect(load, []);

  const handleCreate = async () => {
    if (!name.trim()) return;
    await createProject({ name: name.trim(), project_type: "generic_api" });
    setName("");
    load();
  };

  const handleDelete = async (id: number) => {
    if (!confirm("Delete this project?")) return;
    await deleteProject(id);
    load();
  };

  if (state.status === "loading") return <Loading />;
  if (state.status === "error") return <ErrorBlock message={state.message} />;

  return (
    <div>
      <h1>Projects</h1>
      <div className="form-row">
        <input value={name} onChange={(e) => setName(e.target.value)} placeholder="Project name" onKeyDown={(e) => e.key === "Enter" && handleCreate()} />
        <button onClick={handleCreate}>Create</button>
      </div>
      {state.data.length === 0 ? (
        <Empty message="No projects yet. Create one above." />
      ) : (
        <table className="data-table">
          <thead>
            <tr><th>ID</th><th>Name</th><th>Type</th><th>Created</th><th></th></tr>
          </thead>
          <tbody>
            {state.data.map((p) => (
              <tr key={p.id}>
                <td>{p.id}</td>
                <td><Link to={`/projects/${p.id}`}>{p.name}</Link></td>
                <td>{p.project_type}</td>
                <td>{new Date(p.created_at).toLocaleDateString()}</td>
                <td><button className="btn-danger" onClick={() => handleDelete(p.id)}>Delete</button></td>
              </tr>
            ))}
          </tbody>
        </table>
      )}
    </div>
  );
}
