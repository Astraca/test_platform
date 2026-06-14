/** Purple theme tokens — Ant Design ConfigProvider */

import type { ThemeConfig } from "antd";

export const themeConfig: ThemeConfig = {
  token: {
    colorPrimary: "#9B8AE8",
    colorSuccess: "#16a34a",
    colorWarning: "#f59e0b",
    colorError: "#ef4444",
    colorInfo: "#705eb7",
    borderRadius: 12,
    fontFamily:
      "'Inter', -apple-system, BlinkMacSystemFont, 'Segoe UI', 'Microsoft YaHei', sans-serif",
    colorBgContainer: "#ffffff",
    colorBgLayout: "#f7f9fc",
    colorBorder: "#e2e8f0",
    colorText: "#0f172a",
    colorTextSecondary: "#64748b",
  },
  components: {
    Button: {
      borderRadius: 8,
      controlHeight: 36,
      paddingContentHorizontal: 20,
    },
    Card: {
      borderRadiusLG: 14,
      paddingLG: 24,
    },
    Table: {
      borderRadiusLG: 12,
      headerBg: "#f8e8ff",
    },
    Input: {
      borderRadius: 8,
      controlHeight: 36,
    },
    Select: {
      borderRadius: 8,
      controlHeight: 36,
    },
    Tag: {
      borderRadiusSM: 6,
    },
    Menu: {
      itemBorderRadius: 8,
    },
  },
};
