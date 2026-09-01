import { useEffect, useState } from "react";
import { useParams } from "react-router-dom";
import { Table, Button, Space, Card, Popconfirm, message } from "antd";
import { DeleteOutlined, ImportOutlined, PlaySquareOutlined } from "@ant-design/icons";
import { deleteImportedTestPack, listAvailableTestPacks, importTestPack, applyTestPack, listImportedTestPacks } from "../api/other";
import type { TestPackInfo, TestPack } from "../types/models";
import { Empty, Loading, ErrorBlock } from "../components";
import { formatDateTime } from "../utils/labels";

export function TestPackList() {
  const { projectId } = useParams<{ projectId: string }>();
  const pid = Number(projectId);
  const [available, setAvailable] = useState<TestPackInfo[]>([]);
  const [imported, setImported] = useState<TestPack[]>([]);
  const [error, setError] = useState<string | null>(null);
  const [loading, setLoading] = useState(true);
  const [msg, setMsg] = useState("");

  const load = () => {
    setLoading(true);
    Promise.all([listAvailableTestPacks(), listImportedTestPacks()])
      .then(([a, i]) => { setAvailable(a); setImported(i); })
      .catch((e) => setError(e.message))
      .finally(() => setLoading(false));
  };
  useEffect(load, [pid]);

  const handleImport = async (name: string) => {
    await importTestPack(name);
    message.success(`已导入 ${name}`);
    load();
  };

  const handleApply = async (name: string) => {
    const result = await applyTestPack(pid, name);
    setMsg(`已创建 ${result.cases} 个用例、${result.suites} 个套件`);
    message.success(`已应用 ${name}`);
    load();
  };

  const handleDeleteImported = async (pack: TestPack) => {
    await deleteImportedTestPack(pack.id);
    message.success(`已移除 ${pack.name} 的导入记录`);
    load();
  };

  if (error) return <ErrorBlock message={error} onRetry={load} />;
  if (loading) return <Loading />;

  return (
    <div>
      <div style={{ marginBottom: 24 }}>
        <h1 className="page-title">测试包</h1>
      </div>
      {msg && <p style={{ background: "#ede9fe", padding: "8px 16px", borderRadius: 8, color: "#5b21b6" }}>{msg}</p>}

      <Card title="磁盘可用" style={{ marginBottom: 16, borderRadius: 14, boxShadow: "0 4px 20px rgba(124, 58, 237, 0.08)" }}>
        {available.length === 0 ? <Empty message="未发现测试包" /> : (
          <Table<TestPackInfo> dataSource={available} rowKey="name"
            pagination={{ defaultPageSize: 5, pageSizeOptions: [5, 10], showTotal: (t: number) => `共 ${t} 条` }}
            columns={[
              { title: "名称", dataIndex: "name" },
              { title: "版本", dataIndex: "version", width: 100 },
              { title: "类型", dataIndex: "target_type", width: 160 },
              { title: "操作", width: 220, render: (_, r) => (
                <Space>
                  <Button size="small" icon={<ImportOutlined />} onClick={() => handleImport(r.name)}>导入</Button>
                  <Button size="small" icon={<PlaySquareOutlined />} onClick={() => handleApply(r.name)}>应用到项目</Button>
                </Space>
              )},
            ]}
          />
        )}
      </Card>

      <Card title="已导入记录" style={{ borderRadius: 14, boxShadow: "0 4px 20px rgba(124, 58, 237, 0.08)" }}>
        {imported.length === 0 ? <Empty message="暂无" /> : (
          <Table<TestPack> dataSource={imported} rowKey="id"
            pagination={{ defaultPageSize: 5, pageSizeOptions: [5, 10], showTotal: (t: number) => `共 ${t} 条` }}
            columns={[
              { title: "名称", dataIndex: "name" },
              { title: "版本", dataIndex: "version", width: 100 },
              { title: "导入时间", dataIndex: "imported_at", width: 180, render: (v: string | null) => formatDateTime(v) },
              { title: "操作", width: 88, render: (_, record) => <Popconfirm title="移除导入记录？" description="不会删除磁盘测试包或已应用到项目的资产。" onConfirm={() => handleDeleteImported(record)}><Button size="small" danger icon={<DeleteOutlined />} /></Popconfirm> },
            ]}
          />
        )}
      </Card>
    </div>
  );
}
