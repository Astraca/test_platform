import { useEffect, useState } from "react";
import { useParams } from "react-router-dom";
import { Card, Button, Tag, Space, Popconfirm, message } from "antd";
import { PlusOutlined, DeleteOutlined } from "@ant-design/icons";
import { listTestSuites, createTestSuite, deleteTestSuite, addCaseToSuite } from "../api/testSuites";
import { listTestCases } from "../api/testCases";
import type { TestSuite, TestCase } from "../types/models";
import { Loading, ErrorBlock, Empty } from "../components";

export function TestSuiteList() {
  const { projectId } = useParams<{ projectId: string }>();
  const pid = Number(projectId);
  const [data, setData] = useState<TestSuite[] | null>(null);
  const [cases, setCases] = useState<TestCase[]>([]);
  const [error, setError] = useState<string | null>(null);

  const load = () => {
    Promise.all([listTestSuites(pid), listTestCases(pid)])
      .then(([s, c]) => { setData(s); setCases(c); })
      .catch((e) => setError(e.message));
  };
  useEffect(load, [pid]);

  const handleCreate = async () => {
    const name = prompt("套件名称：");
    if (!name) return;
    await createTestSuite(pid, { name, source: "manual" });
    message.success("套件已创建");
    load();
  };

  const handleAddCase = async (suiteId: number) => {
    const caseId = prompt("要添加的用例 ID：");
    if (!caseId) return;
    await addCaseToSuite(suiteId, { test_case_id: Number(caseId), enabled: true });
    message.success("用例已添加");
    load();
  };

  if (error) return <ErrorBlock message={error} onRetry={load} />;
  if (!data) return <Loading />;

  return (
    <div>
      <div style={{ marginBottom: 24, display: "flex", justifyContent: "space-between" }}>
        <div>
          <h1 style={{ fontSize: 24, fontWeight: 700, color: "#2e1065", margin: "0 0 8px" }}>测试套件</h1>
          <p style={{ color: "#7c3aed", margin: 0 }}>按模块、场景或业务流程组织测试用例，支持按序执行和跨步骤变量传递。</p>
        </div>
        <Button type="primary" icon={<PlusOutlined />} onClick={handleCreate}>新建套件</Button>
      </div>

      {data.length === 0 ? <Empty message="暂无测试套件" /> : (
        data.map((s) => (
          <Card key={s.id}
            title={<span>{s.name} <Tag>{s.source}</Tag></span>}
            style={{ marginBottom: 16, borderRadius: 14, boxShadow: "0 4px 20px rgba(124, 58, 237, 0.08)" }}
            extra={
              <Space>
                <Button size="small" onClick={() => handleAddCase(s.id)}>添加用例</Button>
                <Popconfirm title="确定删除？" onConfirm={() => deleteTestSuite(s.id).then(load)}>
                  <Button size="small" danger icon={<DeleteOutlined />} />
                </Popconfirm>
              </Space>
            }
          >
            {s.description && <p style={{ color: "#7c3aed", marginBottom: 12 }}>{s.description}</p>}
            {s.tags?.length > 0 && <p>{(s.tags || []).map((t) => <Tag key={t}>{t}</Tag>)}</p>}
            <p>用例数量：{s.case_links?.length ?? 0}</p>
            {s.case_links?.length > 0 && (
              <div style={{ display: "flex", flexWrap: "wrap", gap: 8 }}>
                {s.case_links.map((link) => {
                  const tc = cases.find((c) => c.id === link.test_case_id);
                  return (
                    <Tag key={link.id} color={link.enabled ? "purple" : "default"}>
                      #{link.execution_order} {tc?.name ?? `用例 ${link.test_case_id}`}
                    </Tag>
                  );
                })}
              </div>
            )}
          </Card>
        ))
      )}
    </div>
  );
}
