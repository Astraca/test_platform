import { type ReactNode, useEffect, useState } from "react";
import { useParams } from "react-router-dom";
import { Row, Col } from "antd";
import { getProject, getProjectOverview } from "../api/projects";
import type { Project, ProjectQualityOverview } from "../types/models";
import { StatusBadge, Loading, ErrorBlock } from "../components";
import { formatPercent } from "../utils/labels";

export function ProjectOverview() {
  const { projectId } = useParams<{ projectId: string }>();
  const pid = Number(projectId);
  const [project, setProject] = useState<Project | null>(null);
  const [overview, setOverview] = useState<ProjectQualityOverview | null>(null);
  const [error, setError] = useState<string | null>(null);

  const load = () => {
    Promise.all([getProject(pid), getProjectOverview(pid)])
      .then(([p, o]) => { setProject(p); setOverview(o); })
      .catch((e) => setError(e.message));
  };
  useEffect(load, [pid]);

  if (error) return <ErrorBlock message={error} onRetry={load} />;
  if (!project || !overview) return <Loading />;

  const metrics: { label: string; value: ReactNode; borderColor: string }[] = [
    { label: "测试用例", value: overview.total_test_cases, borderColor: "#9B8AE8" },
    { label: "已审核", value: overview.approved_test_cases, borderColor: "#5BB98C" },
    { label: "通过率", value: formatPercent(overview.pass_rate), borderColor: "#9B8AE8" },
    { label: "失败率", value: formatPercent(overview.fail_rate), borderColor: "#E76F7A" },
    { label: "接口覆盖率", value: formatPercent(overview.endpoint_coverage), borderColor: "#7B9FF2" },
    { label: "平均响应", value: overview.avg_response_time_ms !== null ? `${overview.avg_response_time_ms}ms` : "暂无", borderColor: "#F0B45C" },
    { label: "P95 响应", value: overview.p95_response_time_ms !== null ? `${overview.p95_response_time_ms}ms` : "暂无", borderColor: "#F0B45C" },
    { label: "最近执行", value: overview.last_run_status ? <StatusBadge status={overview.last_run_status} /> : "暂无", borderColor: "#7B9FF2" },
  ];

  return (
    <div>
      <div style={{ marginBottom: 24 }}>
        <h1 className="page-title">{project.name}</h1>
        <p className="page-subtitle">{project.description || "暂无项目描述。"}</p>
      </div>
      <Row gutter={[16, 16]}>
        {metrics.map((m) => (
          <Col key={m.label} xs={12} sm={8} md={6}>
            <div className="soft-card" style={{ padding: "20px 22px", borderLeft: `4px solid ${m.borderColor}` }}>
              <div className="metric-label">{m.label}</div>
              <div className="metric-value">{m.value}</div>
            </div>
          </Col>
        ))}
      </Row>
    </div>
  );
}
