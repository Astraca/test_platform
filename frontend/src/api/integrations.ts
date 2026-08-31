import type { Integration, IntegrationConfigValidation } from "../types/models";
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
