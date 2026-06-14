import { useEffect, useState } from "react";
import { useParams } from "react-router-dom";
import { Row, Col, Progress } from "antd";
import { getProjectOverview, getQualityTrend } from "../api/projects";
import type { ProjectQualityOverview, QualityTrend } from "../types/models";
import { Loading, ErrorBlock } from "../components";

const pctVal = (v: number | null) => (v !== null ? v * 100 : 0);

const chartColors = [
  "#9B8AE8", "#7B9FF2", "#5BB98C", "#F0B45C", "#E76F7A",
  "#B6A9F1", "#8ED3C7", "#C7BDF7",
];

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

  return (
    <div>
      <div style={{ marginBottom: 24 }}>
        <h1 className="page-title">质量看板</h1>
        <p className="page-subtitle">项目测试质量关键指标。通过率、覆盖率、响应时间和持续变化趋势。</p>
      </div>

      <Row gutter={[16, 16]}>
        {[
          { label: "通过率", pct: pctVal(overview.pass_rate), color: "#9B8AE8" },
          { label: "断言通过率", pct: pctVal(overview.assertion_pass_rate), color: "#7B9FF2" },
          { label: "接口覆盖率", pct: pctVal(overview.endpoint_coverage), color: "#5BB98C" },
          { label: "平均响应", pct: null, color: "", ms: overview.avg_response_time_ms },
        ].map((item) => (
          <Col key={item.label} xs={12} md={6}>
            <div className="soft-card" style={{ padding: 24, textAlign: "center" }}>
              <div className="metric-label">{item.label}</div>
              {item.pct !== null ? (
                <Progress type="circle" percent={Math.round(item.pct)} strokeColor={item.color} size={100} format={(v) => `${v}%`} />
              ) : (
                <div style={{ fontSize: 28, fontWeight: 700, color: "#2F2B3F", padding: "20px 0" }}>
                  {item.ms !== null ? `${item.ms}ms` : "N/A"}
                </div>
              )}
            </div>
          </Col>
        ))}
      </Row>

      {trend && trend.points.length > 0 && (
        <div className="soft-card" style={{ marginTop: 20, padding: 24 }}>
          <h3 style={{ margin: "0 0 16px", fontWeight: 600, color: "#2F2B3F" }}>运行趋势</h3>
          <div style={{ display: "flex", gap: 4, alignItems: "flex-end", height: 120 }}>
            {trend.points.map((p) => {
              const h = pctVal(p.pass_rate);
              const color = h >= 90 ? "#5BB98C" : h >= 50 ? "#F0B45C" : "#E76F7A";
              return (
                <div key={p.run_id} title={`${p.run_name}: ${h.toFixed(0)}%`} style={{
                  flex: 1, height: `${Math.max(h, 4)}%`,
                  background: color === "#5BB98C" ? `linear-gradient(180deg, ${chartColors[0]} 0%, ${chartColors[2]} 100%)` : color,
                  borderRadius: "6px 6px 0 0", minWidth: 14, transition: "height 0.3s",
                  boxShadow: `0 2px 8px ${color}40`,
                }} />
              );
            })}
          </div>
        </div>
      )}
    </div>
  );
}
