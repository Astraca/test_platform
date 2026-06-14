import { Tag } from "antd";

const priorityStyleMap: Record<string, { bg: string; color: string }> = {
  P0: { bg: "#FFECEF", color: "#D94A5D" },
  P1: { bg: "#FFF4DE", color: "#B7791F" },
  P2: { bg: "#EAF1FF", color: "#5277D6" },
  P3: { bg: "#F2F0FA", color: "#6D6780" },
};

export function PriorityChip({ priority }: { priority: string }) {
  const style = priorityStyleMap[priority] ?? { bg: "#F1F1F4", color: "#8B8797" };
  return (
    <Tag
      style={{
        background: style.bg,
        color: style.color,
        border: "none",
        fontWeight: 600,
        borderRadius: 6,
        padding: "1px 10px",
      }}
    >
      {priority}
    </Tag>
  );
}

