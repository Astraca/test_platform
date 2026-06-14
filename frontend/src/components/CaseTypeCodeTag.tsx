import { Tag } from "antd";
import { caseTypeLabel } from "../utils/labels";

const caseTypeStyleMap: Record<string, { bg: string; color: string }> = {
  api: { bg: "#F0EDFF", color: "#6F5ED6" },
  flow: { bg: "#EAF1FF", color: "#5277D6" },
  auth: { bg: "#E6FFFA", color: "#0891B2" },
  file_upload: { bg: "#FFF4DE", color: "#D97706" },
  boundary: { bg: "#FEF9C3", color: "#A16207" },
  negative: { bg: "#FEF0F1", color: "#E76F7A" },
  performance_basic: { bg: "#E6FFFA", color: "#0D9488" },
  e2e: { bg: "#EDE9FE", color: "#5B4FD6" },
};

export function CaseTypeCodeTag({ caseType }: { caseType: string }) {
  const style = caseTypeStyleMap[caseType] ?? { bg: "#F1F1F4", color: "#8B8797" };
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
      {caseTypeLabel(caseType)}
    </Tag>
  );
}
