import type { ThemeConfig } from "antd";

export const purpleSoftTheme: ThemeConfig = {
  token: {
    colorPrimary: "#9B8AE8",
    colorInfo: "#7B9FF2",
    colorSuccess: "#5BB98C",
    colorWarning: "#F0B45C",
    colorError: "#E76F7A",

    colorText: "#2F2B3F",
    colorTextSecondary: "#6D6780",
    colorTextTertiary: "#9A94AD",

    colorBgBase: "#F9F8FF",
    colorBgLayout: "#F7F5FF",
    colorBgContainer: "#FFFFFF",
    colorBgElevated: "#FFFFFF",

    colorBorder: "#DED8FA",
    colorBorderSecondary: "#EBE7FF",

    borderRadius: 14,
    borderRadiusLG: 18,
    borderRadiusSM: 10,

    fontSize: 14,
    fontSizeHeading1: 28,
    fontSizeHeading2: 22,
    fontSizeHeading3: 18,

    controlHeight: 38,
    controlHeightLG: 44,
    controlHeightSM: 32,

    boxShadow:
      "8px 8px 18px rgba(126,108,211,0.14), -8px -8px 18px rgba(255,255,255,0.9)",
    boxShadowSecondary:
      "5px 5px 14px rgba(126,108,211,0.12), -5px -5px 14px rgba(255,255,255,0.9)",
  },

  components: {
    Layout: {
      bodyBg: "#F7F5FF",
      headerBg: "#FFFFFF",
      siderBg: "#F9F8FF",
    },

    Menu: {
      itemBg: "transparent",
      itemSelectedBg: "#F0EDFF",
      itemSelectedColor: "#6F5ED6",
      itemHoverBg: "#F5F2FF",
      itemHoverColor: "#7E6CD3",
      itemBorderRadius: 12,
    },

    Card: {
      colorBgContainer: "#FFFFFF",
      borderRadiusLG: 18,
      paddingLG: 24,
    },

    Button: {
      borderRadius: 12,
      primaryShadow: "0 8px 16px rgba(155,138,232,0.28)",
      defaultShadow: "none",
    },

    Table: {
      headerBg: "#F5F2FF",
      headerColor: "#4A435F",
      rowHoverBg: "#FAF8FF",
      borderColor: "#EBE7FF",
    },

    Tabs: {
      itemSelectedColor: "#7E6CD3",
      inkBarColor: "#9B8AE8",
      itemHoverColor: "#8F7EE0",
    },

    Tag: { borderRadiusSM: 999 },

    Input: {
      borderRadius: 12,
      activeBorderColor: "#9B8AE8",
      hoverBorderColor: "#B6A9F1",
      activeShadow: "0 0 0 3px rgba(155,138,232,0.16)",
    },

    Select: {
      borderRadius: 12,
      optionSelectedBg: "#F0EDFF",
      optionSelectedColor: "#6F5ED6",
    },

    Modal: { borderRadiusLG: 18 },
    Drawer: { borderRadiusLG: 18 },
  },
};
