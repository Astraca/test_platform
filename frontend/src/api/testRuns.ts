import type { TestRun, TestResult } from "../types/models";
import { api } from "./client";

export interface TestRunList extends TestRun {
  results?: never;
}

export function createTestRun(projectId: number, data: Record<string, unknown>) {
  return api.post<TestRun>(`/api/projects/${projectId}/test-runs`, data);
}
export function listTestRuns(projectId: number) {
  return api.get<TestRunList[]>(`/api/projects/${projectId}/test-runs`);
}
export function getTestRun(id: number) {
  return api.get<TestRun>(`/api/test-runs/${id}`);
}
export function cancelTestRun(id: number) {
  return api.post<TestRun>(`/api/test-runs/${id}/cancel`);
}
export function getRunResults(id: number) {
  return api.get<TestResult[]>(`/api/test-runs/${id}/results`);
}
