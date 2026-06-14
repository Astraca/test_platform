import { Empty as AntEmpty } from "antd";

export function Empty({ message = "暂无数据" }: { message?: string }) {
  return <AntEmpty description={message} style={{ padding: 48 }} />;
}
