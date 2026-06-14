import { Link, Outlet, useParams } from "react-router-dom";

export function Layout() {
  return (
    <div className="app-layout">
      <nav className="sidebar">
        <div className="sidebar-brand">
          <Link to="/">Quality Test Platform</Link>
        </div>
        <SidebarMenu />
      </nav>
      <main className="main-content">
        <Outlet />
      </main>
    </div>
  );
}

function SidebarMenu() {
  return (
    <ul className="sidebar-menu">
      <li>
        <Link to="/projects">Projects</Link>
      </li>
    </ul>
  );
}

/** Layout for project-scoped pages — shows project nav. */
export function ProjectLayout() {
  const { projectId } = useParams<{ projectId: string }>();
  const pid = Number(projectId);

  return (
    <div className="app-layout">
      <nav className="sidebar">
        <div className="sidebar-brand">
          <Link to="/projects">← Projects</Link>
        </div>
        <ul className="sidebar-menu">
          <li><Link to={`/projects/${pid}`}>Overview</Link></li>
          <li><Link to={`/projects/${pid}/environments`}>Environments</Link></li>
          <li><Link to={`/projects/${pid}/endpoints`}>Endpoints</Link></li>
          <li><Link to={`/projects/${pid}/test-cases`}>Test Cases</Link></li>
          <li><Link to={`/projects/${pid}/test-suites`}>Test Suites</Link></li>
          <li><Link to={`/projects/${pid}/test-runs`}>Test Runs</Link></li>
          <li><Link to={`/projects/${pid}/quality`}>Quality</Link></li>
          <li><Link to={`/projects/${pid}/code-scans`}>Code Scans</Link></li>
          <li><Link to={`/projects/${pid}/testpacks`}>Test Packs</Link></li>
          <li><Link to={`/projects/${pid}/ai`}>AI Records</Link></li>
        </ul>
      </nav>
      <main className="main-content">
        <Outlet />
      </main>
    </div>
  );
}
