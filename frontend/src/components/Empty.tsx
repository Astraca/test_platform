import { Empty as AntEmpty } from "antd";
import { InboxOutlined } from "@ant-design/icons";

export function Empty({ message = "暂无数据" }: { message?: string }) {
  return (
    <div className="soft-card" style={{ padding: 64, textAlign: "center" }}>
      <AntEmpty
        image={<InboxOutlined style={{ fontSize: 56, color: "#9B8AE8", opacity: 0.4 }} />}
        description={
          <span style={{ color: "#6D6780", fontSize: 14 }}>{message}</span>
        }
      />
    </div>
  );
}
