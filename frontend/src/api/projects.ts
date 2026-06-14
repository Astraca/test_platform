import type { Project, ProjectQualityOverview, QualityTrend } from "../types/models";
import { api } from "./client";

export function listProjects() {
  return api.get<Project[]>("/api/projects");
}
export function getProject(id: number) {
  return api.get<Project>(`/api/projects/${id}`);
}
export function createProject(data: Partial<Project>) {
  return api.post<Project>("/api/projects", data);
}
export function updateProject(id: number, data: Partial<Project>) {
  return api.put<Project>(`/api/projects/${id}`, data);
}
export function deleteProject(id: number) {
  return api.delete(`/api/projects/${id}`);
}
export function getProjectOverview(id: number) {
  return api.get<ProjectQualityOverview>(`/api/projects/${id}/overview`);
}
export function getQualityTrend(id: number, limit = 10) {
  return api.get<QualityTrend>(`/api/projects/${id}/quality-trend?limit=${limit}`);
}
