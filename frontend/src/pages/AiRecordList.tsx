import { useEffect, useState } from "react";
import { useParams } from "react-router-dom";
import { Table, Button, Space, message } from "antd";
import { RobotOutlined, CheckOutlined, CloseOutlined } from "@ant-design/icons";
import { listAiRecords, generateTestCases, reviewAiRecord } from "../api/other";
import { listEndpoints } from "../api/endpoints";
import type { AiRecord, Endpoint } from "../types/models";
import { StatusBadge, Loading, ErrorBlock, Empty } from "../components";
import { taskTypeLabel, formatDateTime } from "../utils/labels";

export function AiRecordList() {
  const { projectId } = useParams<{ projectId: string }>();
  const pid = Number(projectId);
  const [data, setData] = useState<AiRecord[] | null>(null);
  const [, setEps] = useState<Endpoint[]>([]);
  const [error, setError] = useState<string | null>(null);

  const load = () => {
    Promise.all([listAiRecords(pid), listEndpoints(pid)])
      .then(([r, e]) => { setData(r); setEps(e); })
      .catch((er) => setError(er.message));
  };
  useEffect(load, [pid]);

  const handleGenerate = async () => {
    const epId = prompt("要生成用例的接口 ID：");
    if (!epId) return;
    const count = Number(prompt("生成数量 (1-10)：", "3")) || 3;
    await generateTestCases(pid, Number(epId), Math.min(count, 10));
    message.success("用例生成已提交");
    load();
  };

  if (error) return <ErrorBlock message={error} onRetry={load} />;
  if (!data) return <Loading />;

  return (
    <div>
      <div style={{ marginBottom: 24, display: "flex", justifyContent: "space-between" }}>
        <div>
          <h1 style={{ fontSize: 24, fontWeight: 700, color: "#2e1065", margin: "0 0 8px" }}>AI 记录</h1>
          <p style={{ color: "#7c3aed", margin: 0 }}>AI 辅助生成测试用例草稿和失败摘要。所有 AI 输出需经过审核才会生效。</p>
        </div>
        <Button type="primary" icon={<RobotOutlined />} onClick={handleGenerate}>生成用例</Button>
      </div>

      {data.length === 0 ? <Empty message="暂无 AI 记录" /> : (
        <div style={{ background: "#fff", borderRadius: 14, boxShadow: "0 4px 20px rgba(124, 58, 237, 0.08)" }}>
          <Table<AiRecord>
            dataSource={data} rowKey="id" pagination={{ pageSize: 15 }}
            columns={[
              { title: "任务", dataIndex: "task_type", width: 130, render: (v: string) => taskTypeLabel(v) },
              { title: "关联", width: 140, render: (_, r) => r.related_type ? `${r.related_type} #${r.related_id}` : "-" },
              { title: "审核", dataIndex: "review_status", width: 100, render: (v: string) => <StatusBadge status={v} /> },
              { title: "时间", dataIndex: "created_at", width: 170, render: (v: string) => formatDateTime(v) },
              { title: "操作", width: 140, render: (_, r) => r.review_status === "pending_review" ? (
                <Space>
                  <Button size="small" icon={<CheckOutlined />} onClick={() => reviewAiRecord(r.id, "accept").then(load)}>采纳</Button>
                  <Button size="small" danger icon={<CloseOutlined />} onClick={() => reviewAiRecord(r.id, "reject").then(load)}>拒绝</Button>
                </Space>
              ) : null },
            ]}
          />
        </div>
      )}
    </div>
  );
}
