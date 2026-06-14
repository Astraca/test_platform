import type { ApiSpec, Endpoint } from "../types/models";
import { api } from "./client";

export function listEndpoints(projectId: number, params?: Record<string, string>) {
  const qs = params ? "?" + new URLSearchParams(params).toString() : "";
  return api.get<Endpoint[]>(`/api/projects/${projectId}/endpoints${qs}`);
}
export function getEndpoint(id: number) {
  return api.get<Endpoint>(`/api/endpoints/${id}`);
}
export function updateEndpoint(id: number, data: Partial<Endpoint>) {
  return api.put<Endpoint>(`/api/endpoints/${id}`, data);
}
export function importApiSpec(
  projectId: number,
  data: { name: string; spec_type: string; raw_content: string },
) {
  return api.post<ApiSpec>(`/api/projects/${projectId}/api-specs/import`, data);
}
export function listApiSpecs(projectId: number) {
  return api.get<ApiSpec[]>(`/api/projects/${projectId}/api-specs`);
}
export function deleteEndpoint(id: number) {
  return api.delete(`/api/endpoints/${id}`);
}
