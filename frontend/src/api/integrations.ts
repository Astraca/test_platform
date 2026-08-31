import type {
  Integration,
  IntegrationConfig,
  IntegrationConfigValidation,
  IntegrationTemplate,
} from "../types/models";
import { api } from "./client";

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
  payload: Omit<IntegrationConfig, "id" | "project_id" | "created_at" | "updated_at">,
) {
  return api.post<IntegrationConfig>(`/api/projects/${projectId}/integration-configs`, payload);
}
