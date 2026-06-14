import type { TestSuite } from "../types/models";
import { api } from "./client";

export function listTestSuites(projectId: number) {
  return api.get<TestSuite[]>(`/api/projects/${projectId}/test-suites`);
}
export function getTestSuite(id: number) {
  return api.get<TestSuite>(`/api/test-suites/${id}`);
}
export function createTestSuite(projectId: number, data: Record<string, unknown>) {
  return api.post<TestSuite>(`/api/projects/${projectId}/test-suites`, data);
}
export function updateTestSuite(id: number, data: Record<string, unknown>) {
  return api.put<TestSuite>(`/api/test-suites/${id}`, data);
}
export function deleteTestSuite(id: number) {
  return api.delete(`/api/test-suites/${id}`);
}
export function addCaseToSuite(suiteId: number, data: Record<string, unknown>) {
  return api.post<TestSuite>(`/api/test-suites/${suiteId}/cases`, data);
}
