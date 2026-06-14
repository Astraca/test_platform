import { Tag } from "antd";
import { statusLabel } from "../utils/labels";

const statusStyleMap: Record<string, { bg: string; color: string }> = {
  draft: { bg: "#F2F0FA", color: "#6D6780" },
  pending_review: { bg: "#FFF4DE", color: "#B7791F" },
  approved: { bg: "#EAF8F1", color: "#2F8F66" },
  disabled: { bg: "#F1F1F4", color: "#8B8797" },
};

export function StatusCodeTag({ status }: { status: string }) {
  const style = statusStyleMap[status] ?? { bg: "#F1F1F4", color: "#8B8797" };
  return (
    <Tag
      style={{
        background: style.bg,
        color: style.color,
        border: "none",
        fontWeight: 500,
        borderRadius: 6,
        padding: "1px 10px",
      }}
    >
      {statusLabel(status)}
    </Tag>
  );
}
