import { useEffect, useState } from "react";
import { useParams } from "react-router-dom";
import { Card, Row, Col, Progress } from "antd";
import { getProjectOverview, getQualityTrend } from "../api/projects";
import type { ProjectQualityOverview, QualityTrend } from "../types/models";
import { Loading, ErrorBlock } from "../components";

const pctVal = (v: number | null) => v !== null ? v * 100 : 0;

export function QualityDashboard() {
  const { projectId } = useParams<{ projectId: string }>();
  const pid = Number(projectId);
  const [overview, setOverview] = useState<ProjectQualityOverview | null>(null);
  const [trend, setTrend] = useState<QualityTrend | null>(null);
  const [error, setError] = useState<string | null>(null);

  const load = () => {
    Promise.all([getProjectOverview(pid), getQualityTrend(pid, 10)])
      .then(([o, t]) => { setOverview(o); setTrend(t); })
      .catch((e) => setError(e.message));
  };
  useEffect(load, [pid]);

  if (error) return <ErrorBlock message={error} onRetry={load} />;
  if (!overview) return <Loading />;

  const cardShadow = "0 8px 24px rgba(124, 58, 237, 0.06), 0 2px 6px rgba(0,0,0,0.02)";

  return (
    <div>
      <div style={{ marginBottom: 24 }}>
        <h1 style={{ fontSize: 24, fontWeight: 700, color: "#2e1065", margin: "0 0 8px" }}>质量看板</h1>
        <p style={{ color: "#7c3aed", margin: 0 }}>项目测试质量关键指标。通过率、覆盖率、响应时间和持续变化趋势。</p>
      </div>

      <Row gutter={[16, 16]}>
        <Col xs={12} md={6}>
          <Card style={{ borderRadius: 14, boxShadow: cardShadow }} bodyStyle={{ padding: 20, textAlign: "center" }}>
            <div style={{ fontSize: 13, color: "#7c3aed", marginBottom: 12 }}>通过率</div>
            <Progress type="circle" percent={Math.round(pctVal(overview.pass_rate))} strokeColor="#7c3aed" size={100} />
          </Card>
        </Col>
        <Col xs={12} md={6}>
          <Card style={{ borderRadius: 14, boxShadow: cardShadow }} bodyStyle={{ padding: 20, textAlign: "center" }}>
            <div style={{ fontSize: 13, color: "#7c3aed", marginBottom: 12 }}>断言通过率</div>
            <Progress type="circle" percent={Math.round(pctVal(overview.assertion_pass_rate))} strokeColor="#8b5cf6" size={100} />
          </Card>
        </Col>
        <Col xs={12} md={6}>
          <Card style={{ borderRadius: 14, boxShadow: cardShadow }} bodyStyle={{ padding: 20, textAlign: "center" }}>
            <div style={{ fontSize: 13, color: "#7c3aed", marginBottom: 12 }}>接口覆盖率</div>
            <Progress type="circle" percent={Math.round(pctVal(overview.endpoint_coverage))} strokeColor="#6366f1" size={100} />
          </Card>
        </Col>
        <Col xs={12} md={6}>
          <Card style={{ borderRadius: 14, boxShadow: cardShadow }} bodyStyle={{ padding: 20, textAlign: "center" }}>
            <div style={{ fontSize: 13, color: "#7c3aed", marginBottom: 12 }}>平均响应</div>
            <div style={{ fontSize: 28, fontWeight: 700, color: "#2e1065" }}>
              {overview.avg_response_time_ms !== null ? `${overview.avg_response_time_ms}ms` : "N/A"}
            </div>
          </Card>
        </Col>
      </Row>

      {trend && trend.points.length > 0 && (
        <Card title="运行趋势" style={{ marginTop: 20, borderRadius: 14, boxShadow: cardShadow }}>
          <div style={{ display: "flex", gap: 4, alignItems: "flex-end", height: 120 }}>
            {trend.points.map((p) => {
              const h = pctVal(p.pass_rate);
              const color = h >= 90 ? "#10b981" : h >= 50 ? "#f59e0b" : "#ef4444";
              return (
                <div key={p.run_id} title={`${p.run_name}: ${h.toFixed(0)}%`}
                  style={{
                    flex: 1, height: `${Math.max(h, 4)}%`, background: color, borderRadius: "4px 4px 0 0",
                    minWidth: 12, transition: "height 0.3s", boxShadow: `0 2px 8px ${color}40`,
                  }}
                />
              );
            })}
          </div>
        </Card>
      )}
    </div>
  );
}
