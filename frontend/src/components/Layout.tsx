import { Link, Outlet, useLocation } from "react-router-dom";
import { Layout as AntLayout, Menu } from "antd";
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
  if (parts.length >= 3) return [`/projects/:projectId/${parts[2]}`];
  if (parts.length >= 2 && parts[0] === "projects" && parts[1].match(/^\d+$/))
    return [`/projects/:projectId`];
  return [pathname];
}

const projectMenuItems = [
  { key: "/projects/:projectId", icon: <DashboardOutlined />, label: <Link to="">概览</Link> },
  { key: "/projects/:projectId/environments", icon: <EnvironmentOutlined />, label: <Link to="environments">环境</Link> },
  { key: "/projects/:projectId/endpoints", icon: <ApiOutlined />, label: <Link to="endpoints">接口</Link> },
  { key: "/projects/:projectId/test-cases", icon: <ExperimentOutlined />, label: <Link to="test-cases">用例</Link> },
  { key: "/projects/:projectId/test-suites", icon: <AppstoreOutlined />, label: <Link to="test-suites">套件</Link> },
  { key: "/projects/:projectId/test-runs", icon: <PlayCircleOutlined />, label: <Link to="test-runs">执行</Link> },
  { key: "/projects/:projectId/quality", icon: <DashboardOutlined />, label: <Link to="quality">质量</Link> },
  { key: "/projects/:projectId/code-scans", icon: <CodeOutlined />, label: <Link to="code-scans">扫描</Link> },
  { key: "/projects/:projectId/testpacks", icon: <FileZipOutlined />, label: <Link to="testpacks">测试包</Link> },
  { key: "/projects/:projectId/ai", icon: <RobotOutlined />, label: <Link to="ai">AI</Link> },
];

const topMenuItems = [
  { key: "/projects", icon: <ProjectOutlined />, label: <Link to="/projects">项目</Link> },
];

export function Layout() {
  const selected = useSelectedKeys();
  return (
    <AntLayout style={{ minHeight: "100vh" }}>
      <Sider
        width={220}
        style={{
          background: "linear-gradient(180deg, #2e1065 0%, #5b21b6 100%)",
          boxShadow: "4px 0 24px rgba(124, 58, 237, 0.15)",
        }}
      >
        <div
          style={{
            height: 56,
            display: "flex",
            alignItems: "center",
            justifyContent: "center",
            borderBottom: "1px solid rgba(255,255,255,0.1)",
          }}
        >
          <Link
            to="/"
            style={{ color: "#fff", fontWeight: 700, fontSize: 16, textDecoration: "none" }}
          >
            🧪 Test Platform
          </Link>
        </div>
        <Menu
          theme="dark"
          mode="inline"
          selectedKeys={selected}
          items={topMenuItems}
          style={{ background: "transparent", borderRight: 0, marginTop: 8 }}
        />
      </Sider>
      <Content style={{ padding: 24, background: "#f5f3ff", minHeight: "100vh" }}>
        <Outlet />
      </Content>
    </AntLayout>
  );
}

export function ProjectLayout() {
  const selected = useSelectedKeys();

  return (
    <AntLayout style={{ minHeight: "100vh" }}>
      <Sider
        width={220}
        style={{
          background: "linear-gradient(180deg, #2e1065 0%, #5b21b6 100%)",
          boxShadow: "4px 0 24px rgba(124, 58, 237, 0.15)",
        }}
      >
        <div
          style={{
            height: 56,
            display: "flex",
            alignItems: "center",
            justifyContent: "center",
            borderBottom: "1px solid rgba(255,255,255,0.1)",
          }}
        >
          <Link
            to="/projects"
            style={{ color: "rgba(255,255,255,0.7)", fontSize: 13, textDecoration: "none" }}
          >
            ← 返回项目列表
          </Link>
        </div>
        <Menu
          theme="dark"
          mode="inline"
          selectedKeys={selected}
          items={projectMenuItems}
          style={{ background: "transparent", borderRight: 0, marginTop: 8 }}
        />
      </Sider>
      <Content style={{ padding: 24, background: "#f5f3ff", minHeight: "100vh" }}>
        <Outlet />
      </Content>
    </AntLayout>
  );
}
