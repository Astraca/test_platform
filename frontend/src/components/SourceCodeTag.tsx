import { Tag } from "antd";
import { sourceLabel } from "../utils/labels";

const sourceStyleMap: Record<string, { bg: string; color: string }> = {
  manual: { bg: "#F0EDFF", color: "#6F5ED6" },
  ai_generated: { bg: "#EAF1FF", color: "#5277D6" },
  imported: { bg: "#EAF8F1", color: "#2F8F66" },
  testpack: { bg: "#FFF4DE", color: "#B7791F" },
  openapi_generated: { bg: "#EAF1FF", color: "#5277D6" },
};

export function SourceCodeTag({ source }: { source: string }) {
  const style = sourceStyleMap[source] ?? { bg: "#F1F1F4", color: "#8B8797" };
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
      {sourceLabel(source)}
    </Tag>
  );
}
