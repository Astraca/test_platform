import type {
  Integration,
  IntegrationConfig,
  IntegrationConfigValidation,
  IntegrationRuntimeConfig,
  IntegrationTemplate,
} from "../types/models";
import { API_BASE_URL, api } from "./client";

export function listIntegrations() {
  return api.get<Integration[]>("/api/integrations");
}

export function validateIntegrationConfig(
  integrationId: string,
  action: string,
  rows: Record<string, unknown>[],
) {
  return api.post<IntegrationConfigValidation>(`/api/integrations/${integrationId}/validate`, {
    action,
    rows,
  });
}

export function listIntegrationTemplates(integrationId: string) {
  return api.get<IntegrationTemplate[]>(`/api/integrations/${integrationId}/templates`);
}

export function listProjectIntegrationConfigs(projectId: number) {
  return api.get<IntegrationConfig[]>(`/api/projects/${projectId}/integration-configs`);
}

export function createProjectIntegrationConfig(
  projectId: number,
  payload: Omit<
    IntegrationConfig,
    "id" | "project_id" | "created_at" | "updated_at" | "template_version" | "review_status"
  >,
) {
  return api.post<IntegrationConfig>(`/api/projects/${projectId}/integration-configs`, payload);
}

export function updateProjectIntegrationConfig(
  configId: number,
  payload: Partial<Pick<IntegrationConfig, "name" | "content" | "csv_columns" | "description" | "review_status">>,
) {
  return api.put<IntegrationConfig>(`/api/integration-configs/${configId}`, payload);
}

export function deleteProjectIntegrationConfig(configId: number) {
  return api.delete(`/api/integration-configs/${configId}`);
}

export function generateProjectIntegrationConfig(
  projectId: number,
  payload: {
    integration_id: string;
    action_id: string;
    name: string;
    prompt: string;
    default_values: Record<string, unknown>;
  },
) {
  return api.post<IntegrationConfig>(`/api/projects/${projectId}/integration-configs/ai-generate`, payload);
}

export async function downloadIntegrationConfigCsv(configId: number, filename: string): Promise<void> {
  const response = await fetch(`${API_BASE_URL}/api/integration-configs/${configId}/export.csv`, {
    headers: { Accept: "text/csv" },
  });
  if (!response.ok) throw new Error(`导出失败（${response.status}）`);
  const blob = await response.blob();
  const link = document.createElement("a");
  link.href = URL.createObjectURL(blob);
  link.download = `${filename || "template"}.csv`;
  link.click();
  URL.revokeObjectURL(link.href);
}

export function listIntegrationRuntimeConfigs(projectId: number) {
  return api.get<IntegrationRuntimeConfig[]>(`/api/projects/${projectId}/integration-runtime-configs`);
}

export function createIntegrationRuntimeConfig(
  projectId: number,
  payload: Omit<IntegrationRuntimeConfig, "id" | "project_id" | "created_at" | "updated_at">,
) {
  return api.post<IntegrationRuntimeConfig>(`/api/projects/${projectId}/integration-runtime-configs`, payload);
}

export function updateIntegrationRuntimeConfig(
  configId: number,
  payload: Partial<Pick<IntegrationRuntimeConfig, "name" | "config_format" | "content" | "description">>,
) {
  return api.put<IntegrationRuntimeConfig>(`/api/integration-runtime-configs/${configId}`, payload);
}

export function deleteIntegrationRuntimeConfig(configId: number) {
  return api.delete(`/api/integration-runtime-configs/${configId}`);
}

export async function downloadIntegrationRuntimeConfig(configId: number, filename: string): Promise<void> {
  const response = await fetch(`${API_BASE_URL}/api/integration-runtime-configs/${configId}/download`);
  if (!response.ok) throw new Error(`下载失败（${response.status}）`);
  const blob = await response.blob();
  const link = document.createElement("a");
  link.href = URL.createObjectURL(blob);
  link.download = filename;
  link.click();
  URL.revokeObjectURL(link.href);
}
