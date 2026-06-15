import { Tag } from "antd";
import { suiteTypeLabel } from "../utils/labels";

const STYLE_MAP: Record<string, { bg: string; color: string }> = {
  module: { bg: "#F0EDFF", color: "#6F5ED6" },
  flow: { bg: "#EAF1FF", color: "#5277D6" },
  smoke: { bg: "#EAF8F1", color: "#2F8F66" },
  regression: { bg: "#E8F7FB", color: "#3182A4" },
  negative: { bg: "#FFECEF", color: "#D94A5D" },
  custom: { bg: "#F2F0FA", color: "#6D6780" },
};

export function SuiteTypeChip({ suiteType }: { suiteType: string }) {
  const style = STYLE_MAP[suiteType] ?? { bg: "#F2F0FA", color: "#6D6780" };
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
      {suiteTypeLabel(suiteType)}
    </Tag>
  );
}
