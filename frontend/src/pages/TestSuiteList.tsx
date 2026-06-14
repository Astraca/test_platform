import { useEffect, useState } from "react";
import { useParams } from "react-router-dom";
import { Button, Tag, Space, Popconfirm, Input, message, Modal } from "antd";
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
  const [newName, setNewName] = useState("");
  const [addingCase, setAddingCase] = useState<{ suiteId: number; caseId: string } | null>(null);

  const load = () => {
    Promise.all([listTestSuites(pid), listTestCases(pid)])
      .then(([s, c]) => { setData(s); setCases(c.items); })
      .catch((e) => setError(e.message));
  };
  useEffect(load, [pid]);

  const handleCreate = async () => {
    if (!newName.trim()) {
      message.warning("请输入套件名称");
      return;
    }
    await createTestSuite(pid, { name: newName.trim(), source: "manual" });
    setNewName("");
    message.success("套件已创建");
    load();
  };

  const handleAddCase = async () => {
    if (!addingCase) return;
    const caseIdNum = Number(addingCase.caseId);
    if (!addingCase.caseId.trim() || isNaN(caseIdNum)) {
      message.warning("请输入有效的用例 ID");
      return;
    }
    await addCaseToSuite(addingCase.suiteId, { test_case_id: caseIdNum, enabled: true });
    message.success("用例已添加");
    setAddingCase(null);
    load();
  };

  if (error) return <ErrorBlock message={error} onRetry={load} />;
  if (!data) return <Loading />;

  return (
    <div>
      <div style={{ marginBottom: 24, display: "flex", justifyContent: "space-between" }}>
        <div>
          <h1 className="page-title">测试套件</h1>
          <p className="page-subtitle">按模块、场景或业务流程组织测试用例，支持按序执行和跨步骤变量传递。</p>
        </div>
      </div>

      <div className="soft-toolbar" style={{ marginBottom: 20 }}>
        <Space>
          <Input allowClear placeholder="套件名称" value={newName}
            onChange={(e) => setNewName(e.target.value)} onPressEnter={handleCreate}
            style={{ width: 220 }} />
          <Button type="primary" icon={<PlusOutlined />} onClick={handleCreate}>新建套件</Button>
        </Space>
      </div>

      <Modal title="添加用例" open={!!addingCase} onOk={handleAddCase}
        onCancel={() => setAddingCase(null)} okText="添加" cancelText="取消">
        <Input allowClear placeholder="输入用例 ID" value={addingCase?.caseId || ""}
          onChange={(e) => setAddingCase({ ...addingCase!, caseId: e.target.value })}
          onPressEnter={handleAddCase} />
      </Modal>

      {data.length === 0 ? <Empty message="暂无测试套件" /> : (
        data.map((s) => (
          <div key={s.id} className="soft-card" style={{ marginBottom: 16, padding: 24 }}>
            <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", marginBottom: 12 }}>
              <h3 style={{ margin: 0, fontWeight: 600, color: "#2F2B3F" }}>{s.name} <Tag>{s.source}</Tag></h3>
              <Space>
                <Button size="small" onClick={() => setAddingCase({ suiteId: s.id, caseId: "" })}>添加用例</Button>
                <Popconfirm title="确定删除？" onConfirm={() => deleteTestSuite(s.id).then(load)}>
                  <Button size="small" danger icon={<DeleteOutlined />} />
                </Popconfirm>
              </Space>
            </div>
            {s.description && <p style={{ color: "#6D6780", marginBottom: 12 }}>{s.description}</p>}
            {s.tags?.length > 0 && <p>{(s.tags || []).map((t) => <Tag key={t}>{t}</Tag>)}</p>}
            <p style={{ color: "#9A94AD", fontSize: 13 }}>用例数量：{s.case_links?.length ?? 0}</p>
            {s.case_links?.length > 0 && (
              <div style={{ display: "flex", flexWrap: "wrap", gap: 8, marginTop: 8 }}>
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
          </div>
        ))
      )}
    </div>
  );
}
