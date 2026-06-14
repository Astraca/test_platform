import { Tag } from "antd";
import { statusLabel } from "../utils/labels";

const colorMap: Record<string, string> = {
  passed: "success",
  approved: "success",
  completed: "success",
  accepted: "success",
  failed: "error",
  error: "error",
  rejected: "error",
  pending: "warning",
  pending_review: "warning",
  running: "processing",
  draft: "default",
  disabled: "default",
  canceled: "default",
  skipped: "default",
  not_required: "default",
};

export function StatusBadge({ status }: { status: string }) {
  return <Tag color={colorMap[status] ?? "default"}>{statusLabel(status)}</Tag>;
}
