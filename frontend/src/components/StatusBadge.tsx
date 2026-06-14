const colorMap: Record<string, string> = {
  passed: "#22c55e",
  approved: "#22c55e",
  completed: "#22c55e",
  failed: "#ef4444",
  error: "#ef4444",
  rejected: "#ef4444",
  pending: "#f59e0b",
  pending_review: "#f59e0b",
  running: "#3b82f6",
  draft: "#6b7280",
  disabled: "#9ca3af",
  canceled: "#9ca3af",
  skipped: "#9ca3af",
};

export function StatusBadge({ status }: { status: string }) {
  const bg = colorMap[status] ?? "#6b7280";
  return (
    <span
      style={{
        display: "inline-block",
        padding: "2px 8px",
        borderRadius: 999,
        fontSize: "0.75rem",
        fontWeight: 600,
        color: "#fff",
        backgroundColor: bg,
      }}
    >
      {status}
    </span>
  );
}
