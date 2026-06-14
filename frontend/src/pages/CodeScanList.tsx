import { useEffect, useState } from "react";
import { useParams } from "react-router-dom";
import { Table, Button, Space, Card, message } from "antd";
import { CodeOutlined, BugOutlined, PercentageOutlined } from "@ant-design/icons";
import { listCodeScans, createCodeScan } from "../api/other";
import type { CodeScanRun } from "../types/models";
import { StatusBadge, Loading, ErrorBlock, Empty } from "../components";
import { scanTypeLabel, formatDateTime } from "../utils/labels";

export function CodeScanList() {
  const { projectId } = useParams<{ projectId: string }>();
  const pid = Number(projectId);
  const [data, setData] = useState<CodeScanRun[] | null>(null);
  const [error, setError] = useState<string | null>(null);

  const load = () => {
    listCodeScans(pid).then(setData).catch((e) => setError(e.message));
  };
  useEffect(load, [pid]);

  const handleScan = async (scanType: string) => {
    await createCodeScan(pid, { scan_type: scanType });
    message.success("扫描已提交");
    load();
  };

  if (error) return <ErrorBlock message={error} onRetry={load} />;
  if (!data) return <Loading />;

  return (
    <div>
      <div style={{ marginBottom: 24 }}>
        <h1 style={{ fontSize: 24, fontWeight: 700, color: "#2e1065", margin: "0 0 8px" }}>代码扫描</h1>
        <p style={{ color: "#7c3aed", margin: 0 }}>对平台自身代码执行质量扫描。命令白名单化，不会执行任意用户输入。</p>
      </div>

      <Card title="触发扫描" style={{ marginBottom: 20, borderRadius: 14, boxShadow: "0 4px 20px rgba(124, 58, 237, 0.08)" }}>
        <Space wrap>
          <Button icon={<CodeOutlined />} onClick={() => handleScan("ruff")}>Ruff 检查</Button>
          <Button icon={<BugOutlined />} onClick={() => handleScan("pytest")}>Pytest 测试</Button>
          <Button icon={<PercentageOutlined />} onClick={() => handleScan("coverage")}>覆盖率</Button>
        </Space>
      </Card>

      {data.length === 0 ? <Empty message="暂无扫描记录" /> : (
        <div style={{ background: "#fff", borderRadius: 14, boxShadow: "0 4px 20px rgba(124, 58, 237, 0.08)" }}>
          <Table<CodeScanRun>
            dataSource={data} rowKey="id" pagination={{ defaultPageSize: 5, pageSizeOptions: [5, 10, 15], showSizeChanger: true, showTotal: (t: number) => `共 ${t} 条` }}
            columns={[
              { title: "类型", dataIndex: "scan_type", width: 100, render: (v: string) => scanTypeLabel(v) },
              { title: "状态", dataIndex: "status", width: 100, render: (v: string) => <StatusBadge status={v} /> },
              { title: "问题数", dataIndex: "issue_count", width: 80 },
              { title: "命令", dataIndex: "command", render: (v: string) => <code style={{ fontSize: 12 }}>{v}</code> },
              { title: "完成时间", dataIndex: "finished_at", width: 170, render: (v: string | null) => formatDateTime(v) },
            ]}
          />
        </div>
      )}
    </div>
  );
}
