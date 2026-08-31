import { api } from "./client";
import type { AiProviderConfig } from "../types/models";

export function listAiProviderConfigs(projectId: number) {
  return api.get<AiProviderConfig[]>(`/api/projects/${projectId}/ai-provider-configs`);
}

export function createAiProviderConfig(
  projectId: number,
  payload: Omit<AiProviderConfig, "id" | "project_id" | "created_at" | "updated_at">,
) {
  return api.post<AiProviderConfig>(`/api/projects/${projectId}/ai-provider-configs`, payload);
}

export function updateAiProviderConfig(
  configId: number,
  payload: Partial<Omit<AiProviderConfig, "id" | "project_id" | "created_at" | "updated_at">>,
) {
  return api.put<AiProviderConfig>(`/api/ai-provider-configs/${configId}`, payload);
}

export function deleteAiProviderConfig(configId: number) {
  return api.delete(`/api/ai-provider-configs/${configId}`);
}
