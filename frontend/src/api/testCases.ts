import type { TestCase, TestCaseListResponse, TestRun } from "../types/models";
import { api } from "./client";

export function listTestCases(projectId: number, params?: Record<string, string>) {
  const qs = params ? "?" + new URLSearchParams(params).toString() : "";
  return api.get<TestCaseListResponse>(`/api/projects/${projectId}/test-cases${qs}`);
}
export function getTestCase(id: number) {
  return api.get<TestCase>(`/api/test-cases/${id}`);
}
export function createTestCase(projectId: number, data: Record<string, unknown>) {
  return api.post<TestCase>(`/api/projects/${projectId}/test-cases`, data);
}
export function updateTestCase(id: number, data: Record<string, unknown>) {
  return api.put<TestCase>(`/api/test-cases/${id}`, data);
}
export function deleteTestCase(id: number) {
  return api.delete(`/api/test-cases/${id}`);
}
export function approveTestCase(id: number) {
  return api.post<TestCase>(`/api/test-cases/${id}/approve`);
}
export function returnTestCaseToDraft(id: number) {
  return api.post<TestCase>(`/api/test-cases/${id}/return-to-draft`);
}
export function disableTestCase(id: number) {
  return api.post<TestCase>(`/api/test-cases/${id}/disable`);
}
export function enableTestCase(id: number) {
  return api.post<TestCase>(`/api/test-cases/${id}/enable`);
}
export function duplicateTestCase(id: number) {
  return api.post<TestCase>(`/api/test-cases/${id}/duplicate`);
}
export function runTestCase(id: number) {
  return api.post<TestRun>(`/api/test-cases/${id}/run`);
}
