export function statusLabel(status: string): string {
  const labels: Record<string, string> = {
    accepted: "已采纳",
    approved: "已审核",
    canceled: "已取消",
    completed: "已完成",
    disabled: "已禁用",
    draft: "草稿",
    error: "错误",
    failed: "失败",
    imported: "已导入",
    manual: "手动",
    passed: "通过",
    pending: "等待中",
    pending_review: "待审核",
    rejected: "已拒绝",
    running: "运行中",
    skipped: "已跳过",
  };
  return labels[status] ?? status;
}

export function authTypeLabel(authType: string): string {
  const labels: Record<string, string> = {
    api_key_header: "API Key 请求头",
    basic_auth: "Basic Auth",
    bearer_token: "Bearer Token",
    cookie: "Cookie",
    none: "无认证",
  };
  return labels[authType] ?? authType;
}

export function sourceLabel(source: string): string {
  const labels: Record<string, string> = {
    ai_generated: "AI 生成",
    imported: "导入",
    manual: "手动",
    openapi_generated: "OpenAPI 生成",
    testpack: "测试包",
  };
  return labels[source] ?? source;
}

export function caseTypeLabel(caseType: string): string {
  const labels: Record<string, string> = {
    api: "接口",
    auth: "认证",
    boundary: "边界",
    e2e: "端到端",
    file_upload: "文件上传",
    flow: "流程",
    negative: "异常",
    performance_basic: "基础性能",
  };
  return labels[caseType] ?? caseType;
}

export function scanTypeLabel(scanType: string): string {
  const labels: Record<string, string> = {
    coverage: "覆盖率",
    frontend_lint: "前端 Lint",
    pytest: "Pytest",
    ruff: "Ruff",
  };
  return labels[scanType] ?? scanType;
}

export function taskTypeLabel(taskType: string): string {
  const labels: Record<string, string> = {
    generate_test_cases: "生成测试用例",
    suggest_assertions: "推荐断言",
    summarize_failure: "失败摘要",
    summarize_quality: "质量摘要",
  };
  return labels[taskType] ?? taskType;
}

export function formatDateTime(value: string | null): string {
  if (!value) return "-";
  return new Date(value).toLocaleString("zh-CN");
}

export function formatRelativeTime(value: string | null): string {
  if (!value) return "-";
  const now = Date.now();
  const then = new Date(value).getTime();
  const diffSec = Math.floor((now - then) / 1000);
  if (diffSec < 60) return "刚刚";
  const diffMin = Math.floor(diffSec / 60);
  if (diffMin < 60) return `${diffMin} 分钟前`;
  const diffHour = Math.floor(diffMin / 60);
  if (diffHour < 24) return `${diffHour} 小时前`;
  const diffDay = Math.floor(diffHour / 24);
  if (diffDay < 7) return `${diffDay} 天前`;
  return new Date(value).toLocaleString("zh-CN");
}

export function formatDate(value: string | null): string {
  if (!value) return "-";
  return new Date(value).toLocaleDateString("zh-CN");
}

export function suiteTypeLabel(st: string): string {
  const labels: Record<string, string> = {
    custom: "自定义",
    flow: "流程",
    module: "模块",
    negative: "异常",
    regression: "回归",
    smoke: "冒烟",
  };
  return labels[st] ?? st;
}

export function suiteStatusLabel(ss: string): string {
  const labels: Record<string, string> = {
    active: "活跃",
    disabled: "已禁用",
  };
  return labels[ss] ?? ss;
}

export function formatPercent(value: number | null): string {
  return value === null ? "暂无" : `${(value * 100).toFixed(1)}%`;
}
