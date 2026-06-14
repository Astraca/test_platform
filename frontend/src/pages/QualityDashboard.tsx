import { useEffect, useState } from "react";
import { useParams } from "react-router-dom";
import { getProjectOverview, getQualityTrend } from "../api/projects";
import type { ProjectQualityOverview, QualityTrend } from "../types/models";
import { Loading, ErrorBlock } from "../components";

export function QualityDashboard() {
  const { projectId } = useParams<{ projectId: string }>();
  const pid = Number(projectId);
  const [overview, setOverview] = useState<ProjectQualityOverview | null>(null);
  const [trend, setTrend] = useState<QualityTrend | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    setLoading(true);
    Promise.all([getProjectOverview(pid), getQualityTrend(pid, 10)])
      .then(([o, t]) => { setOverview(o); setTrend(t); })
      .catch((e) => setError(e.message))
      .finally(() => setLoading(false));
  }, [pid]);

  if (loading) return <Loading />;
  if (error) return <ErrorBlock message={error} />;
  if (!overview) return <ErrorBlock message="No data" />;

  const pct = (v: number | null) => v !== null ? `${(v * 100).toFixed(1)}%` : "N/A";

  return (
    <div>
      <h1>Quality Dashboard</h1>
      <div className="metric-grid">
        <MetricBox label="Pass Rate" value={pct(overview.pass_rate)} color="#22c55e" />
        <MetricBox label="Fail Rate" value={pct(overview.fail_rate)} color="#ef4444" />
        <MetricBox label="Assertion Pass" value={pct(overview.assertion_pass_rate)} color="#3b82f6" />
        <MetricBox label="Coverage" value={pct(overview.endpoint_coverage)} color="#8b5cf6" />
        <MetricBox label="Avg Response" value={overview.avg_response_time_ms !== null ? `${overview.avg_response_time_ms}ms` : "N/A"} color="#f59e0b" />
        <MetricBox label="P95 Response" value={overview.p95_response_time_ms !== null ? `${overview.p95_response_time_ms}ms` : "N/A"} color="#f59e0b" />
        <MetricBox label="Test Cases" value={String(overview.total_test_cases)} color="#6b7280" />
        <MetricBox label="Slow Endpoints" value={String(overview.slow_endpoint_count)} color={overview.slow_endpoint_count > 0 ? "#ef4444" : "#22c55e"} />
      </div>

      {trend && trend.points.length > 0 && (
        <div style={{ marginTop: 24 }}>
          <h2>Trend</h2>
          <div className="trend-bar">
            {trend.points.map((p) => (
              <div
                key={p.run_id}
                title={`${p.run_name}: ${pct(p.pass_rate)}`}
                style={{
                  display: "inline-block",
                  width: `${100 / Math.max(trend.points.length, 1)}%`,
                  height: 40,
                  backgroundColor: p.pass_rate !== null && p.pass_rate >= 0.9 ? "#22c55e" : p.pass_rate !== null && p.pass_rate >= 0.5 ? "#f59e0b" : "#ef4444",
                  border: "1px solid #fff",
                }}
              />
            ))}
          </div>
          <div style={{ display: "flex", justifyContent: "space-between", fontSize: "0.7rem", marginTop: 4 }}>
            <span>Oldest</span><span>Newest</span>
          </div>
        </div>
      )}
    </div>
  );
}

function MetricBox({ label, value, color }: { label: string; value: string; color: string }) {
  return (
    <div style={{ padding: 16, border: `2px solid ${color}`, borderRadius: 8, textAlign: "center" }}>
      <div style={{ fontSize: "0.8rem", color: "#6b7280" }}>{label}</div>
      <div style={{ fontSize: "1.5rem", fontWeight: 700, color }}>{value}</div>
    </div>
  );
}
