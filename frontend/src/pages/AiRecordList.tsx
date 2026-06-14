import { useEffect, useState } from "react";
import { useParams } from "react-router-dom";
import { Table, Button, Space, Modal, Input, message } from "antd";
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
  const [genOpen, setGenOpen] = useState(false);
  const [genForm, setGenForm] = useState({ endpointId: "", count: "3" });

  const load = () => {
    Promise.all([listAiRecords(pid), listEndpoints(pid)])
      .then(([r, e]) => { setData(r); setEps(e); })
      .catch((er) => setError(er.message));
  };
  useEffect(load, [pid]);

  const handleGenerate = async () => {
    const epId = Number(genForm.endpointId);
    const count = Number(genForm.count);
    if (!genForm.endpointId.trim() || isNaN(epId)) {
      message.warning("请输入有效的接口 ID");
      return;
    }
    if (isNaN(count) || count < 1 || count > 10) {
      message.warning("生成数量需要为 1-10");
      return;
    }
    await generateTestCases(pid, epId, count);
    message.success("用例生成已提交");
    setGenOpen(false);
    setGenForm({ endpointId: "", count: "3" });
    load();
  };

  if (error) return <ErrorBlock message={error} onRetry={load} />;
  if (!data) return <Loading />;

  return (
    <div>
      <div style={{ marginBottom: 24, display: "flex", justifyContent: "space-between" }}>
        <div>
          <h1 className="page-title">AI 记录</h1>
          <p className="page-subtitle">AI 辅助生成测试用例草稿和失败摘要。所有 AI 输出需经过审核才会生效。</p>
        </div>
        <Button type="primary" icon={<RobotOutlined />} onClick={() => setGenOpen(true)}>生成用例</Button>
      </div>

      <Modal title="AI 生成测试用例" open={genOpen} onOk={handleGenerate}
        onCancel={() => setGenOpen(false)} okText="生成" cancelText="取消">
        <Space direction="vertical" style={{ width: "100%" }}>
          <Input allowClear placeholder="接口 ID" value={genForm.endpointId}
            onChange={(e) => setGenForm({ ...genForm, endpointId: e.target.value })} />
          <Input allowClear placeholder="生成数量 (1-10)" value={genForm.count}
            onChange={(e) => setGenForm({ ...genForm, count: e.target.value })} />
        </Space>
      </Modal>

      {data.length === 0 ? <Empty message="暂无 AI 记录" /> : (
        <div className="soft-card" style={{ padding: 0 }}>
          <Table<AiRecord> dataSource={data} rowKey="id" pagination={{ defaultPageSize: 5, pageSizeOptions: [5, 10, 15], showSizeChanger: true, showTotal: (t: number) => `共 ${t} 条` }}
            columns={[
              { title: "任务", dataIndex: "task_type", width: 130, render: (v: string) => taskTypeLabel(v) },
              { title: "关联", width: 140, render: (_, r) => r.related_type ? `${r.related_type} #${r.related_id}` : "-" },
              { title: "审核", dataIndex: "review_status", width: 100, render: (v: string) => <StatusBadge status={v} /> },
              { title: "时间", dataIndex: "created_at", width: 170, render: (v: string) => formatDateTime(v) },
              { title: "操作", width: 160, render: (_, r) => r.review_status === "pending_review" ? (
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
