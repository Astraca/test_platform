import { useState } from "react";
import { Outlet, useLocation, useNavigate, useParams } from "react-router-dom";
import { Button, Layout as AntLayout, Menu } from "antd";
import type { MenuProps } from "antd";
import {
  ArrowLeftOutlined,
  MenuOutlined,
  ProjectOutlined,
  EnvironmentOutlined,
  ApiOutlined,
  ExperimentOutlined,
  AppstoreOutlined,
  PlayCircleOutlined,
  DashboardOutlined,
    CodeOutlined,
    FileZipOutlined,
    RobotOutlined,
    DeploymentUnitOutlined,
    SettingOutlined,
} from "@ant-design/icons";

const { Sider, Content } = AntLayout;

function useSelectedKeys() {
  const { pathname } = useLocation();
  const parts = pathname.split("/").filter(Boolean);
  // Use actual project ID from URL so it matches menu item keys
  if (parts.length >= 3 && parts[0] === "projects" && parts[1].match(/^\d+$/))
    return [`/projects/${parts[1]}/${parts[2]}`];
  if (parts.length >= 2 && parts[0] === "projects" && parts[1].match(/^\d+$/))
    return [`/projects/${parts[1]}`];
  return [pathname];
}

export function Layout() {
  const selected = useSelectedKeys();
  const nav = useNavigate();
  const [mobileNavOpen, setMobileNavOpen] = useState(false);

  const items: MenuProps["items"] = [
    { key: "/projects", icon: <ProjectOutlined />, label: "项目" },
    { key: "/integrations", icon: <DeploymentUnitOutlined />, label: "集成目录" },
  ];

  return (
    <AntLayout style={{ minHeight: "100vh" }}>
      <Sider width={220} className={`sidebar-light app-sider${mobileNavOpen ? " mobile-nav-open" : ""}`}>
        <div className="platform-wordmark">质量测试平台</div>
        <Menu mode="inline" selectedKeys={selected} items={items}
          onClick={({ key }) => { nav(key); setMobileNavOpen(false); }}
          style={{ background: "transparent", borderRight: 0, marginTop: 8 }} />
      </Sider>
      <Button className="mobile-nav-trigger" type="text" icon={<MenuOutlined />} aria-label="打开导航" onClick={() => setMobileNavOpen((value) => !value)} />
      <Content className="soft-page" style={{ padding: 28, minHeight: "100vh" }}>
        <Outlet />
      </Content>
    </AntLayout>
  );
}

export function ProjectLayout() {
  const { projectId } = useParams<{ projectId: string }>();
  const selected = useSelectedKeys();
  const nav = useNavigate();
  const base = `/projects/${projectId}`;
  const [mobileNavOpen, setMobileNavOpen] = useState(false);

  const items: MenuProps["items"] = [
    { key: `${base}`, icon: <DashboardOutlined />, label: "概览" },
    {
      type: "group",
      label: "测试设计",
      children: [
        { key: `${base}/environments`, icon: <EnvironmentOutlined />, label: "环境" },
        { key: `${base}/endpoints`, icon: <ApiOutlined />, label: "接口" },
        { key: `${base}/test-cases`, icon: <ExperimentOutlined />, label: "用例" },
        { key: `${base}/test-suites`, icon: <AppstoreOutlined />, label: "套件" },
        { key: `${base}/integrations`, icon: <DeploymentUnitOutlined />, label: "CSV 模板" },
      ],
    },
    {
      type: "group",
      label: "运行与质量",
      children: [
        { key: `${base}/test-runs`, icon: <PlayCircleOutlined />, label: "执行" },
        { key: `${base}/quality`, icon: <DashboardOutlined />, label: "质量" },
        { key: `${base}/code-scans`, icon: <CodeOutlined />, label: "扫描" },
      ],
    },
    {
      type: "group",
      label: "配置与扩展",
      children: [
        { key: `${base}/integration-configs`, icon: <SettingOutlined />, label: "基本配置" },
        { key: `${base}/testpacks`, icon: <FileZipOutlined />, label: "测试包" },
        { key: `${base}/ai-settings`, icon: <SettingOutlined />, label: "AI 配置" },
        { key: `${base}/ai`, icon: <RobotOutlined />, label: "AI 记录" },
      ],
    },
  ];

  return (
    <AntLayout style={{ minHeight: "100vh" }}>
      <Sider width={220} className={`sidebar-light app-sider${mobileNavOpen ? " mobile-nav-open" : ""}`}>
        <button className="project-back-link" type="button" onClick={() => nav("/projects")}>
          <ArrowLeftOutlined />
          <span>项目列表</span>
        </button>
        <Menu mode="inline" selectedKeys={selected} items={items}
          onClick={({ key }) => { nav(key); setMobileNavOpen(false); }}
          style={{ background: "transparent", borderRight: 0, marginTop: 8 }} />
      </Sider>
      <Button className="mobile-nav-trigger" type="text" icon={<MenuOutlined />} aria-label="打开项目导航" onClick={() => setMobileNavOpen((value) => !value)} />
      <Content className="soft-page" style={{ padding: 28, minHeight: "100vh" }}>
        <Outlet />
      </Content>
    </AntLayout>
  );
}
