import { useEffect, useState, useCallback } from "react";
import { useParams } from "react-router-dom";
import {
  Table,
  Button,
  Select,
  Space,
  Popconfirm,
  Input,
  Dropdown,
  Drawer,
  Tag,
  Tooltip,
  message,
  Descriptions,
} from "antd";
import {
  PlusOutlined,
  EyeOutlined,
  EditOutlined,
  ThunderboltOutlined,
  MoreOutlined,
  DeleteOutlined,
  CheckOutlined,
  RollbackOutlined,
  StopOutlined,
  PlayCircleOutlined,
  CopyOutlined,
} from "@ant-design/icons";
import type { MenuProps } from "antd";
import {
  listTestCases,
  createTestCase,
  deleteTestCase,
  approveTestCase,
  returnTestCaseToDraft,
  disableTestCase,
  enableTestCase,
  duplicateTestCase,
  runTestCase,
} from "../api/testCases";
import type { TestCase } from "../types/models";
import {
  StatusCodeTag,
  SourceCodeTag,
  CaseTypeCodeTag,
  PriorityChip,
  ErrorBlock,
  Empty,
  TestCaseEditDrawer,
} from "../components";
import { formatDateTime } from "../utils/labels";

const STATUSES = ["draft", "pending_review", "approved", "disabled"];
const SOURCES = ["manual", "ai_generated", "imported", "testpack"];
const CASE_TYPES = ["api", "flow", "auth", "file_upload", "boundary", "negative", "performance_basic", "e2e"];
const PRIORITIES = ["P0", "P1", "P2", "P3"];

const METHOD_COLORS: Record<string, string> = {
  GET: "#059669",
  POST: "#3b82f6",
  PUT: "#d97706",
  PATCH: "#8b5cf6",
  DELETE: "#ef4444",
};

function methodTag(method: string) {
  const c = METHOD_COLORS[method] || "#6b7280";
  return (
    <code
      style={{
        background: c,
        color: "#fff",
        padding: "1px 7px",
        borderRadius: 4,
        fontWeight: 700,
        fontSize: 11,
        marginRight: 4,
      }}
    >
      {method}
    </code>
  );
}

/** Check if a test case meets minimum conditions for approval */
function canApprove(tc: TestCase): { ok: boolean; reason?: string } {
  if (!tc.name || !tc.name.trim()) return { ok: false, reason: "用例名称为空" };
  if (tc.status === "disabled") return { ok: false, reason: "已禁用的用例不能直接审核" };
  if (!tc.steps || tc.steps.length === 0) return { ok: false, reason: "用例缺少执行步骤，不能审核通过" };
  for (const step of tc.steps) {
    if (!step.method || !step.method.trim()) return { ok: false, reason: "步骤缺少请求方法，不能审核通过" };
    if (!step.path || !step.path.trim()) return { ok: false, reason: "步骤缺少请求路径，不能审核通过" };
    if (!step.assertions || step.assertions.length === 0)
      return { ok: false, reason: `步骤「${step.name || '未命名'}」缺少断言，不能审核通过` };
  }
  return { ok: true };
}

export function TestCaseList() {
  const { projectId } = useParams<{ projectId: string }>();
  const pid = Number(projectId);

  const [data, setData] = useState<TestCase[]>([]);
  const [total, setTotal] = useState(0);
  const [error, setError] = useState<string | null>(null);
  const [loading, setLoading] = useState(true);

  // Filters
  const [filter, setFilter] = useState({
    keyword: "",
    status: "",
    source: "",
    case_type: "",
    priority: "",
  });
  const [page, setPage] = useState(1);
  const [pageSize, setPageSize] = useState(5);

  // New case
  const [newName, setNewName] = useState("");

  // Detail drawer
  const [detailOpen, setDetailOpen] = useState(false);
  const [detailCase, setDetailCase] = useState<TestCase | null>(null);

  // Edit drawer
  const [editOpen, setEditOpen] = useState(false);
  const [editCase, setEditCase] = useState<TestCase | null>(null);
  const [editDrawerClass, setEditDrawerClass] = useState("");

  // ── Data loading ──────────────────────────────────────────────────────

  const load = useCallback(() => {
    setLoading(true);
    const params: Record<string, string> = {
      page: String(page),
      page_size: String(pageSize),
    };
    if (filter.keyword) params.keyword = filter.keyword;
    if (filter.status) params.status = filter.status;
    if (filter.source) params.source = filter.source;
    if (filter.case_type) params.case_type = filter.case_type;
    if (filter.priority) params.priority = filter.priority;

    listTestCases(pid, params)
      .then((res) => {
        setData(res.items);
        setTotal(res.total);
        setError(null);
      })
      .catch((e) => setError(e.message))
      .finally(() => setLoading(false));
  }, [pid, filter, page, pageSize]);

  useEffect(() => { load(); }, [load]);

  // Reset to page 1 when filters change
  useEffect(() => { setPage(1); }, [filter]);

  // ── Actions ───────────────────────────────────────────────────────────

  const handleCreate = async () => {
    if (!newName.trim()) {
      message.warning("请输入用例名称");
      return;
    }
    try {
      const created = await createTestCase(pid, {
        name: newName.trim(),
        source: "manual",
        steps: [],
      });
      setNewName("");
      message.success("用例已创建，请完善类型、优先级和步骤");
      // Refresh list and open edit drawer for the new case
      const params: Record<string, string> = { page: "1", page_size: String(pageSize) };
      const res = await listTestCases(pid, params);
      setData(res.items);
      setTotal(res.total);
      // Find the newly created case in the list
      const fresh = res.items.find((tc) => tc.id === created.id);
      if (fresh) {
        setEditCase(fresh);
        setEditDrawerClass("edit-drawer-enter");
        // Brief delay to let the list render before the drawer slides in
        setTimeout(() => {
          setEditOpen(true);
        }, 150);
      }
    } catch (e) {
      message.error(`创建失败：${(e as Error).message}`);
    }
  };

  const handleApprove = async (tc: TestCase) => {
    const check = canApprove(tc);
    if (!check.ok) {
      message.warning(check.reason);
      return;
    }
    try {
      await approveTestCase(tc.id);
      message.success("用例已审核通过");
      load();
    } catch (e) {
      message.error(`审核失败：${(e as Error).message}`);
    }
  };

  const handleReturnToDraft = async (id: number) => {
    await returnTestCaseToDraft(id);
    message.success("已退回草稿");
    load();
  };

  const handleDisable = async (id: number) => {
    await disableTestCase(id);
    message.success("用例已禁用");
    load();
  };

  const handleEnable = async (id: number) => {
    await enableTestCase(id);
    message.success("用例已启用（草稿状态）");
    load();
  };

  const handleDuplicate = async (id: number) => {
    try {
      await duplicateTestCase(id);
      message.success("用例已复制");
      load();
    } catch (e) {
      message.error(`复制失败：${(e as Error).message}`);
    }
  };

  const handleRun = async (tc: TestCase) => {
    // Guard: only approved can execute
    if (tc.status !== "approved") return;

    try {
      await runTestCase(tc.id);
      message.success(`用例 "${tc.name}" 执行完成`);
    } catch (e) {
      message.error(`执行失败：${(e as Error).message}`);
    }
  };

  const handleDelete = async (id: number) => {
    try {
      await deleteTestCase(id);
      message.success("用例已删除");
      load();
    } catch (e) {
      message.error(`删除失败：${(e as Error).message}`);
    }
  };

  const openDetail = (tc: TestCase) => {
    setDetailCase(tc);
    setDetailOpen(true);
  };

  const openEdit = (tc: TestCase) => {
    setEditCase(tc);
    setEditDrawerClass("");
    setEditOpen(true);
  };

  // ── Render helpers ────────────────────────────────────────────────────

  const renderEndpoint = (tc: TestCase) => {
    if (tc.endpoint_method && tc.endpoint_path) {
      return (
        <span>
          {methodTag(tc.endpoint_method)}
          <code style={{ fontSize: 13 }}>{tc.endpoint_path}</code>
        </span>
      );
    }
    if (tc.case_type === "flow") {
      return <span style={{ color: "#5277D6" }}>多接口流程</span>;
    }
    return <span style={{ color: "#9a94ad" }}>-</span>;
  };

  /** Get tooltip for execute button based on status */
  const executeTooltip = (tc: TestCase): string => {
    switch (tc.status) {
      case "draft": return "草稿用例未完成审核，不能执行";
      case "pending_review": return "待审核用例不能执行，请先完成审核";
      case "disabled": return "已禁用用例不能执行";
      case "approved": return "执行此用例";
      default: return "不能执行";
    }
  };

  const renderActions = (tc: TestCase) => {
    const items: MenuProps["items"] = [];

    // Approve: draft or pending_review
    if (tc.status === "draft" || tc.status === "pending_review") {
      const check = canApprove(tc);
      items.push({
        key: "approve",
        icon: <CheckOutlined />,
        label: check.ok ? "审核通过" : (
          <Tooltip title={check.reason}>
            <span style={{ color: "#9a94ad" }}>审核通过（不满足条件）</span>
          </Tooltip>
        ),
        disabled: !check.ok,
        onClick: () => { if (check.ok) handleApprove(tc); },
      });
    }

    // Return to draft: pending_review only
    if (tc.status === "pending_review") {
      items.push({
        key: "return",
        icon: <RollbackOutlined />,
        label: "退回草稿",
        onClick: () => handleReturnToDraft(tc.id),
      });
    }

    // Disable: approved only
    if (tc.status === "approved") {
      items.push({
        key: "disable",
        icon: <StopOutlined />,
        label: "禁用",
        onClick: () => handleDisable(tc.id),
      });
    }

    // Enable: disabled only
    if (tc.status === "disabled") {
      items.push({
        key: "enable",
        icon: <PlayCircleOutlined />,
        label: "启用",
        onClick: () => handleEnable(tc.id),
      });
    }

    // Duplicate: all
    items.push({
      key: "duplicate",
      icon: <CopyOutlined />,
      label: "复制",
      onClick: () => handleDuplicate(tc.id),
    });

    // Delete: all (with extra confirm for approved)
    const deleteConfirm = tc.status === "approved"
      ? "此用例已审核通过且可能有执行记录，确定删除？"
      : "删除后不可恢复，确定删除？";
    items.push({ type: "divider" });
    items.push({
      key: "delete",
      icon: <DeleteOutlined />,
      label: (
        <Popconfirm
          title={deleteConfirm}
          onConfirm={() => handleDelete(tc.id)}
          okText="确定删除"
          cancelText="取消"
        >
          <span>删除</span>
        </Popconfirm>
      ),
      danger: true,
    });

    const canEdit = tc.status !== "disabled";

    return (
      <Space size="small">
        <Button size="small" icon={<EyeOutlined />} onClick={() => openDetail(tc)} title="查看" />
        <Button size="small" icon={<EditOutlined />} onClick={() => openEdit(tc)} title="编辑" disabled={!canEdit} />
        <Tooltip title={executeTooltip(tc)}>
          <Button
            size="small"
            icon={<ThunderboltOutlined />}
            onClick={() => handleRun(tc)}
            disabled={tc.status !== "approved"}
            title="执行"
          />
        </Tooltip>
        <Dropdown menu={{ items }} trigger={["click"]}>
          <Button size="small" icon={<MoreOutlined />} />
        </Dropdown>
      </Space>
    );
  };

  // ── Render ────────────────────────────────────────────────────────────

  if (error) return <ErrorBlock message={error} onRetry={load} />;

  return (
    <div>
      {/* Header */}
      <div style={{ marginBottom: 24, display: "flex", justifyContent: "space-between", alignItems: "flex-start" }}>
        <div>
          <h1 className="page-title">测试用例</h1>
          <p className="page-subtitle">
            管理接口测试用例和流程测试用例。AI 生成的用例默认为"待审核"状态。
          </p>
        </div>
      </div>

      {/* Toolbar — left filters, right button */}
      <div
        className="soft-toolbar"
        style={{
          marginBottom: 20,
          display: "flex",
          justifyContent: "space-between",
          alignItems: "flex-start",
          gap: 16,
          flexWrap: "wrap",
        }}
      >
        {/* Left: filters */}
        <Space wrap size="middle">
          <Input
            allowClear
            placeholder="搜索用例名称或描述…"
            value={filter.keyword}
            onChange={(e) => setFilter({ ...filter, keyword: e.target.value })}
            style={{ width: 200 }}
          />
          <Select
            placeholder="全部状态"
            allowClear
            style={{ width: 130 }}
            value={filter.status || undefined}
            onChange={(v) => setFilter({ ...filter, status: v || "" })}
            options={STATUSES.map((s) => ({ value: s, label: <StatusCodeTag status={s} /> }))}
          />
          <Select
            placeholder="全部来源"
            allowClear
            style={{ width: 130 }}
            value={filter.source || undefined}
            onChange={(v) => setFilter({ ...filter, source: v || "" })}
            options={SOURCES.map((s) => ({ value: s, label: <SourceCodeTag source={s} /> }))}
          />
          <Select
            placeholder="全部类型"
            allowClear
            style={{ width: 145 }}
            value={filter.case_type || undefined}
            onChange={(v) => setFilter({ ...filter, case_type: v || "" })}
            options={CASE_TYPES.map((t) => ({ value: t, label: <CaseTypeCodeTag caseType={t} /> }))}
          />
          <Select
            placeholder="全部优先级"
            allowClear
            style={{ width: 140 }}
            value={filter.priority || undefined}
            onChange={(v) => setFilter({ ...filter, priority: v || "" })}
            options={PRIORITIES.map((p) => ({ value: p, label: <PriorityChip priority={p} /> }))}
          />
        </Space>

        {/* Right: create button */}
        <Space wrap size="middle">
          <Input
            allowClear
            placeholder="用例名称"
            value={newName}
            onChange={(e) => setNewName(e.target.value)}
            onPressEnter={handleCreate}
            style={{ width: 180 }}
          />
          <Button type="primary" icon={<PlusOutlined />} onClick={handleCreate} style={{ flexShrink: 0 }}>
            新建用例
          </Button>
        </Space>

      </div>

      {/* Table */}
      {!loading && data.length === 0 ? (
        <Empty message="暂无用例" />
      ) : (
        <div className="soft-card" style={{ padding: 0 }}>
          <Table<TestCase>
            dataSource={data}
            rowKey="id"
            loading={loading}
            pagination={{
              current: page,
              pageSize: pageSize,
              total: total,
              showSizeChanger: true,
              pageSizeOptions: [5, 10, 15],
              showTotal: (t: number) => `共 ${t} 条测试用例`,
              onChange: (p, ps) => {
                setPage(p);
                setPageSize(ps);
              },
            }}
            columns={[
              {
                title: "名称",
                dataIndex: "name",
                render: (v: string, r: TestCase) => (
                  <a
                    onClick={() => openDetail(r)}
                    style={{ fontWeight: 600, color: "#6F5ED6", cursor: "pointer" }}
                  >
                    {v}
                  </a>
                ),
              },
              {
                title: "状态",
                dataIndex: "status",
                width: 100,
                render: (v: string) => <StatusCodeTag status={v} />,
              },
              {
                title: "来源",
                dataIndex: "source",
                width: 90,
                render: (v: string) => <SourceCodeTag source={v} />,
              },
              {
                title: "类型",
                dataIndex: "case_type",
                width: 95,
                render: (v: string) => <CaseTypeCodeTag caseType={v} />,
              },
              {
                title: "关联接口",
                width: 200,
                render: (_: unknown, r: TestCase) => renderEndpoint(r),
              },
              {
                title: "优先级",
                dataIndex: "priority",
                width: 70,
                render: (v: string) => <PriorityChip priority={v} />,
              },
              {
                title: "步骤",
                dataIndex: "step_count",
                width: 60,
                align: "center",
                render: (v: number) => (
                  <span style={{ fontWeight: 500, color: "#6D6780" }}>{v}</span>
                ),
              },
              {
                title: "创建时间",
                dataIndex: "created_at",
                width: 160,
                sorter: (a: TestCase, b: TestCase) =>
                  a.created_at.localeCompare(b.created_at), 
                render: (v: string) => (
                  <code style={{ fontSize: 12, whiteSpace: "nowrap" }}>
                    {formatDateTime(v)}
                  </code>
                ),
              },
              {
                title: "操作",
                width: 180,
                render: (_: unknown, r: TestCase) => renderActions(r),
              },
            ]}
          />
        </div>
      )}

      {/* Detail Drawer */}
      <Drawer
        title="用例详情"
        open={detailOpen}
        onClose={() => setDetailOpen(false)}
        width={680}
        destroyOnClose
      >
        {detailCase && (
          <div>
            <Descriptions column={2} size="small" bordered style={{ marginBottom: 24 }}>
              <Descriptions.Item label="名称">{detailCase.name}</Descriptions.Item>
              <Descriptions.Item label="状态">
                <StatusCodeTag status={detailCase.status} />
              </Descriptions.Item>
              <Descriptions.Item label="来源">
                <SourceCodeTag source={detailCase.source} />
              </Descriptions.Item>
              <Descriptions.Item label="类型">
                <CaseTypeCodeTag caseType={detailCase.case_type} />
              </Descriptions.Item>
              <Descriptions.Item label="优先级">
                <PriorityChip priority={detailCase.priority} />
              </Descriptions.Item>
              <Descriptions.Item label="关联接口">
                {detailCase.endpoint_method && detailCase.endpoint_path
                  ? <span>{methodTag(detailCase.endpoint_method)}<code>{detailCase.endpoint_path}</code></span>
                  : "-"}
              </Descriptions.Item>
              <Descriptions.Item label="描述" span={2}>
                {detailCase.description || "-"}
              </Descriptions.Item>
              <Descriptions.Item label="标签" span={2}>
                {detailCase.tags?.length
                  ? detailCase.tags.map((t) => <Tag key={t}>{t}</Tag>)
                  : "-"}
              </Descriptions.Item>
              <Descriptions.Item label="创建时间">
                {formatDateTime(detailCase.created_at)}
              </Descriptions.Item>
              <Descriptions.Item label="更新时间">
                {formatDateTime(detailCase.updated_at)}
              </Descriptions.Item>
            </Descriptions>

            <h3 style={{ fontSize: 16, fontWeight: 600, color: "#2f2b3f", marginBottom: 12 }}>
              测试步骤（{detailCase.step_count}）
            </h3>
            {detailCase.steps.map((step, idx) => (
              <div
                key={step.id || idx}
                style={{
                  background: "#faf8ff",
                  border: "1px solid #ebe7ff",
                  borderRadius: 12,
                  padding: 14,
                  marginBottom: 10,
                }}
              >
                <div style={{ marginBottom: 8, fontWeight: 600, color: "#2f2b3f" }}>
                  步骤 {step.step_order}：{step.name}
                </div>
                <Space size="middle" wrap>
                  <span>
                    {methodTag(step.method)}
                    <code>{step.path}</code>
                  </span>
                  {step.timeout_seconds && (
                    <span style={{ color: "#9a94ad", fontSize: 12 }}>
                      超时 {step.timeout_seconds}s
                    </span>
                  )}
                  {step.continue_on_failure && (
                    <Tag color="warning" style={{ fontSize: 11 }}>失败继续</Tag>
                  )}
                </Space>
                {step.assertions.length > 0 && (
                  <div style={{ marginTop: 8 }}>
                    <span style={{ fontSize: 12, color: "#6D6780", fontWeight: 500 }}>断言：</span>
                    {step.assertions.map((a, i) => (
                      <Tag key={i} color="purple" style={{ fontSize: 11, marginTop: 4 }}>
                        {a.type}
                        {a.operator ? ` ${a.operator}` : ""}
                        {a.expected !== undefined ? ` ${JSON.stringify(a.expected)}` : ""}
                      </Tag>
                    ))}
                  </div>
                )}
                {step.extractors.length > 0 && (
                  <div style={{ marginTop: 8 }}>
                    <span style={{ fontSize: 12, color: "#6D6780", fontWeight: 500 }}>提取器：</span>
                    {step.extractors.map((e, i) => (
                      <Tag key={i} color="blue" style={{ fontSize: 11, marginTop: 4 }}>
                        {e.name} ← {e.source}:{e.path}
                      </Tag>
                    ))}
                  </div>
                )}
              </div>
            ))}
          </div>
        )}
      </Drawer>

      {/* Edit Drawer */}
      {editCase && (
        <TestCaseEditDrawer
          testCase={editCase}
          open={editOpen}
          onClose={() => { setEditOpen(false); setEditCase(null); setEditDrawerClass(""); }}
          onSaved={load}
          className={editDrawerClass}
        />
      )}
    </div>
  );
}
