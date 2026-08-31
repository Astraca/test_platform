/** Shared type definitions matching backend Pydantic schemas. */

// ── Project / Environment ──────────────────────────────────────────────

export interface Project {
  id: number;
  name: string;
  description: string | null;
  project_type: string;
  repo_url: string | null;
  backend_base_url: string | null;
  frontend_base_url: string | null;
  created_at: string;
  updated_at: string;
}

export interface Environment {
  id: number;
  project_id: number;
  name: string;
  base_url: string;
  auth_type: "none" | "bearer_token" | "api_key_header" | "cookie" | "basic_auth";
  auth_config_masked: Record<string, string>;
  request_timeout_seconds: number;
  variables: Record<string, string>;
  is_default: boolean;
  created_at: string;
  updated_at: string;
}

// ── Endpoint / ApiSpec ─────────────────────────────────────────────────

export interface Endpoint {
  id: number;
  project_id: number;
  api_spec_id: number | null;
  method: string;
  path: string;
  summary: string | null;
  description: string | null;
  tags: string[];
  request_schema: Record<string, unknown>;
  response_schema: Record<string, unknown>;
  auth_required: boolean;
  enabled: boolean;
  created_at: string;
  updated_at: string;
}

export interface ApiSpec {
  id: number;
  project_id: number;
  name: string;
  spec_type: string;
  content_hash: string;
  version: string | null;
  imported_at: string;
  created_at: string;
}

// ── TestCase / TestStep ────────────────────────────────────────────────

export interface TestStep {
  id: number;
  test_case_id: number;
  step_order: number;
  name: string;
  method: string;
  path: string;
  headers: Record<string, unknown>;
  query_params: Record<string, unknown>;
  request_body: Record<string, unknown>;
  form_data: Record<string, unknown>;
  file_refs: Record<string, unknown>;
  assertions: AssertionDef[];
  extractors: ExtractorDef[];
  continue_on_failure: boolean;
  timeout_seconds: number | null;
  created_at: string;
  updated_at: string;
}

export interface TestCase {
  id: number;
  project_id: number;
  endpoint_id: number | null;
  endpoint_method: string | null;
  endpoint_path: string | null;
  endpoint_enabled: boolean | null;
  step_count: number;
  name: string;
  description: string | null;
  case_type: string;
  priority: string;
  source: string;
  status: string;
  tags: string[];
  preconditions: Record<string, unknown>;
  steps: TestStep[];
  created_at: string;
  updated_at: string;
}

export interface TestCaseListResponse {
  items: TestCase[];
  total: number;
  page: number;
  page_size: number;
}

export interface AssertionDef {
  type: string;
  operator?: string;
  expected?: unknown;
  path?: string;
  name?: string;
  pattern?: string;
}

export interface ExtractorDef {
  name: string;
  source: "json" | "header" | "cookie";
  path: string;
}

// ── TestSuite ──────────────────────────────────────────────────────────

export interface TestSuite {
  id: number;
  project_id: number;
  name: string;
  description: string | null;
  source: string;
  suite_type: string;
  status: string;
  stop_on_failure: boolean;
  tags: string[];
  suite_variables: Record<string, unknown>;
  case_count: number;
  case_links: SuiteCaseLink[];
  created_at: string;
  updated_at: string;
}

export interface TestSuiteListResponse {
  items: TestSuite[];
  total: number;
  page: number;
  page_size: number;
}

export interface SuiteCaseLink {
  id: number;
  suite_id: number;
  test_case_id: number;
  execution_order: number;
  enabled: boolean;
  created_at: string;
  test_case?: {
    id: number;
    name: string;
    status: string;
    case_type: string;
    priority: string;
    endpoint_method: string | null;
    endpoint_path: string | null;
    endpoint_enabled: boolean | null;
    step_count: number;
  };
}

// ── TestRun / TestResult ───────────────────────────────────────────────

export interface TestRun {
  id: number;
  project_id: number;
  environment_id: number | null;
  environment_name: string | null;
  suite_id: number | null;
  suite_name: string | null;
  name: string;
  trigger_type: string;
  status: "pending" | "running" | "passed" | "failed" | "canceled" | "error";
  run_variables: Record<string, unknown>;
  started_at: string | null;
  finished_at: string | null;
  total_count: number;
  passed_count: number;
  failed_count: number;
  skipped_count: number;
  error_count: number;
  created_at: string;
  results?: TestResult[];
}

export interface TestResult {
  id: number;
  test_run_id: number;
  test_case_id: number | null;
  status: string;
  request_snapshot: Record<string, unknown> | null;
  response_status_code: number | null;
  response_headers: Record<string, unknown> | null;
  response_body_truncated: string | null;
  response_time_ms: number | null;
  assertion_results: AssertionResult[];
  extracted_variables: Record<string, unknown>;
  error_message: string | null;
  started_at: string | null;
  finished_at: string | null;
}

export interface AssertionResult {
  type: string;
  passed: boolean;
  expected: unknown;
  actual: unknown;
  message: string;
  [key: string]: unknown;
}

// ── Quality ────────────────────────────────────────────────────────────

export interface ProjectQualityOverview {
  project_id: number;
  project_name: string;
  total_test_cases: number;
  approved_test_cases: number;
  total_test_runs: number;
  last_run_id: number | null;
  last_run_status: string | null;
  pass_rate: number | null;
  fail_rate: number | null;
  endpoint_count: number;
  endpoints_with_tests: number;
  endpoint_coverage: number | null;
  avg_response_time_ms: number | null;
  p95_response_time_ms: number | null;
  slow_endpoint_count: number;
  total_assertions: number;
  passed_assertions: number;
  assertion_pass_rate: number | null;
}

export interface QualityTrend {
  project_id: number;
  points: QualityTrendPoint[];
}

export interface QualityTrendPoint {
  run_id: number;
  run_name: string;
  started_at: string | null;
  pass_rate: number | null;
  total_count: number;
  passed_count: number;
  failed_count: number;
}

// ── CodeScan ───────────────────────────────────────────────────────────

export interface CodeScanRun {
  id: number;
  project_id: number;
  scan_type: string;
  target_path: string | null;
  command: string;
  status: string;
  stdout: string | null;
  stderr: string | null;
  issue_count: number;
  started_at: string | null;
  finished_at: string | null;
}

// ── TestPack ───────────────────────────────────────────────────────────

export interface TestPackInfo {
  name: string;
  version: string;
  target_type: string;
  description: string | null;
}

export interface TestPack {
  id: number;
  name: string;
  version: string;
  description: string | null;
  target_type: string;
  source_path: string | null;
  imported_at: string | null;
  created_at: string;
}

// ── AI ─────────────────────────────────────────────────────────────────

export interface AiRecord {
  id: number;
  project_id: number;
  related_type: string | null;
  related_id: number | null;
  task_type: string;
  input_context: Record<string, unknown>;
  output_content: string | null;
  parsed_output: Record<string, unknown> | null;
  review_status: string;
  error_message: string | null;
  created_at: string;
}

// ── Legacy integrations ──────────────────────────────────────────────

export interface IntegrationField {
  name: string;
  label: string;
  type: string;
  required: boolean;
}

export interface IntegrationAction {
  id: string;
  name: string;
  mode: string;
  input_format: string;
  fields: IntegrationField[];
}

export interface Integration {
  id: string;
  name: string;
  version: string;
  kind: string;
  source_path: string;
  description: string;
  safety: string;
  actions: IntegrationAction[];
}

export interface IntegrationConfigValidation {
  integration_id: string;
  action: string;
  valid: boolean;
  errors: string[];
  row_count: number;
}

export interface IntegrationTemplate {
  path: string;
  name: string;
  content_format: string;
  content: Record<string, unknown>;
}

export interface IntegrationConfig {
  id: number;
  project_id: number;
  integration_id: string;
  action_id: string;
  name: string;
  source: "template" | "manual" | "ai_generated";
  content_format: string;
  template_path: string | null;
  template_version: number;
  review_status: "pending_review" | "approved" | "rejected";
  csv_columns: string[];
  content: Record<string, unknown>;
  description: string | null;
  created_at: string;
  updated_at: string;
}

export interface IntegrationRuntimeConfig {
  id: number;
  project_id: number;
  integration_id: string;
  name: string;
  config_format: "ini" | "dotenv" | "yaml" | "toml";
  content: string;
  description: string | null;
  created_at: string;
  updated_at: string;
}

export interface AiProviderConfig {
  id: number;
  project_id: number;
  name: string;
  provider: "mock" | "openai_compatible" | "ollama";
  endpoint_url: string | null;
  model_identifier: string | null;
  credential_ref: string | null;
  temperature_milli: number;
  system_prompt: string | null;
  prompt_templates: Record<string, string>;
  is_default: boolean;
  created_at: string;
  updated_at: string;
}
