import { useEffect, useState, useCallback, useRef } from "react";
import { useParams } from "react-router-dom";
import {
  Button,
  Tag,
  Space,
  Popconfirm,
  Input,
  message,
  Drawer,
  Table,
  Select,
  Tooltip,
  Switch,
  Modal,
  Empty as AntEmpty,
} from "antd";
import {
  PlusOutlined,
  EyeOutlined,
  EditOutlined,
  DeleteOutlined,
  ThunderboltOutlined,
  UpOutlined,
  DownOutlined,
} from "@ant-design/icons";
import {
  listTestSuites,
  createTestSuite,
  deleteTestSuite,
  updateTestSuite,
  addCaseToSuite,
  removeCaseFromSuite,
  enableSuiteCase,
  disableSuiteCase,
  reorderSuiteCases,
} from "../api/testSuites";
import { listTestCases } from "../api/testCases";
import type { TestSuite, TestCase, SuiteCaseLink } from "../types/models";
import {
  SourceCodeTag,
  StatusCodeTag,
  ErrorBlock,
  Empty,
  PriorityChip,
  CaseTypeCodeTag,
  SuiteTypeChip,
  JsonCodeEditor,
} from "../components";
import { formatDateTime, formatRelativeTime, suiteStatusLabel, suiteTypeLabel, sourceLabel, caseTypeLabel } from "../utils/labels";
import { filterByKeyword } from "../utils/search";

const RUNNER_READY = false;

const SUITE_TYPES = ["module", "flow", "smoke", "regression", "negative", "custom"];

const METHOD_COLORS: Record<string, string> = {
  GET: "#059669", POST: "#3b82f6", PUT: "#d97706", PATCH: "#8b5cf6", DELETE: "#ef4444",
};

function suiteStatusChip(ss: string) {
  const isActive = ss !== "disabled";
  return (
    <Tag
      style={{
        background: isActive ? "#EAF8F1" : "#F1F1F4",
        color: isActive ? "#2F8F66" : "#8B8797",
        border: "none",
        borderRadius: 6,
        fontWeight: 500,
        padding: "1px 10px",
      }}
    >
      {suiteStatusLabel(ss)}
    </Tag>
  );
}

function methodTag(m: string) {
  const c = METHOD_COLORS[m] || "#6b7280";
  return (
    <code style={{ background: c, color: "#fff", padding: "1px 7px", borderRadius: 4, fontWeight: 700, fontSize: 11, marginRight: 4 }}>
      {m}
    </code>
  );
}

interface CaseAvailability { ok: boolean; reason: string; }

function getAvailability(tc: SuiteCaseLink["test_case"], suiteCaseEnabled: boolean): CaseAvailability {
  if (!tc) return { ok: false, reason: "数据缺失" };
  if (!suiteCaseEnabled) return { ok: false, reason: "套件内停用" };
  if (tc.status === "draft") return { ok: false, reason: "草稿" };
  if (tc.status === "pending_review") return { ok: false, reason: "待审核" };
  if (tc.status === "disabled") return { ok: false, reason: "用例已禁用" };
  if (tc.endpoint_enabled === false) return { ok: false, reason: "关联接口已禁用" };
  if (!tc.step_count || tc.step_count === 0) return { ok: false, reason: "缺少测试步骤" };
  if (tc.status === "approved") return { ok: true, reason: "" };
  return { ok: false, reason: "不可执行" };
}

export function TestSuiteList() {
  const { projectId } = useParams<{ projectId: string }>();
  const pid = Number(projectId);

  const [data, setData] = useState<TestSuite[]>([]);
  const [error, setError] = useState<string | null>(null);
  const [loading, setLoading] = useState(true);
  const [keyword, setKeyword] = useState("");
  const debounceRef = useRef<ReturnType<typeof setTimeout> | null>(null);

  // Filter locally — full list → keyword → result
  const filteredData = filterByKeyword(data, keyword, (s) => [
    s.name,
    s.description ?? "",
    s.suite_type,
    suiteTypeLabel(s.suite_type),
    s.source,
    sourceLabel(s.source),
    s.status,
    suiteStatusLabel(s.status),
    (s.tags ?? []).join(" "),
  ]);

  // Create / Edit drawer
  const [editOpen, setEditOpen] = useState(false);
  const [editing, setEditing] = useState<TestSuite | null>(null);
  const [editName, setEditName] = useState("");
  const [editDesc, setEditDesc] = useState("");
  const [editType, setEditType] = useState("custom");
  const [editStop, setEditStop] = useState(true);
  const [editTags, setEditTags] = useState<string[]>([]);
  const [editVars, setEditVars] = useState("{}");
  const [editSaving, setEditSaving] = useState(false);

  // Detail drawer
  const [detailOpen, setDetailOpen] = useState(false);
  const [detailSuite, setDetailSuite] = useState<TestSuite | null>(null);

  // Manage cases modal
  const [addModalOpen, setAddModalOpen] = useState(false);
  const [addSuiteId, setAddSuiteId] = useState<number | null>(null);
  const [availCases, setAvailCases] = useState<TestCase[]>([]);
  const [selectedCaseIds, setSelectedCaseIds] = useState<number[]>([]);
  const [initialSelectedIds, setInitialSelectedIds] = useState<number[]>([]);
  const [modalSearchText, setModalSearchText] = useState("");

  // ── Load ───────────────────────────────────────────────────────────

  const load = useCallback(() => {
    setLoading(true);
    // Load all suites; frontend filters by keyword (MVP policy)
    listTestSuites(pid, { page: "1", page_size: "100" })
      .then((res) => { setData(res.items); setError(null); })
      .catch((e) => setError(e.message))
      .finally(() => setLoading(false));
  }, [pid]);

  useEffect(() => { load(); }, [load]);

  // ── Debounced keyword ──────────────────────────────────────────────

  const [searchText, setSearchText] = useState("");
  const handleSearchChange = (v: string) => {
    setSearchText(v);
    if (debounceRef.current) clearTimeout(debounceRef.current);
    debounceRef.current = setTimeout(() => setKeyword(v), 300);
  };

  // ── Create / Edit ──────────────────────────────────────────────────

  const openCreate = () => {
    setEditing(null);
    setEditName("");
    setEditDesc("");
    setEditType("custom");
    setEditStop(true);
    setEditTags([]);
    setEditVars("{}");
    setEditOpen(true);
  };

  const openEdit = (s: TestSuite) => {
    setEditing(s);
    setEditName(s.name);
    setEditDesc(s.description || "");
    setEditType(s.suite_type);
    setEditStop(s.stop_on_failure);
    setEditTags(s.tags || []);
    setEditVars(JSON.stringify(s.suite_variables || {}, null, 2));
    setEditOpen(true);
  };

  const handleSave = async () => {
    if (!editName.trim()) { message.warning("请输入套件名称"); return; }
    try {
      const parsed = JSON.parse(editVars);
      if (typeof parsed !== "object" || Array.isArray(parsed) || parsed === null) {
        message.error("套件变量必须是合法 JSON 对象"); return;
      }
    } catch {
      message.error("套件变量必须是合法 JSON 对象"); return;
    }
    setEditSaving(true);
    try {
      const payload: Record<string, unknown> = {
        name: editName.trim(),
        description: editDesc.trim() || null,
        suite_type: editType,
        stop_on_failure: editStop,
        tags: editTags,
        suite_variables: JSON.parse(editVars),
      };
      if (editing) {
        await updateTestSuite(editing.id, payload);
        message.success("套件已更新");
      } else {
        await createTestSuite(pid, payload);
        message.success("套件已创建");
      }
      setEditOpen(false);
      load();
    } catch (e) {
      message.error(`保存失败：${(e as Error).message}`);
    } finally {
      setEditSaving(false);
    }
  };

  // ── Detail / Cases ────────────────────────────────────────────────

  const openDetail = (s: TestSuite) => {
    setDetailSuite(s);
    setDetailOpen(true);
  };

  const refreshDetail = async (suiteId: number) => {
    const { getTestSuite } = await import("../api/testSuites");
    const s = await getTestSuite(suiteId);
    setDetailSuite(s);
    load();
  };

  const handleMoveUp = async (suiteId: number, tcId: number, order: number) => {
    const links = detailSuite?.case_links || [];
    if (order <= 1) return;
    const prev = links.find((l) => l.execution_order === order - 1);
    const items = [{ test_case_id: tcId, execution_order: order - 1 }];
    if (prev) items.push({ test_case_id: prev.test_case_id, execution_order: order });
    await reorderSuiteCases(suiteId, items);
    refreshDetail(suiteId);
  };

  const handleMoveDown = async (suiteId: number, tcId: number, order: number) => {
    const links = detailSuite?.case_links || [];
    if (order >= links.length) return;
    const next = links.find((l) => l.execution_order === order + 1);
    const items = [{ test_case_id: tcId, execution_order: order + 1 }];
    if (next) items.push({ test_case_id: next.test_case_id, execution_order: order });
    await reorderSuiteCases(suiteId, items);
    refreshDetail(suiteId);
  };

  const handleRemoveCase = async (suiteId: number, tcId: number) => {
    await removeCaseFromSuite(suiteId, tcId);
    message.success("用例已移出套件");
    refreshDetail(suiteId);
  };

  const handleToggleCase = async (suiteId: number, tcId: number, enabled: boolean) => {
    if (enabled) {
      await enableSuiteCase(suiteId, tcId);
    } else {
      await disableSuiteCase(suiteId, tcId);
    }
    refreshDetail(suiteId);
  };

  // ── Add cases modal ────────────────────────────────────────────────

  const openAddModal = async (suiteId: number) => {
    setAddSuiteId(suiteId);
    setModalSearchText("");
    try {
      const [casesRes, suiteRes] = await Promise.all([
        listTestCases(pid, { status: "approved", page: "1", page_size: "200" }),
        (async () => {
          const { getTestSuite } = await import("../api/testSuites");
          return getTestSuite(suiteId);
        })(),
      ]);
      setAvailCases(casesRes.items);
      const existingIds = (suiteRes.case_links ?? [])
        .map((l: { test_case_id: number }) => l.test_case_id)
        .filter((id: number) => casesRes.items.some((tc) => tc.id === id));
      setInitialSelectedIds(existingIds);
      setSelectedCaseIds(existingIds);
    } catch {
      setAvailCases([]);
      setInitialSelectedIds([]);
      setSelectedCaseIds([]);
    }
    setAddModalOpen(true);
  };

  const handleSyncCases = async () => {
    if (!addSuiteId) return;
    const toAdd = selectedCaseIds.filter((id) => !initialSelectedIds.includes(id));
    const toRemove = initialSelectedIds.filter((id) => !selectedCaseIds.includes(id));

    if (toAdd.length === 0 && toRemove.length === 0) {
      message.info("未检测到变更");
      return;
    }

    // Confirm removal if any
    if (toRemove.length > 0) {
      Modal.confirm({
        title: "确认变更",
        content: `本次将从套件中移除 ${toRemove.length} 个用例，但不会删除测试用例本身。是否继续？`,
        okText: "确认",
        cancelText: "取消",
        onOk: async () => {
          await doSync(addSuiteId, toAdd, toRemove);
        },
      });
    } else {
      await doSync(addSuiteId, toAdd, toRemove);
    }
  };

  const doSync = async (suiteId: number, toAdd: number[], toRemove: number[]) => {
    let added = 0;
    let removed = 0;
    for (const cid of toAdd) {
      try { await addCaseToSuite(suiteId, { test_case_id: cid }); added++; }
      catch (e) { message.error(`添加用例 ${cid} 失败：${(e as Error).message}`); }
    }
    for (const cid of toRemove) {
      try { await removeCaseFromSuite(suiteId, cid); removed++; }
      catch (e) { message.error(`移除用例 ${cid} 失败：${(e as Error).message}`); }
    }
    const parts = [];
    if (added > 0) parts.push(`添加 ${added} 个`);
    if (removed > 0) parts.push(`移除 ${removed} 个`);
    if (parts.length > 0) message.success(`已${parts.join("，")}`);
    setAddModalOpen(false);
    load();
  };

  // ── Delete ────────────────────────────────────────────────────────

  const handleToggleStopOnFailure = async (s: TestSuite, checked: boolean) => {
    try {
      await updateTestSuite(s.id, { stop_on_failure: checked });
      message.success("已更新失败时停止策略");
      load();
    } catch (e) {
      message.error(`更新失败：${(e as Error).message}`);
    }
  };

  const handleDelete = async (id: number) => {
    await deleteTestSuite(id);
    message.success("套件已删除");
    load();
  };

  // ── Render ────────────────────────────────────────────────────────

  if (error) return <ErrorBlock message={error} onRetry={load} />;

  return (
    <div>
      <div style={{ marginBottom: 24, display: "flex", justifyContent: "space-between", alignItems: "flex-start" }}>
        <div>
          <h1 className="page-title">测试套件</h1>
          <p className="page-subtitle">按模块、场景或业务流程组织测试用例，支持按序执行和跨步骤变量传递。</p>
        </div>
      </div>

      {/* Toolbar */}
      <div className="soft-toolbar" style={{ marginBottom: 20, display: "flex", justifyContent: "space-between", gap: 16, flexWrap: "wrap" }}>
        <Input
          allowClear
          placeholder="搜索套件名称或描述…"
          value={searchText}
          onChange={(e) => handleSearchChange(e.target.value)}
          style={{ width: 260 }}
        />
        <Button type="primary" icon={<PlusOutlined />} onClick={openCreate}>新建套件</Button>
      </div>

      {/* Suite cards */}
      {!loading && data.length === 0 ? (
        <Empty message="暂无测试套件" />
      ) : !loading && filteredData.length === 0 ? (
        <Empty message="暂无匹配的测试套件" />
      ) : (
        <>
          {filteredData.map((s) => (
            <div key={s.id} className="soft-card" style={{ marginBottom: 16, padding: 24 }}>
              <div style={{ display: "flex", justifyContent: "space-between", alignItems: "flex-start", marginBottom: 12 }}>
                <div style={{ display: "flex", alignItems: "center", gap: 10, flexWrap: "wrap" }}>
                  <h3 style={{ margin: 0, fontWeight: 600, color: "#2F2B3F" }}>{s.name}</h3>
                  <SourceCodeTag source={s.source} />
                  <SuiteTypeChip suiteType={s.suite_type} />
                  {suiteStatusChip(s.status)}
                </div>
                <Space size={4}>
                  <Tooltip title="查看详情"><Button size="small" icon={<EyeOutlined />} onClick={() => openDetail(s)} /></Tooltip>
                  <Tooltip title="编辑"><Button size="small" icon={<EditOutlined />} onClick={() => openEdit(s)} /></Tooltip>
                  <Tooltip title={!RUNNER_READY ? "测试执行器尚未接入，暂不能执行套件" : "执行套件"}>
                    <Button size="small" icon={<ThunderboltOutlined />} disabled />
                  </Tooltip>
                  <Tooltip title={s.status === "disabled" ? "该套件已停用，不能添加用例" : "添加用例"}>
                    <Button size="small" icon={<PlusOutlined />} onClick={() => openAddModal(s.id)} disabled={s.status === "disabled"} />
                  </Tooltip>
                  <Popconfirm title="确认删除该套件？" description="删除套件不会删除其中的测试用例。" onConfirm={() => handleDelete(s.id)} okText="确定" cancelText="取消">
                    <Tooltip title="删除"><Button size="small" danger icon={<DeleteOutlined />} /></Tooltip>
                  </Popconfirm>
                </Space>
              </div>
              {s.description && <p style={{ color: "#6D6780", margin: "0 0 8px", fontSize: 13 }}>{s.description}</p>}
              <div style={{ display: "flex", gap: 20, fontSize: 13, color: "#9A94AD", alignItems: "center", flexWrap: "wrap" }}>
                <span>用例：<b style={{ color: "#2F2B3F" }}>{s.case_count}</b></span>
                <Tooltip title={s.stop_on_failure ? "用例失败后停止执行后续用例" : "用例失败后继续执行后续用例"}>
                  <Space size={4}>
                    <span>失败时停止</span>
                    <Switch size="small" checked={s.stop_on_failure}
                      disabled={s.status === "disabled"}
                      onChange={(v) => handleToggleStopOnFailure(s, v)} />
                  </Space>
                </Tooltip>
                <span>创建：{formatDateTime(s.created_at)}</span>
                <Tooltip title={formatDateTime(s.updated_at)}>
                  <span>更新：{formatRelativeTime(s.updated_at)}</span>
                </Tooltip>
              </div>
            </div>
          ))}
        </>
      )}

      {/* Create / Edit Drawer */}
      <Drawer
        title={editing ? "编辑套件" : "新建套件"}
        open={editOpen}
        onClose={() => setEditOpen(false)}
        width={560}
        extra={
          <Space>
            <Button onClick={() => setEditOpen(false)}>取消</Button>
            <Button type="primary" onClick={handleSave} loading={editSaving}>保存</Button>
          </Space>
        }
      >
        {editing && (
          <div style={{ display: "flex", gap: 10, marginBottom: 16 }}>
            <SourceCodeTag source={editing.source} />
            {suiteStatusChip(editing.status)}
          </div>
        )}

        <div style={{ display: "flex", flexDirection: "column", gap: 22 }}>
          {/* Row 1: 名称 + 失败时停止 */}
          <div style={{ display: "flex", gap: 24, alignItems: "flex-start", flexWrap: "wrap" }}>
            <div style={{ flex: 1, minWidth: 200 }}>
              <div style={{ marginBottom: 4, fontSize: 13, fontWeight: 500, color: "#2F2B3F" }}>名称<span style={{ color: "#E76F7A" }}> *</span></div>
              <Input allowClear value={editName} onChange={(e) => setEditName(e.target.value)} placeholder="套件名称" />
            </div>
            <div style={{ width: 150, flexShrink: 0 }}>
              <div style={{ marginBottom: 4, fontSize: 13, fontWeight: 500, color: "#2F2B3F" }}>失败时停止</div>
              <Switch checked={editStop} onChange={setEditStop} />
            </div>
          </div>

          {/* Row 2: 类型 + 标签 */}
          <div style={{ display: "flex", gap: 24, alignItems: "flex-start", flexWrap: "wrap" }}>
            <div style={{ width: 260, flexShrink: 0 }}>
              <div style={{ marginBottom: 4, fontSize: 13, fontWeight: 500, color: "#2F2B3F" }}>类型</div>
              <Select
                value={editType}
                onChange={setEditType}
                style={{ width: "100%" }}
                options={SUITE_TYPES.map((t) => ({
                  value: t,
                  label: <SuiteTypeChip suiteType={t} />,
                }))}
              />
            </div>
            <div style={{ flex: 1, minWidth: 200 }}>
              <div style={{ marginBottom: 4, fontSize: 13, fontWeight: 500, color: "#2F2B3F" }}>标签</div>
              <Select mode="tags" placeholder="输入标签后回车" value={editTags} onChange={setEditTags} style={{ width: "100%" }} />
            </div>
          </div>

          {/* Row 3: 描述 */}
          <div>
            <div style={{ marginBottom: 4, fontSize: 13, fontWeight: 500, color: "#2F2B3F" }}>描述</div>
            <Input.TextArea allowClear value={editDesc} onChange={(e) => setEditDesc(e.target.value)} rows={2} />
          </div>

          {/* Block 4: 套件变量 JSON */}
          <div>
            <div style={{ marginBottom: 4, fontSize: 13, fontWeight: 500, color: "#2F2B3F" }}>套件变量 (JSON)</div>
            <JsonCodeEditor
              value={editVars}
              onChange={setEditVars}
              height={120}
            />
          </div>
        </div>
      </Drawer>

      {/* Detail Drawer */}
      <Drawer
        title={detailSuite?.name || "套件详情"}
        open={detailOpen}
        onClose={() => setDetailOpen(false)}
        width={800}
        destroyOnClose
        extra={
          detailSuite && detailSuite.status !== "disabled" ? (
            <Button type="primary" icon={<PlusOutlined />}
              onClick={() => { setDetailOpen(false); openAddModal(detailSuite.id); }}>
              添加用例
            </Button>
          ) : undefined
        }
      >
        {detailSuite && (
          <div>
            <div style={{ display: "flex", gap: 10, flexWrap: "wrap", marginBottom: 16 }}>
              <SourceCodeTag source={detailSuite.source} />
              <SuiteTypeChip suiteType={detailSuite.suite_type} />
              {suiteStatusChip(detailSuite.status)}
            </div>
            {detailSuite.description && <p style={{ color: "#6D6780", marginBottom: 12 }}>{detailSuite.description}</p>}
            {detailSuite.tags?.length > 0 && (
              <div style={{ marginBottom: 12 }}>
                {detailSuite.tags.map((t) => <Tag key={t}>{t}</Tag>)}
              </div>
            )}
            {(() => {
              const sorted = [...detailSuite.case_links].sort((a, b) => a.execution_order - b.execution_order);
              const executable = sorted.filter((l) => getAvailability(l.test_case, l.enabled).ok).length;
              const unavailable = detailSuite.case_count - executable;
              return (
                <>
                  <div style={{ display: "flex", gap: 24, fontSize: 13, color: "#9A94AD", marginBottom: 16, flexWrap: "wrap" }}>
                    <span>用例：<b style={{ color: "#2F2B3F" }}>{detailSuite.case_count}</b></span>
                    <span>可执行：<b style={{ color: "#2F8F66" }}>{executable}</b></span>
                    {unavailable > 0 && <span>不可执行：<b style={{ color: "#D94A5D" }}>{unavailable}</b></span>}
                    <span>失败时停止：{detailSuite.stop_on_failure ? "是" : "否"}</span>
                    <span>创建：{formatDateTime(detailSuite.created_at)}</span>
                  </div>
                  <div style={{ marginBottom: 16 }}>
                    <span style={{ fontWeight: 600, fontSize: 13, color: "#6F5ED6", marginBottom: 8, display: "block" }}>套件变量：</span>
                    <JsonCodeEditor
                      readOnly
                      value={JSON.stringify(detailSuite.suite_variables ?? {}, null, 2)}
                      onChange={() => {}}
                      height={200}
                    />
                  </div>
                  <h4 style={{ color: "#6F5ED6", fontWeight: 600, marginBottom: 12, fontSize: 14 }}>用例列表（{detailSuite.case_count}）</h4>
                  {detailSuite.case_count === 0 ? (
                    <div style={{ textAlign: "center", padding: 40, background: "#faf8ff", borderRadius: 14, border: "1px solid #ebe7ff" }}>
                      <AntEmpty
                        image={AntEmpty.PRESENTED_IMAGE_SIMPLE}
                        description={
                          <div>
                            <div style={{ fontWeight: 600, color: "#2F2B3F", marginBottom: 4 }}>暂无用例</div>
                            <div style={{ fontSize: 12, color: "#9A94AD" }}>
                              将已审核通过的测试用例加入该套件，用于后续按顺序执行。
                            </div>
                          </div>
                        }
                      >
                        <Button type="primary" icon={<PlusOutlined />}
                          onClick={() => {
                            setDetailOpen(false);
                            openAddModal(detailSuite.id);
                          }}>
                          添加用例
                        </Button>
                      </AntEmpty>
                    </div>
                  ) : (
                    <Table<SuiteCaseLink>
                      dataSource={sorted}
                      rowKey="id"
                      pagination={false}
                      size="small"
                      columns={[
                        { title: "#", width: 40, render: (_: unknown, __: SuiteCaseLink, idx: number) => idx + 1 },
                        {
                          title: "用例名称", width: 160,
                          render: (_: unknown, l: SuiteCaseLink) => (
                            <span style={{ fontWeight: 500, opacity: getAvailability(l.test_case, l.enabled).ok ? 1 : 0.5 }}>
                              {l.test_case?.name ?? `用例 ${l.test_case_id}`}
                            </span>
                          ),
                        },
                        {
                          title: "状态", width: 110,
                          render: (_: unknown, l: SuiteCaseLink) => (
                            l.test_case ? <StatusCodeTag status={l.test_case.status} /> : null
                          ),
                        },
                        {
                          title: "可执行性", width: 110,
                          render: (_: unknown, l: SuiteCaseLink) => {
                            const av = getAvailability(l.test_case, l.enabled);
                            return av.ok ? (
                              <Tag style={{ background: "#EAF8F1", color: "#2F8F66", border: "none", borderRadius: 4, fontSize: 10 }}>可执行</Tag>
                            ) : (
                              <Tag style={{ background: "#FFECEF", color: "#D94A5D", border: "none", borderRadius: 4, fontSize: 10 }}>{av.reason}</Tag>
                            );
                          },
                        },
                        {
                          title: "套件内启用", width: 90, align: "center",
                          render: (_: unknown, l: SuiteCaseLink) => (
                            <Tooltip title={l.enabled ? "该用例会参与套件执行" : "该用例已在当前套件中停用"}>
                              <Switch size="small" checked={l.enabled}
                                onChange={(v) => handleToggleCase(detailSuite.id, l.test_case_id, v)} />
                            </Tooltip>
                          ),
                        },
                        {
                          title: "操作", width: 140,
                          render: (_: unknown, l: SuiteCaseLink, idx: number) => (
                            <Space size={4}>
                              <Tooltip title="提前执行该用例">
                                <Button size="small" icon={<UpOutlined />} disabled={idx === 0}
                                  onClick={() => handleMoveUp(detailSuite.id, l.test_case_id, l.execution_order)} />
                              </Tooltip>
                              <Tooltip title="延后执行该用例">
                                <Button size="small" icon={<DownOutlined />} disabled={idx === sorted.length - 1}
                                  onClick={() => handleMoveDown(detailSuite.id, l.test_case_id, l.execution_order)} />
                              </Tooltip>
                              <Popconfirm title="移出套件？" onConfirm={() => handleRemoveCase(detailSuite.id, l.test_case_id)}>
                                <Tooltip title="移出"><Button size="small" danger icon={<DeleteOutlined />} /></Tooltip>
                              </Popconfirm>
                            </Space>
                          ),
                        },
                      ]}
                    />
                  )}
                </>
              );
            })()}
          </div>
        )}
      </Drawer>

      {/* Manage Cases Modal */}
      <Modal
        title="管理套件用例"
        open={addModalOpen}
        onOk={handleSyncCases}
        onCancel={() => setAddModalOpen(false)}
        okText="保存变更"
        cancelText="取消"
        width={960}
        okButtonProps={{
          disabled: (() => {
            const toAdd = selectedCaseIds.filter((id) => !initialSelectedIds.includes(id));
            const toRemove = initialSelectedIds.filter((id) => !selectedCaseIds.includes(id));
            return toAdd.length === 0 && toRemove.length === 0;
          })(),
        }}
        footer={(_, { OkBtn, CancelBtn }) => {
          const toAdd = selectedCaseIds.filter((id) => !initialSelectedIds.includes(id));
          const toRemove = initialSelectedIds.filter((id) => !selectedCaseIds.includes(id));
          const summary = [];
          if (toAdd.length > 0) summary.push(<span key="a" style={{ color: "#2F8F66" }}>将添加 {toAdd.length} 个用例</span>);
          if (toRemove.length > 0) summary.push(<span key="r" style={{ color: "#D94A5D" }}>将移除 {toRemove.length} 个用例</span>);
          if (summary.length === 0) summary.push(<span key="n" style={{ color: "#9A94AD" }}>未检测到变更</span>);
          return (
            <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center" }}>
              <span style={{ fontSize: 12 }}>{summary}</span>
              <Space>
                <CancelBtn />
                <OkBtn />
              </Space>
            </div>
          );
        }}
      >
        <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", marginBottom: 12 }}>
          <p style={{ color: "#6D6780", fontSize: 12, margin: 0 }}>
            已在套件中的用例默认勾选，取消勾选后将从套件中移除（不删除用例本身）。
          </p>
          <Input
            allowClear
            size="small"
            placeholder="搜索用例名称、类型、接口…"
            value={modalSearchText}
            onChange={(e) => setModalSearchText(e.target.value)}
            style={{ width: 240, flexShrink: 0 }}
          />
        </div>
        <Table<TestCase>
          dataSource={filterByKeyword(availCases, modalSearchText, (tc) => [
            tc.name, tc.description ?? "", tc.case_type, caseTypeLabel(tc.case_type),
            tc.priority, tc.endpoint_path ?? "", (tc.tags ?? []).join(" "),
          ])}
          rowKey="id"
          rowSelection={{
            selectedRowKeys: selectedCaseIds,
            onChange: (keys) => setSelectedCaseIds(keys as number[]),
          }}
          pagination={false}
          size="small"
          scroll={{ y: 400 }}
          locale={{
            emptyText: (
              <AntEmpty
                image={AntEmpty.PRESENTED_IMAGE_SIMPLE}
                description={
                  <div>
                    <div style={{ fontWeight: 600, color: "#2F2B3F", marginBottom: 4 }}>
                      {modalSearchText ? "暂无匹配的测试用例" : "暂无可管理用例"}
                    </div>
                    <div style={{ fontSize: 12, color: "#9A94AD" }}>
                      {modalSearchText
                        ? "请调整关键词后重试。"
                        : "当前项目暂无已审核通过的测试用例，或符合条件的用例已被禁用。"}
                    </div>
                  </div>
                }
              />
            ),
          }}
          columns={[
            { title: "名称", dataIndex: "name", width: 200 },
            { title: "类型", dataIndex: "case_type", width: 80, render: (v: string) => <CaseTypeCodeTag caseType={v} /> },
            { title: "优先级", dataIndex: "priority", width: 60, render: (v: string) => <PriorityChip priority={v} /> },
            {
              title: "关联接口", width: 180,
              render: (_: unknown, tc: TestCase) => tc.endpoint_method
                ? <span>{methodTag(tc.endpoint_method)}<code style={{ fontSize: 12 }}>{tc.endpoint_path}</code></span>
                : "-",
            },
            { title: "步骤", dataIndex: "step_count", width: 50, align: "center" as const },
            {
              title: "套件状态", width: 90,
              render: (_: unknown, tc: TestCase) => {
                const inSuite = initialSelectedIds.includes(tc.id);
                const checked = selectedCaseIds.includes(tc.id);
                if (inSuite && checked) {
                  return <Tag style={{ background: "#F0EDFF", color: "#6F5ED6", border: "none", borderRadius: 4, fontSize: 10 }}>已在套件中</Tag>;
                }
                if (inSuite && !checked) {
                  return <Tag style={{ background: "#FFECEF", color: "#D94A5D", border: "none", borderRadius: 4, fontSize: 10 }}>待移除</Tag>;
                }
                return <Tag style={{ background: "#EAF1FF", color: "#5277D6", border: "none", borderRadius: 4, fontSize: 10 }}>待添加</Tag>;
              },
            },
          ]}
        />
      </Modal>
    </div>
  );
}
