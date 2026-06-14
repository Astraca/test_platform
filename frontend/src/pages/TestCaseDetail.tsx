import { useEffect, useState } from "react";
import { useParams, useNavigate } from "react-router-dom";
import { Button, Card, Tag, Select, Descriptions, Space } from "antd";
import { ArrowLeftOutlined } from "@ant-design/icons";
import { getTestCase, updateTestCase } from "../api/testCases";
import { listEndpoints } from "../api/endpoints";
import type { TestCase, Endpoint } from "../types/models";
import { StatusBadge, Loading, ErrorBlock } from "../components";
import { sourceLabel } from "../utils/labels";

export function TestCaseDetail() {
  const { projectId, caseId } = useParams<{ projectId: string; caseId: string }>();
  const nav = useNavigate();
  const pid = Number(projectId);
  const cid = Number(caseId);
  const [tc, setTc] = useState<TestCase | null>(null);
  const [eps, setEps] = useState<Endpoint[]>([]);
  const [error, setError] = useState<string | null>(null);

  const load = () => {
    Promise.all([getTestCase(cid), listEndpoints(pid)])
      .then(([c, e]) => { setTc(c); setEps(e); })
      .catch((e) => setError(e.message));
  };
  useEffect(load, [cid, pid]);

  const handleBindEp = async (epId: number | null) => {
    await updateTestCase(cid, { endpoint_id: epId });
    load();
  };

  if (error) return <ErrorBlock message={error} onRetry={load} />;
  if (!tc) return <Loading />;

  return (
    <div>
      <Button icon={<ArrowLeftOutlined />} onClick={() => nav(`/projects/${pid}/test-cases`)} style={{ marginBottom: 16 }}>返回</Button>
      <h1 style={{ fontSize: 24, fontWeight: 700, color: "#2e1065", margin: "0 0 16px" }}>{tc.name}</h1>

      <Card style={{ marginBottom: 16, borderRadius: 14, boxShadow: "0 4px 20px rgba(124, 58, 237, 0.08)" }}>
        <Space wrap size="middle">
          <span>状态：<StatusBadge status={tc.status} /></span>
          <span>来源：{sourceLabel(tc.source)}</span>
          <span>优先级：<Tag>{tc.priority}</Tag></span>
          <span>接口：
            <Select
              size="small"
              style={{ width: 220 }}
              value={tc.endpoint_id ?? undefined}
              placeholder="绑定接口"
              allowClear
              onChange={(v) => handleBindEp(v ?? null)}
              options={eps.map((ep) => ({ value: ep.id, label: `${ep.method} ${ep.path}` }))}
            />
          </span>
        </Space>
        {tc.description && <p style={{ marginTop: 12, color: "#7c3aed" }}>{tc.description}</p>}
        <p style={{ marginTop: 8 }}>
          {tc.tags?.map((t) => <Tag key={t} color="purple">{t}</Tag>)}
        </p>
      </Card>

      <h2 style={{ fontSize: 18, fontWeight: 600, color: "#2e1065", marginBottom: 12 }}>步骤（{tc.steps?.length ?? 0}）</h2>
      {tc.steps?.map((step, i) => (
        <Card key={step.id ?? i} size="small" title={`步骤 ${i + 1}：${step.name}`}
          style={{ marginBottom: 12, borderRadius: 12, boxShadow: "0 2px 12px rgba(124, 58, 237, 0.05)" }}>
          <Descriptions column={2} size="small">
            <Descriptions.Item label="方法"><code style={{ color: "#7c3aed", fontWeight: 600 }}>{step.method}</code></Descriptions.Item>
            <Descriptions.Item label="路径"><code>{step.path}</code></Descriptions.Item>
            {Object.keys(step.headers).length > 0 && <Descriptions.Item label="Headers" span={2}><pre>{JSON.stringify(step.headers, null, 2)}</pre></Descriptions.Item>}
            {step.request_body && Object.keys(step.request_body).length > 0 && <Descriptions.Item label="Body" span={2}><pre>{JSON.stringify(step.request_body, null, 2)}</pre></Descriptions.Item>}
          </Descriptions>
          {step.assertions?.length > 0 && (
            <div style={{ marginTop: 12 }}>
              <strong style={{ fontSize: 13 }}>断言：</strong>
              {step.assertions.map((a, j) => (
                <Tag key={j} style={{ marginBottom: 4 }}>{a.type} {a.operator} {JSON.stringify(a.expected)}</Tag>
              ))}
            </div>
          )}
          {step.extractors?.length > 0 && (
            <div style={{ marginTop: 8 }}>
              <strong style={{ fontSize: 13 }}>提取器：</strong>
              {step.extractors.map((e, j) => (
                <Tag key={j} color="purple" style={{ marginBottom: 4 }}>{e.name} ← {e.source}:{e.path}</Tag>
              ))}
            </div>
          )}
          {step.continue_on_failure && <Tag color="warning">失败继续</Tag>}
          {step.timeout_seconds && <Tag>超时 {step.timeout_seconds}s</Tag>}
        </Card>
      ))}
    </div>
  );
}
