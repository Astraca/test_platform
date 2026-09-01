import type { CodeScanRun, TestPackInfo, TestPack, AiRecord } from "../types/models";
import { api } from "./client";

// ── Code Scan ─────────────────────────────────────────────────────────

export function createCodeScan(projectId: number, data: { scan_type: string }) {
  return api.post<CodeScanRun>(`/api/projects/${projectId}/code-scans`, data);
}
export function listCodeScans(projectId: number) {
  return api.get<CodeScanRun[]>(`/api/projects/${projectId}/code-scans`);
}
export function getCodeScan(id: number) {
  return api.get<CodeScanRun>(`/api/code-scans/${id}`);
}

// ── TestPack ──────────────────────────────────────────────────────────

export function listAvailableTestPacks() {
  return api.get<TestPackInfo[]>("/api/testpacks");
}
export function importTestPack(name: string) {
  return api.post<TestPack>("/api/testpacks/import", { pack_name: name });
}
export function listImportedTestPacks() {
  return api.get<TestPack[]>("/api/testpacks/imported");
}
export function deleteImportedTestPack(id: number) {
  return api.delete(`/api/testpacks/${id}`);
}
export function applyTestPack(projectId: number, packName: string) {
  return api.post<{ cases: number; suites: number; warnings: string[] }>(
    `/api/projects/${projectId}/testpacks/apply`,
    { pack_name: packName },
  );
}

// ── AI ────────────────────────────────────────────────────────────────

export function generateTestCases(projectId: number, endpointId: number, count = 3) {
  return api.post<{ ai_record_id: number; case_count: number }>(
    "/api/ai/generate-test-cases",
    { project_id: projectId, endpoint_id: endpointId, count },
  );
}
export function summarizeFailure(testResultId: number) {
  return api.post<Record<string, unknown>>("/api/ai/summarize-failure", {
    test_result_id: testResultId,
  });
}
export function listAiRecords(projectId: number) {
  return api.get<AiRecord[]>(`/api/projects/${projectId}/ai-records`);
}
export function reviewAiRecord(id: number, action: "accept" | "reject") {
  return api.post<AiRecord>(`/api/ai-records/${id}/review`, { action });
}
