import { useEffect, useState, useCallback, useRef } from "react";
import {
  Drawer,
  Form,
  Input,
  Select,
  Button,
  Space,
  Popconfirm,
  message,
  Divider,
  Tag,
  Modal,
  Alert,
} from "antd";
import {
  PlusOutlined,
  DeleteOutlined,
} from "@ant-design/icons";
import { updateTestCase } from "../api/testCases";
import { listEndpoints } from "../api/endpoints";
import type { TestCase, TestStep, Endpoint } from "../types/models";
import {
  StatusCodeTag,
  SourceCodeTag,
  CaseTypeCodeTag,
  PriorityChip,
  EndpointPathSelector,
  JsonCodeEditor,
} from "./index";

const CASE_TYPES = ["api", "flow", "auth", "file_upload", "boundary", "negative", "performance_basic", "e2e"];
const PRIORITIES = ["P0", "P1", "P2", "P3"];
const METHODS = ["GET", "POST", "PUT", "PATCH", "DELETE"];
const ALL_METHODS = [{ value: "ALL", label: "全部" }, ...METHODS.map((m) => ({ value: m, label: m }))];

/** Priority recommendations by case type */
const PRIORITY_RECOMMENDATIONS: Record<string, string> = {
  api: "P2",
  flow: "P1",
  auth: "P1",
  file_upload: "P2",
  boundary: "P2",
  negative: "P2",
  performance_basic: "P2",
  e2e: "P1",
};

/** Case types that show the top-level endpoint selector */
const TYPES_WITH_ENDPOINT = new Set([
  "api", "auth", "file_upload", "boundary", "negative", "performance_basic",
]);

const METHOD_COLORS: Record<string, string> = {
  GET: "#059669",
  POST: "#3b82f6",
  PUT: "#d97706",
  PATCH: "#8b5cf6",
  DELETE: "#ef4444",
};

function methodCode(m: string) {
  const c = METHOD_COLORS[m] || "#6b7280";
  return (
    <code
      style={{
        background: c,
        color: "#fff",
        padding: "1px 7px",
        borderRadius: 4,
        fontWeight: 700,
        fontSize: 11,
        lineHeight: "18px",
        display: "inline-flex",
        alignItems: "center",
      }}
    >
      {m}
    </code>
  );
}

interface Props {
  testCase: TestCase;
  open: boolean;
  onClose: () => void;
  onSaved: () => void;
  className?: string;
}

/** Build a serializable snapshot for dirty comparison */
function buildSnapshot(
  name: string,
  description: string,
  caseType: string,
  priority: string,
  endpointId: number | null,
  tags: string[],
  steps: TestStep[],
  rawBodyTexts: Record<number, string>,
) {
  return JSON.stringify({
    name, description, caseType, priority, endpointId, tags,
    steps: steps.map((s, i) => ({
      name: s.name,
      method: s.method,
      path: s.path,
      request_body: rawBodyTexts[i] ?? JSON.stringify(s.request_body || {}),
      assertions: s.assertions,
      extractors: s.extractors,
      continue_on_failure: s.continue_on_failure,
      timeout_seconds: s.timeout_seconds,
    })),
  });
}

export function TestCaseEditDrawer({ testCase, open, onClose, onSaved, className }: Props) {
  const [name, setName] = useState("");
  const [description, setDescription] = useState("");
  const [caseType, setCaseType] = useState("api");
  const [priority, setPriority] = useState("P2");
  const [endpointId, setEndpointId] = useState<number | null>(null);
  const [tags, setTags] = useState<string[]>([]);
  const [steps, setSteps] = useState<TestStep[]>([]);
  const [endpoints, setEndpoints] = useState<Endpoint[]>([]);
  const [saving, setSaving] = useState(false);
  const [rawBodyTexts, setRawBodyTexts] = useState<Record<number, string>>({});
  const [stepNameErrors, setStepNameErrors] = useState<Record<number, boolean>>({});
  const [priorityTouched, setPriorityTouched] = useState(false);

  // Dirty tracking
  const initialSnapshot = useRef("");
  const [dirty, setDirty] = useState(false);

  // ── Init ────────────────────────────────────────────────────────────

  useEffect(() => {
    if (open && testCase) {
      setName(testCase.name);
      setDescription(testCase.description || "");
      setCaseType(testCase.case_type);
      setPriority(testCase.priority);
      setEndpointId(testCase.endpoint_id);
      setTags(testCase.tags || []);
      setPriorityTouched(false);
      const cloned = testCase.steps.map((s) => ({
        ...s,
        headers: { ...s.headers },
        query_params: { ...s.query_params },
        request_body: { ...s.request_body },
        form_data: { ...s.form_data },
        file_refs: { ...s.file_refs },
        assertions: s.assertions.map((a) => ({ ...a })),
        extractors: s.extractors.map((e) => ({ ...e })),
      }));
      setSteps(cloned);
      const texts: Record<number, string> = {};
      cloned.forEach((s, i) => {
        if (s.request_body && typeof s.request_body === "object" && Object.keys(s.request_body).length > 0) {
          texts[i] = JSON.stringify(s.request_body, null, 2);
        }
      });
      setRawBodyTexts(texts);

      // Record initial snapshot *after* state is set (next tick)
      setTimeout(() => {
        initialSnapshot.current = buildSnapshot(
          testCase.name, testCase.description || "", testCase.case_type,
          testCase.priority, testCase.endpoint_id, testCase.tags || [],
          cloned, texts,
        );
        setDirty(false);
      }, 0);

      listEndpoints(testCase.project_id).then(setEndpoints).catch(() => setEndpoints([]));
    }
  }, [open, testCase]);

  // ── Dirty check ─────────────────────────────────────────────────────

  const checkDirty = useCallback(() => {
    const current = buildSnapshot(name, description, caseType, priority, endpointId, tags, steps, rawBodyTexts);
    return current !== initialSnapshot.current;
  }, [name, description, caseType, priority, endpointId, tags, steps, rawBodyTexts]);

  // Update dirty flag whenever any field changes
  useEffect(() => {
    setDirty(checkDirty());
  }, [checkDirty]);

  // ── Save ────────────────────────────────────────────────────────────

  const doSave = useCallback(async (): Promise<boolean> => {
    if (!name.trim()) { message.warning("请输入用例名称"); return false; }
    // Validate step names
    for (let i = 0; i < steps.length; i++) {
      if (!steps[i].name.trim()) {
        message.warning(`步骤 ${i + 1} 名称不能为空`);
        setStepNameErrors((s) => ({ ...s, [i]: true }));
        return false;
      }
    }
    // Validate JSON in request bodies
    for (let i = 0; i < steps.length; i++) {
      const raw = (rawBodyTexts[i] || "").trim();
      if (raw) {
        try { JSON.parse(raw); } catch {
          message.error(`步骤 ${i + 1} 请求体 JSON 格式错误`);
          return false;
        }
      }
    }
    const finalSteps = steps.map((s, i) => {
      const raw = (rawBodyTexts[i] || "").trim();
      let body: Record<string, unknown> = {};
      if (raw) {
        try { body = JSON.parse(raw); } catch { /* already validated */ }
      }
      return {
        step_order: i + 1,
        name: s.name,
        method: s.method === "ALL" ? "GET" : s.method,
        path: s.path,
        headers: s.headers,
        query_params: s.query_params,
        request_body: body,
        form_data: s.form_data,
        file_refs: s.file_refs,
        assertions: s.assertions,
        extractors: s.extractors,
        continue_on_failure: s.continue_on_failure,
        timeout_seconds: s.timeout_seconds,
      };
    });
    setSaving(true);
    try {
      await updateTestCase(testCase.id, {
        name: name.trim(),
        description: description.trim() || null,
        case_type: caseType,
        priority,
        endpoint_id: endpointId,
        tags,
        steps: finalSteps,
      });
      message.success("用例已保存");
      initialSnapshot.current = buildSnapshot(
        name, description, caseType, priority, endpointId, tags, steps, rawBodyTexts,
      );
      setDirty(false);
      onSaved();
      onClose();
      return true;
    } catch (e) {
      message.error(`保存失败：${(e as Error).message}`);
      return false;
    } finally {
      setSaving(false);
    }
  }, [name, description, caseType, priority, endpointId, tags, steps, rawBodyTexts, testCase.id, onSaved, onClose]);

  // ── Close guard ─────────────────────────────────────────────────────

  const doClose = useCallback(() => {
    if (dirty) {
      Modal.confirm({
        title: "存在未保存的修改",
        content: "当前测试用例已被修改，关闭后未保存内容将丢失。是否保存？",
        okText: "保存并关闭",
        cancelText: "继续编辑",
        onOk: async () => {
          const ok = await doSave();
          if (ok) onClose();
          else throw new Error("save_failed");
        },
        onCancel: () => {
          // Continue editing — modal closes, drawer stays
        },
        footer: (_, { OkBtn, CancelBtn }) => (
          <Space>
            <Button
              danger
              onClick={() => {
                Modal.destroyAll();
                onClose();
              }}
            >
              放弃修改
            </Button>
            <CancelBtn />
            <OkBtn />
          </Space>
        ),
      });
    } else {
      onClose();
    }
  }, [dirty, onClose, doSave]);

  // ── Step helpers ────────────────────────────────────────────────────

  const addStep = () => {
    setSteps([{
      id: -Date.now(),
      test_case_id: testCase.id,
      step_order: 1,
      name: `步骤 1`,
      method: "ALL",
      path: "/",
      headers: {},
      query_params: {},
      request_body: {},
      form_data: {},
      file_refs: {},
      assertions: [{ type: "status_code", operator: "eq", expected: 200 }],
      extractors: [],
      continue_on_failure: false,
      timeout_seconds: null,
      created_at: "",
      updated_at: "",
    }, ...steps]);
    // Shift rawBodyTexts indices
    const newTexts: Record<number, string> = {};
    Object.entries(rawBodyTexts).forEach(([k, v]) => {
      newTexts[Number(k) + 1] = v;
    });
    setRawBodyTexts(newTexts);
  };

  const updateStep = (idx: number, patch: Partial<TestStep>) => {
    setSteps(steps.map((s, i) => (i === idx ? { ...s, ...patch } : s)));
  };

  const deleteStep = (idx: number) => {
    if (steps.length <= 1) { message.warning("至少保留一个步骤"); return; }
    const newSteps = steps.filter((_, i) => i !== idx);
    // Rebuild rawBodyTexts with shifted indices
    const newTexts: Record<number, string> = {};
    newSteps.forEach((_, i) => {
      const oldIdx = i >= idx ? i + 1 : i;
      if (rawBodyTexts[oldIdx] !== undefined) newTexts[i] = rawBodyTexts[oldIdx];
    });
    setRawBodyTexts(newTexts);
    setSteps(newSteps);
  };

  const addAssertion = (stepIdx: number) => {
    const s = steps[stepIdx];
    const updated = { ...s, assertions: [...s.assertions, { type: "status_code", operator: "eq", expected: 200 }] };
    setSteps(steps.map((st, i) => (i === stepIdx ? updated : st)));
  };

  const deleteAssertion = (stepIdx: number, asIdx: number) => {
    const s = steps[stepIdx];
    if (s.assertions.length <= 1) { message.warning("每个步骤至少需要一个断言"); return; }
    const updated = { ...s, assertions: s.assertions.filter((_, i) => i !== asIdx) };
    setSteps(steps.map((st, i) => (i === stepIdx ? updated : st)));
  };

  const updateAssertion = (stepIdx: number, asIdx: number, patch: Record<string, unknown>) => {
    const s = steps[stepIdx];
    const assertions = s.assertions.map((a, i) => (i === asIdx ? { ...a, ...patch } : a));
    setSteps(steps.map((st, i) => (i === stepIdx ? { ...st, assertions } : st)));
  };

  // ── Render ──────────────────────────────────────────────────────────

  return (
    <Drawer
      title="编辑测试用例"
      open={open}
      onClose={doClose}
      width={860}
      keyboard={false}
      maskClosable={false}
      className={className}
      styles={{ body: { paddingTop: 0 } }}
      extra={
        <Space>
          <Button onClick={doClose}>取消</Button>
          <Button type="primary" onClick={doSave} loading={saving}>保存</Button>
        </Space>
      }
    >
      <div style={{ paddingTop: 24 }} />
      {/* ── Basic Info ──────────────────────────────────────────────── */}
      <div style={{ marginBottom: 24 }}>
        <h4 style={{ color: "#6F5ED6", fontWeight: 600, margin: "0 0 12px", fontSize: 14 }}>基本信息</h4>
        <Form layout="vertical" size="middle">
          <Form.Item label="名称" required>
            <Input allowClear value={name} onChange={(e) => setName(e.target.value)} placeholder="测试用例名称" />
          </Form.Item>
          <Form.Item label="描述">
            <Input.TextArea allowClear value={description} onChange={(e) => setDescription(e.target.value)} placeholder="可选描述" rows={2} />
          </Form.Item>
          <div style={{ display: "flex", gap: 16 }}>
            <div style={{ flex: 1 }}>
              <Form.Item label="状态">
                <div><StatusCodeTag status={testCase.status} /></div>
              </Form.Item>
            </div>
            <div style={{ flex: 1 }}>
              <Form.Item label="来源">
                <div><SourceCodeTag source={testCase.source} /></div>
              </Form.Item>
            </div>
            <div style={{ flex: 1 }}>
              <Form.Item label="类型">
                <Select
                  value={caseType}
                  onChange={(v) => {
                    setCaseType(v);
                    // Auto-recommend priority when user hasn't manually picked one
                    if (!priorityTouched) {
                      const rec = PRIORITY_RECOMMENDATIONS[v] || "P2";
                      setPriority(rec);
                    }
                    // Clear top-level endpoint when switching to flow/e2e
                    if (v === "flow" || v === "e2e") {
                      setEndpointId(null);
                    }
                  }}
                  options={CASE_TYPES.map((t) => ({ value: t, label: <CaseTypeCodeTag caseType={t} /> }))}
                />
              </Form.Item>
            </div>
            <div style={{ flex: 1 }}>
              <Form.Item label="优先级">
                <Select
                  value={priority}
                  onChange={(v) => {
                    setPriority(v);
                    setPriorityTouched(true);
                  }}
                  options={PRIORITIES.map((p) => ({ value: p, label: <PriorityChip priority={p} /> }))}
                />
              </Form.Item>
            </div>
          </div>
          {/* Top-level endpoint selector — hidden for flow/e2e */}
          {TYPES_WITH_ENDPOINT.has(caseType) ? (
            <>
              <Form.Item label="关联接口">
                <Select
                  allowClear
                  showSearch
                  placeholder="选择接口（可选）"
                  value={endpointId}
                  onChange={setEndpointId}
                  filterOption={(input, option) => {
                    const searchText = (option?.searchtext as string) || "";
                    return searchText.toLowerCase().includes(input.toLowerCase());
                  }}
                  options={endpoints.map((ep) => ({
                    value: ep.id,
                    searchtext: `${ep.method} ${ep.path}`,
                    disabled: !ep.enabled,
                    label: (
                      <span style={{ display: "inline-flex", alignItems: "center", gap: 6, opacity: ep.enabled ? 1 : 0.45 }}>
                        {methodCode(ep.method)}
                        <code style={{ fontSize: 13 }}>{ep.path}</code>
                        {!ep.enabled && (
                          <Tag
                            style={{
                              background: "#F3F3F6",
                              color: "#777386",
                              border: "1px solid #C8C5D4",
                              borderRadius: 4,
                              fontSize: 10,
                              lineHeight: "16px",
                              padding: "0 5px",
                            }}
                          >
                            已禁用
                          </Tag>
                        )}
                      </span>
                    ),
                  }))}
                />
              </Form.Item>
              {!endpointId && (
                <div style={{ fontSize: 11, color: "#9a94ad", marginTop: -8, marginBottom: 12 }}>
                  未关联接口资产时，该用例不参与接口覆盖率统计。
                </div>
              )}
              {(() => {
                const selEp = endpoints.find((ep) => ep.id === endpointId);
                if (selEp && !selEp.enabled) {
                  return (
                    <Alert
                      type="warning"
                      showIcon
                      style={{ marginBottom: 16, borderRadius: 8 }}
                      message={
                        <span style={{ fontSize: 12 }}>
                          当前关联接口已禁用，不能审核或执行。请更换接口或启用该接口。
                        </span>
                      }
                    />
                  );
                }
                return null;
              })()}
            </>
          ) : caseType === "flow" ? (
            <Alert
              type="info"
              showIcon
              style={{ marginBottom: 16, borderRadius: 8 }}
              message={
                <span style={{ fontSize: 12 }}>
                  流程用例请在每个测试步骤中分别选择接口。
                </span>
              }
            />
          ) : caseType === "e2e" ? (
            <Alert
              type="info"
              showIcon
              style={{ marginBottom: 16, borderRadius: 8 }}
              message={
                <span style={{ fontSize: 12 }}>
                  端到端用例暂不强制关联接口，可在后续步骤中配置页面流程。
                </span>
              }
            />
          ) : null}
          <Form.Item label="标签">
            <Select
              mode="tags"
              placeholder="输入标签后回车"
              value={tags}
              onChange={setTags}
              style={{ width: "100%" }}
            />
          </Form.Item>
        </Form>
      </div>

      <Divider style={{ borderColor: "#ebe7ff", margin: "0 0 24px" }} />

      {/* ── Steps sticky toolbar ─────────────────────────────────────── */}
      <div
        style={{
          position: "sticky",
          top: 0,
          zIndex: 5,
          background: "rgba(255, 255, 255, 0.92)",
          backdropFilter: "blur(12px)",
          borderBottom: "1px solid rgba(222, 216, 250, 0.72)",
          padding: "8px 0 12px",
          marginBottom: 12,
          display: "flex",
          justifyContent: "space-between",
          alignItems: "center",
        }}
      >
        <h4 style={{ color: "#6F5ED6", fontWeight: 600, margin: 0, fontSize: 14 }}>
          测试步骤（{steps.length}）
        </h4>
        <Button size="small" type="dashed" icon={<PlusOutlined />} onClick={addStep}>
          新增步骤
        </Button>
      </div>

      {/* ── Steps ────────────────────────────────────────────────────── */}
      {steps.map((step, idx) => (
        <div
          key={step.id || idx}
          style={{
            background: "#faf8ff",
            border: "1px solid #ebe7ff",
            borderRadius: 14,
            padding: 16,
            marginBottom: 12,
          }}
        >
          <div style={{ display: "flex", gap: 10, marginBottom: 20, alignItems: "center", flexWrap: "wrap" }}>
            <Tag style={{ background: "#F0EDFF", color: "#6F5ED6", border: "none", fontWeight: 600, borderRadius: 6 }}>
              步骤 {idx + 1}
            </Tag>
            <Input
              size="small"
              allowClear
              placeholder="步骤名称（必填）"
              value={step.name}
              status={stepNameErrors[idx] ? "error" : undefined}
              onChange={(e) => {
                updateStep(idx, { name: e.target.value });
                if (stepNameErrors[idx] && e.target.value.trim()) {
                  setStepNameErrors({ ...stepNameErrors, [idx]: false });
                }
              }}
              onBlur={() => {
                setStepNameErrors({ ...stepNameErrors, [idx]: !step.name.trim() });
              }}
              style={{ flex: 1, minWidth: 100 }}
            />
            <Select
              size="small"
              value={step.method}
              onChange={(v) => {
                updateStep(idx, { method: v, path: "/" });
              }}
              style={{ width: 100 }}
              options={ALL_METHODS.map((m) => ({
                value: m.value,
                label: m.value === "ALL"
                  ? <span style={{ color: "#6D6780", fontWeight: 500, fontSize: 12 }}>全部</span>
                  : methodCode(m.value),
              }))}
            />
            <div style={{ flex: 2, minWidth: 180 }}>
              <EndpointPathSelector
                projectId={testCase.project_id}
                method={step.method === "ALL" ? "" : step.method}
                path={step.path}
                onChange={({ method: m, path: p }) => {
                  updateStep(idx, { method: m, path: p } as Partial<TestStep>);
                }}
              />
            </div>
            {steps.length > 1 && (
              <Popconfirm title="删除此步骤？" onConfirm={() => deleteStep(idx)}>
                <Button size="small" danger icon={<DeleteOutlined />} />
              </Popconfirm>
            )}
          </div>

          {/* Request body — Monaco JSON editor */}
          <div style={{ marginBottom: 12 }}>
            <JsonCodeEditor
              value={rawBodyTexts[idx] ?? ""}
              onChange={(text) => {
                setRawBodyTexts({ ...rawBodyTexts, [idx]: text });
                try {
                  const parsed = text.trim() ? JSON.parse(text) : {};
                  updateStep(idx, { request_body: parsed });
                } catch {
                  // Keep raw text even when JSON is incomplete; validate on save
                }
              }}
              height={160}
            />
          </div>

          {/* Assertions */}
          <div>
            <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", marginBottom: 8 }}>
              <span style={{ fontSize: 12, color: "#6D6780", fontWeight: 500 }}>断言（{step.assertions.length}）：</span>
              <Button size="small" type="dashed" onClick={() => addAssertion(idx)} style={{ fontSize: 11 }}>
                + 断言
              </Button>
            </div>
            {step.assertions.map((as, asIdx) => (
              <div key={asIdx} style={{ display: "flex", gap: 8, marginBottom: 6, alignItems: "center" }}>
                <Select
                  size="small"
                  value={as.type}
                  onChange={(v) => updateAssertion(idx, asIdx, { type: v })}
                  style={{ width: 130 }}
                  options={[
                    { value: "status_code", label: "状态码" },
                    { value: "response_time", label: "响应时间" },
                    { value: "json_path_exists", label: "JSONPath 存在" },
                    { value: "json_path_value", label: "JSONPath 值" },
                    { value: "json_path_type", label: "JSONPath 类型" },
                    { value: "body_contains", label: "正文包含" },
                    { value: "json_array_length", label: "数组长度" },
                    { value: "header_exists", label: "Header 存在" },
                    { value: "header_value", label: "Header 值" },
                    { value: "regex", label: "正则匹配" },
                  ]}
                />
                <Select
                  size="small"
                  value={as.operator || "eq"}
                  onChange={(v) => updateAssertion(idx, asIdx, { operator: v })}
                  style={{ width: 90 }}
                  options={[
                    { value: "eq", label: "=" },
                    { value: "ne", label: "≠" },
                    { value: "gt", label: ">" },
                    { value: "gte", label: "≥" },
                    { value: "lt", label: "<" },
                    { value: "lte", label: "≤" },
                    { value: "contains", label: "包含" },
                    { value: "not_contains", label: "不包含" },
                    { value: "regex", label: "正则" },
                  ]}
                />
                <Input
                  size="small"
                  placeholder="期望值"
                  value={as.expected !== undefined ? String(as.expected) : ""}
                  onChange={(e) => {
                    const v = e.target.value;
                    const num = Number(v);
                    updateAssertion(idx, asIdx, { expected: isNaN(num) ? v : num });
                  }}
                  style={{ width: 100 }}
                />
                {step.assertions.length > 1 && (
                  <Button size="small" danger icon={<DeleteOutlined />} onClick={() => deleteAssertion(idx, asIdx)} />
                )}
              </div>
            ))}
          </div>
        </div>
      ))}
    </Drawer>
  );
}
