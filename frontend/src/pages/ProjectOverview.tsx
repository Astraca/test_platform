import { useEffect, useState } from "react";
import { useParams } from "react-router-dom";
import { getProjectOverview } from "../api/projects";
import { getProject } from "../api/projects";
import type { Project, ProjectQualityOverview } from "../types/models";
import { StatusBadge, Loading, ErrorBlock } from "../components";

export function ProjectOverview() {
  const { projectId } = useParams<{ projectId: string }>();
  const pid = Number(projectId);
  const [project, setProject] = useState<Project | null>(null);
  const [overview, setOverview] = useState<ProjectQualityOverview | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    setLoading(true);
    Promise.all([getProject(pid), getProjectOverview(pid)])
      .then(([p, o]) => { setProject(p); setOverview(o); })
      .catch((e) => setError(e.message))
      .finally(() => setLoading(false));
  }, [pid]);

  if (loading) return <Loading />;
  if (error) return <ErrorBlock message={error} />;
  if (!project || !overview) return <ErrorBlock message="Project not found" />;

  return (
    <div>
      <h1>{project.name}</h1>
      <p>{project.description}</p>

      <div className="metric-grid">
        <MetricCard label="Test Cases" value={overview.total_test_cases} />
        <MetricCard label="Approved" value={overview.approved_test_cases} />
        <MetricCard label="Pass Rate" value={overview.pass_rate !== null ? `${(overview.pass_rate * 100).toFixed(1)}%` : "N/A"} />
        <MetricCard label="Fail Rate" value={overview.fail_rate !== null ? `${(overview.fail_rate * 100).toFixed(1)}%` : "N/A"} />
        <MetricCard label="Endpoint Coverage" value={overview.endpoint_coverage !== null ? `${(overview.endpoint_coverage * 100).toFixed(1)}%` : "N/A"} />
        <MetricCard label="Avg Response" value={overview.avg_response_time_ms !== null ? `${overview.avg_response_time_ms}ms` : "N/A"} />
        <MetricCard label="P95 Response" value={overview.p95_response_time_ms !== null ? `${overview.p95_response_time_ms}ms` : "N/A"} />
        <MetricCard label="Last Run" value={overview.last_run_status ? <StatusBadge status={overview.last_run_status} /> : "N/A"} />
      </div>
    </div>
  );
}

function MetricCard({ label, value }: { label: string; value: React.ReactNode }) {
  return (
    <div className="metric-card">
      <div className="metric-label">{label}</div>
      <div className="metric-value">{value}</div>
    </div>
  );
}
