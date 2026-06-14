import { type ReactNode, useEffect, useState } from "react";
import { useParams } from "react-router-dom";
import { Card, Row, Col } from "antd";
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

  const metrics: { label: string; value: ReactNode; color: string }[] = [
    { label: "测试用例", value: overview.total_test_cases, color: "#7c3aed" },
    { label: "已审核", value: overview.approved_test_cases, color: "#10b981" },
    { label: "通过率", value: formatPercent(overview.pass_rate), color: "#7c3aed" },
    { label: "失败率", value: formatPercent(overview.fail_rate), color: "#ef4444" },
    { label: "接口覆盖率", value: formatPercent(overview.endpoint_coverage), color: "#8b5cf6" },
    { label: "平均响应", value: overview.avg_response_time_ms !== null ? `${overview.avg_response_time_ms}ms` : "暂无", color: "#f59e0b" },
    { label: "P95 响应", value: overview.p95_response_time_ms !== null ? `${overview.p95_response_time_ms}ms` : "暂无", color: "#f59e0b" },
    { label: "最近执行", value: overview.last_run_status ? <StatusBadge status={overview.last_run_status} /> : "暂无", color: "#6366f1" },
  ];

  return (
    <div>
      <div style={{ marginBottom: 24 }}>
        <h1 style={{ fontSize: 24, fontWeight: 700, color: "#2e1065", margin: "0 0 8px" }}>{project.name}</h1>
        <p style={{ color: "#7c3aed", margin: 0 }}>
          {project.description || "暂无项目描述。可以在项目设置中补充仓库地址、前后端地址和测试范围。"}
        </p>
      </div>
      <Row gutter={[16, 16]}>
        {metrics.map((m) => (
          <Col key={m.label} xs={12} sm={8} md={6}>
            <Card
              style={{
                borderLeft: `4px solid ${m.color}`,
                boxShadow: "0 8px 24px rgba(124, 58, 237, 0.06), 0 2px 6px rgba(0,0,0,0.02)",
                borderRadius: 14,
              }}
              bodyStyle={{ padding: "18px 20px" }}
            >
              <div style={{ fontSize: 12, color: "#7c3aed", marginBottom: 6, fontWeight: 500 }}>{m.label}</div>
              <div style={{ fontSize: 22, fontWeight: 700, color: "#2e1065" }}>{m.value}</div>
            </Card>
          </Col>
        ))}
      </Row>
    </div>
  );
}
