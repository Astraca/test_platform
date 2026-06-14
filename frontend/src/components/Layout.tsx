import { Outlet, useLocation, useNavigate, useParams } from "react-router-dom";
import { Layout as AntLayout, Menu } from "antd";
import type { MenuProps } from "antd";
import {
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
} from "@ant-design/icons";

const { Sider, Content } = AntLayout;

function useSelectedKeys() {
  const { pathname } = useLocation();
  const parts = pathname.split("/").filter(Boolean);
  if (parts.length >= 4) return [`/projects/:projectId/${parts[2]}`];
  if (parts.length >= 3) return [`/projects/:projectId/${parts[2]}`];
  if (parts.length >= 2 && parts[0] === "projects" && parts[1].match(/^\d+$/))
    return [`/projects/:projectId`];
  return [pathname];
}

export function Layout() {
  const selected = useSelectedKeys();
  const nav = useNavigate();

  const items: MenuProps["items"] = [
    { key: "/projects", icon: <ProjectOutlined />, label: "项目" },
  ];

  const handleClick: MenuProps["onClick"] = ({ key }) => nav(key);

  return (
    <AntLayout style={{ minHeight: "100vh" }}>
      <Sider width={220} className="sidebar-gradient">
        <div style={{ height: 56, display: "flex", alignItems: "center", justifyContent: "center", borderBottom: "1px solid rgba(255,255,255,0.1)" }}>
          <span style={{ color: "#fff", fontWeight: 700, fontSize: 16, letterSpacing: -0.3 }}>
            🧪 Test Platform
          </span>
        </div>
        <Menu theme="dark" mode="inline" selectedKeys={selected} items={items} onClick={handleClick}
          style={{ background: "transparent", borderRight: 0, marginTop: 8 }} />
      </Sider>
      <Content style={{ padding: 24, background: "var(--bg)", minHeight: "100vh" }}>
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

  const items: MenuProps["items"] = [
    { key: `${base}`, icon: <DashboardOutlined />, label: "概览" },
    { key: `${base}/environments`, icon: <EnvironmentOutlined />, label: "环境" },
    { key: `${base}/endpoints`, icon: <ApiOutlined />, label: "接口" },
    { key: `${base}/test-cases`, icon: <ExperimentOutlined />, label: "用例" },
    { key: `${base}/test-suites`, icon: <AppstoreOutlined />, label: "套件" },
    { key: `${base}/test-runs`, icon: <PlayCircleOutlined />, label: "执行" },
    { key: `${base}/quality`, icon: <DashboardOutlined />, label: "质量" },
    { key: `${base}/code-scans`, icon: <CodeOutlined />, label: "扫描" },
    { key: `${base}/testpacks`, icon: <FileZipOutlined />, label: "测试包" },
    { key: `${base}/ai`, icon: <RobotOutlined />, label: "AI" },
  ];

  const handleClick: MenuProps["onClick"] = ({ key }) => nav(key);

  return (
    <AntLayout style={{ minHeight: "100vh" }}>
      <Sider width={220} className="sidebar-gradient">
        <div style={{ height: 56, display: "flex", alignItems: "center", justifyContent: "center", borderBottom: "1px solid rgba(255,255,255,0.1)" }}>
          <span style={{ color: "rgba(255,255,255,0.65)", fontSize: 13, cursor: "pointer" }}
            onClick={() => nav("/projects")}>
            ← 返回项目列表
          </span>
        </div>
        <Menu theme="dark" mode="inline" selectedKeys={selected} items={items} onClick={handleClick}
          style={{ background: "transparent", borderRight: 0, marginTop: 8 }} />
      </Sider>
      <Content style={{ padding: 24, background: "var(--bg)", minHeight: "100vh" }}>
        <Outlet />
      </Content>
    </AntLayout>
  );
}
