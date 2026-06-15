import type { TestSuite, TestSuiteListResponse } from "../types/models";
import { api } from "./client";

export function listTestSuites(projectId: number, params?: Record<string, string>) {
  const qs = params ? "?" + new URLSearchParams(params).toString() : "";
  return api.get<TestSuiteListResponse>(`/api/projects/${projectId}/test-suites${qs}`);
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
export function addCaseToSuite(suiteId: number, data: { test_case_id: number; execution_order?: number }) {
  return api.post<TestSuite>(`/api/test-suites/${suiteId}/cases`, data);
}
export function removeCaseFromSuite(suiteId: number, testCaseId: number) {
  return api.delete<TestSuite>(`/api/test-suites/${suiteId}/cases/${testCaseId}`);
}
export function enableSuiteCase(suiteId: number, testCaseId: number) {
  return api.post<TestSuite>(`/api/test-suites/${suiteId}/cases/${testCaseId}/enable`);
}
export function disableSuiteCase(suiteId: number, testCaseId: number) {
  return api.post<TestSuite>(`/api/test-suites/${suiteId}/cases/${testCaseId}/disable`);
}
export function reorderSuiteCases(suiteId: number, items: { test_case_id: number; execution_order: number; enabled?: boolean }[]) {
  return api.put<TestSuite>(`/api/test-suites/${suiteId}/cases/reorder`, items);
}
export function runTestSuite(suiteId: number) {
  return api.post(`/api/test-suites/${suiteId}/run`);
}
