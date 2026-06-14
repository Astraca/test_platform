import type { Environment } from "../types/models";
import { api } from "./client";

export function listEnvironments(projectId: number) {
  return api.get<Environment[]>(`/api/projects/${projectId}/environments`);
}
export function getEnvironment(id: number) {
  return api.get<Environment>(`/api/environments/${id}`);
}
export function createEnvironment(projectId: number, data: Record<string, unknown>) {
  return api.post<Environment>(`/api/projects/${projectId}/environments`, data);
}
export function updateEnvironment(id: number, data: Record<string, unknown>) {
  return api.put<Environment>(`/api/environments/${id}`, data);
}
export function deleteEnvironment(id: number) {
  return api.delete<{ deleted: string; new_default: string | null }>(`/api/environments/${id}`);
}
export function setDefaultEnvironment(id: number) {
  return api.post<Environment>(`/api/environments/${id}/set-default`);
}
