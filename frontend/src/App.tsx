import { BrowserRouter, Routes, Route, Navigate } from "react-router-dom";
import { ConfigProvider, App as AntApp } from "antd";
import { purpleSoftTheme } from "./theme";
import { Layout, ProjectLayout } from "./components/Layout";
import { ProjectList } from "./pages/ProjectList";
import { ProjectOverview } from "./pages/ProjectOverview";
import { EnvironmentList } from "./pages/EnvironmentList";
import { EndpointList } from "./pages/EndpointList";
import { TestCaseList } from "./pages/TestCaseList";
import { TestCaseDetail } from "./pages/TestCaseDetail";
import { TestSuiteList } from "./pages/TestSuiteList";
import { TestRunList, TestRunDetail } from "./pages/TestRunList";
import { QualityDashboard } from "./pages/QualityDashboard";
import { CodeScanList } from "./pages/CodeScanList";
import { TestPackList } from "./pages/TestPackList";
import { AiRecordList } from "./pages/AiRecordList";
import { IntegrationList } from "./pages/IntegrationList";
import { IntegrationRuntimeConfigList } from "./pages/IntegrationRuntimeConfigList";
import { AiProviderConfigList } from "./pages/AiProviderConfigList";

export function App() {
  return (
    <ConfigProvider theme={purpleSoftTheme}>
      <AntApp>
        <BrowserRouter>
          <Routes>
            <Route element={<Layout />}>
              <Route path="/" element={<Navigate to="/projects" replace />} />
              <Route path="/projects" element={<ProjectList />} />
              <Route path="/integrations" element={<IntegrationList />} />
            </Route>
            <Route element={<ProjectLayout />}>
              <Route path="/projects/:projectId" element={<ProjectOverview />} />
              <Route path="/projects/:projectId/environments" element={<EnvironmentList />} />
              <Route path="/projects/:projectId/endpoints" element={<EndpointList />} />
              <Route path="/projects/:projectId/test-cases" element={<TestCaseList />} />
              <Route path="/projects/:projectId/test-cases/:caseId" element={<TestCaseDetail />} />
              <Route path="/projects/:projectId/test-suites" element={<TestSuiteList />} />
              <Route path="/projects/:projectId/test-runs" element={<TestRunList />} />
              <Route path="/projects/:projectId/test-runs/:runId" element={<TestRunDetail />} />
              <Route path="/projects/:projectId/quality" element={<QualityDashboard />} />
              <Route path="/projects/:projectId/code-scans" element={<CodeScanList />} />
              <Route path="/projects/:projectId/testpacks" element={<TestPackList />} />
              <Route path="/projects/:projectId/ai" element={<AiRecordList />} />
              <Route path="/projects/:projectId/ai-settings" element={<AiProviderConfigList />} />
              <Route path="/projects/:projectId/integrations" element={<IntegrationList />} />
              <Route path="/projects/:projectId/integration-configs" element={<IntegrationRuntimeConfigList />} />
            </Route>
            <Route path="*" element={<Navigate to="/projects" replace />} />
          </Routes>
        </BrowserRouter>
      </AntApp>
    </ConfigProvider>
  );
}
