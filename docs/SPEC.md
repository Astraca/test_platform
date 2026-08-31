# SPEC.md：软件项目质量分析与智能测试平台技术规格说明

## 1. 技术架构

平台采用前后端分离架构。

```text
React + TypeScript 前端
        ↓
FastAPI 后端 API
        ↓
Service 层
        ↓
Runner / Analyzer / AI / TestPack 子系统
        ↓
PostgreSQL / Redis / File Storage
        ↓
被测系统 SUT
```

SUT 表示 System Under Test，即被测系统。

当前科研分析系统是一个 SUT。后续可以接入 Demo SUT、开源 SUT 或其他业务系统。

## 2. 技术栈

### 2.1 后端

1. Python 3.11+。
2. uv。
3. FastAPI。
4. Pydantic。
5. SQLAlchemy 或 SQLModel。
6. PostgreSQL。
7. Redis。
8. httpx。
9. pytest。
10. pytest-cov。
11. Ruff。
12. Alembic。
13. Jinja2 或 Markdown 模板。

### 2.2 前端

1. React。
2. TypeScript。
3. Vite。
4. React Router。
5. TanStack Query 或 Axios。
6. Ant Design 或 MUI。
7. ECharts 或 Recharts。
8. Zustand 或 Redux Toolkit。

### 2.3 开发环境

推荐在 WSL2 Ubuntu 24.04 中开发后端。

不建议在同一项目中混用 pip、conda、poetry。Python 依赖统一由 uv 管理。

## 3. 推荐目录结构

```text
quality-test-platform/
  backend/
    app/
      main.py

      api/
        deps.py
        routes_projects.py
        routes_environments.py
        routes_api_specs.py
        routes_endpoints.py
        routes_test_cases.py
        routes_test_suites.py
        routes_test_runs.py
        routes_quality.py
        routes_code_scans.py
        routes_ai.py
        routes_testpacks.py
        routes_reports.py

      core/
        config.py
        logging.py
        exceptions.py
        security.py
        constants.py
        masking.py

      db/
        base.py
        session.py
        migrations/

      models/
        project.py
        environment.py
        api_spec.py
        endpoint.py
        test_case.py
        test_step.py
        test_suite.py
        test_run.py
        test_result.py
        fixture.py
        quality_metric.py
        code_scan.py
        ai_record.py
        report.py
        testpack.py

      schemas/
        project.py
        environment.py
        api_spec.py
        endpoint.py
        test_case.py
        test_suite.py
        test_run.py
        fixture.py
        quality.py
        code_scan.py
        ai.py
        report.py
        testpack.py

      services/
        project_service.py
        environment_service.py
        api_spec_service.py
        endpoint_service.py
        test_case_service.py
        test_suite_service.py
        test_run_service.py
        fixture_service.py
        quality_service.py
        code_scan_service.py
        report_service.py
        testpack_service.py

      runners/
        http_runner.py
        suite_runner.py
        assertion_engine.py
        variable_engine.py
        request_builder.py
        response_recorder.py

      analyzers/
        coverage_analyzer.py
        latency_analyzer.py
        failure_analyzer.py
        quality_metric_analyzer.py
        code_quality_analyzer.py

      ai/
        client.py
        mock_client.py
        case_generator.py
        failure_summarizer.py
        quality_summarizer.py
        prompts/
          generate_test_cases.md
          summarize_failure.md
          summarize_quality.md

      testpacks/
        loader.py
        validator.py
        importer.py

      reports/
        templates/
        renderer.py

      tests/
        unit/
        integration/
        fixtures/

    pyproject.toml
    uv.lock
    .env.example
    README.md

  frontend/
    src/
      api/
      pages/
      components/
      routes/
      stores/
      charts/
      types/
      hooks/
      utils/
    package.json
    README.md

  testpacks/
    research_analysis/
      metadata.yaml
      suites/
      cases/
      fixtures/
      README.md

    demo_sut/
      metadata.yaml
      suites/
      cases/
      fixtures/
      README.md

  docs/
    PRD.md
    SPEC.md
    AGENTS.md
    API_CONTRACT.md
    DB_SCHEMA.md
    TEST_PLAN.md

  AGENTS.md
  CLAUDE.md
  docker-compose.yml
  README.md
```

## 4. 后端分层规则

后端必须遵循：

```text
api routes
  ↓
schemas
  ↓
services
  ↓
models/db
  ↓
runners / analyzers / ai / testpacks
```

规则：

1. route 层只处理 HTTP 请求、参数校验和响应。
2. service 层处理业务逻辑。
3. runner 层处理测试执行。
4. analyzer 层处理统计分析。
5. ai 层处理 AI 输入输出。
6. testpack 层处理测试包加载和导入。
7. models 只定义数据库结构。
8. schemas 只定义请求响应结构。
9. 不允许在 route 中写复杂执行逻辑。
10. 不允许在 runner 中写数据库事务细节。

## 5. 核心数据模型

## 5.1 Project

表示一个被测项目。

字段：

1. id。
2. name。
3. description。
4. project_type。
5. repo_url。
6. backend_base_url。
7. frontend_base_url。
8. created_at。
9. updated_at。

project_type 不参与核心逻辑分支，只用于展示和测试包推荐。

## 5.2 Environment

表示一个项目的测试环境。

字段：

1. id。
2. project_id。
3. name。
4. base_url。
5. auth_type。
6. auth_config_encrypted。
7. request_timeout_seconds。
8. variables。
9. is_default。
10. created_at。
11. updated_at。

`variables` 仅保存非敏感环境变量；地址、认证和变量与批量模板分开。auth_config 必须脱敏展示，
不配置客户端证书或 CA 文件。

## 5.3 ApiSpec

表示导入的接口文档。

字段：

1. id。
2. project_id。
3. name。
4. spec_type。
5. raw_content。
6. content_hash。
7. version。
8. imported_at。
9. created_at。

spec_type 支持：

1. openapi_json。
2. openapi_yaml。
3. manual。

## 5.4 Endpoint

表示接口。

字段：

1. id。
2. project_id。
3. api_spec_id。
4. method。
5. path。
6. summary。
7. description。
8. tags。
9. request_schema。
10. response_schema。
11. auth_required。
12. enabled。
13. created_at。
14. updated_at。

## 5.5 TestCase

表示测试用例。

字段：

1. id。
2. project_id。
3. endpoint_id。
4. name。
5. description。
6. case_type。
7. priority。
8. source。
9. status。
10. tags。
11. preconditions。
12. created_at。
13. updated_at。

case_type：

1. api。
2. flow。
3. auth。
4. file_upload。
5. boundary。
6. negative。
7. performance_basic。
8. e2e。

source：

1. manual。
2. ai_generated。
3. imported。
4. testpack。
5. openapi_generated。

status：

1. draft。
2. pending_review。
3. approved。
4. disabled。

## 5.6 TestStep

表示测试用例中的一个执行步骤。

字段：

1. id。
2. test_case_id。
3. step_order。
4. name。
5. method。
6. path。
7. headers。
8. query_params。
9. request_body。
10. form_data。
11. file_refs。
12. assertions。
13. extractors。
14. continue_on_failure。
15. timeout_seconds。
16. created_at。
17. updated_at。

## 5.7 TestSuite

表示测试套件。

字段：

1. id。
2. project_id。
3. name。
4. description。
5. source。
6. tags。
7. suite_variables。
8. setup_steps。
9. teardown_steps。
10. created_at。
11. updated_at。

source：

1. manual。
2. testpack。
3. ai_generated。
4. imported。

## 5.8 TestSuiteCase

表示测试套件与测试用例的关联。

字段：

1. id。
2. suite_id。
3. test_case_id。
4. execution_order。
5. enabled。

## 5.9 TestRun

表示一次测试运行。

字段：

1. id。
2. project_id。
3. environment_id。
4. suite_id。
5. name。
6. trigger_type。
7. status。
8. started_at。
9. finished_at。
10. total_count。
11. passed_count。
12. failed_count。
13. skipped_count。
14. error_count。
15. created_at。

status：

1. pending。
2. running。
3. passed。
4. failed。
5. canceled。
6. error。

## 5.10 TestResult

表示单个测试用例的执行结果。

字段：

1. id。
2. test_run_id。
3. test_case_id。
4. status。
5. request_snapshot。
6. response_status_code。
7. response_headers。
8. response_body_truncated。
9. response_time_ms。
10. assertion_results。
11. extracted_variables。
12. error_message。
13. started_at。
14. finished_at。

## 5.11 Fixture

表示测试数据。

字段：

1. id。
2. project_id。
3. testpack_id。
4. name。
5. fixture_type。
6. file_path。
7. json_content。
8. content_hash。
9. description。
10. created_at。

fixture_type：

1. file。
2. json。
3. text。
4. csv。
5. binary。

## 5.12 TestPack

表示测试包。

字段：

1. id。
2. name。
3. version。
4. description。
5. target_type。
6. source_path。
7. imported_at。
8. created_at。

target_type 示例：

1. generic_api。
2. research_analysis。
3. demo_sut。

target_type 仅用于匹配建议，不得触发核心硬编码逻辑。

## 5.13 IntegrationConfig

表示某个项目使用一套集成脚本时保存的配置资产。集成目录由
`integrations/registry.yaml` 全局声明，配置必须归属于项目，不直接归属于平台全局。

字段：

1. id。
2. project_id。
3. integration_id。
4. action_id。
5. name。
6. source（template、manual、ai_generated）。
7. content_format。
8. template_path。
9. template_version。
10. review_status。
11. csv_columns。
12. content。
13. description。
14. created_at。
15. updated_at。

`content` 只保存经过校验的 JSON 结构。敏感凭据不得写入配置正文，后续执行适配器应通过
项目环境或密钥引用注入。模板导入仅允许读取集成副本目录中声明的 `.example` 文件和
`examples/` 下的样例文件，并拒绝路径穿越。

`review_status` 支持 `pending_review`、`approved` 和 `rejected`。AI 生成内容必须为
`pending_review`；CSV 导出使用 `csv_columns` 的固定顺序，并编码为 UTF-8 with BOM。

## 5.13.1 IntegrationRuntimeConfig

表示一个集成在项目中的文件型运行配置，独立于 `IntegrationConfig` 的 CSV 行模板。

字段：`project_id`、`integration_id`、`name`、`config_format`、`content`、`description`、
`created_at`、`updated_at`。`config_format` 仅允许 `ini`、`dotenv`、`yaml`、`toml`。
内容写入前必须完成对应格式解析，并拒绝明文敏感值。

## 5.13.2 AiProviderConfig

表示项目的 AI 服务与 Prompt 配置。字段采用通用命名：`provider`、`endpoint_url`、
`model_identifier`、`credential_ref`、`temperature_milli`、`system_prompt`、
`prompt_templates`、`is_default`。Provider 支持 `mock`、`ollama`、`openai_compatible`；
本地服务使用普通 HTTP 端点，凭据如有需要必须使用引用而非明文。

## 5.14 QualityMetric

表示质量指标。

字段：

1. id。
2. project_id。
3. test_run_id。
4. metric_name。
5. metric_value。
6. metric_unit。
7. dimension。
8. recorded_at。

metric_name 示例：

1. pass_rate。
2. fail_rate。
3. endpoint_coverage。
4. suite_pass_rate。
5. avg_response_time。
6. p95_response_time。
7. slow_endpoint_count。
8. code_issue_count。
9. test_coverage。
10. ai_case_acceptance_rate。

## 5.15 CodeScanRun

表示代码扫描记录。

字段：

1. id。
2. project_id。
3. scan_type。
4. target_path。
5. command。
6. status。
7. stdout。
8. stderr。
9. issue_count。
10. started_at。
11. finished_at。

scan_type：

1. ruff。
2. pytest。
3. coverage。
4. frontend_lint。
5. custom。

## 5.16 AiRecord

表示 AI 操作记录。

字段：

1. id。
2. project_id。
3. related_type。
4. related_id。
5. task_type。
6. input_context。
7. output_content。
8. parsed_output。
9. review_status。
10. error_message。
11. created_at。

task_type：

1. generate_test_cases。
2. summarize_failure。
3. summarize_quality。
4. suggest_assertions。

review_status：

1. not_required。
2. pending_review。
3. accepted。
4. rejected。

## 6. API 设计

## 6.1 Project API

```text
POST   /api/projects
GET    /api/projects
GET    /api/projects/{project_id}
PUT    /api/projects/{project_id}
DELETE /api/projects/{project_id}
GET    /api/projects/{project_id}/overview
```

## 6.2 Environment API

```text
POST   /api/projects/{project_id}/environments
GET    /api/projects/{project_id}/environments
GET    /api/environments/{environment_id}
PUT    /api/environments/{environment_id}
DELETE /api/environments/{environment_id}
POST   /api/environments/{environment_id}/set-default
```

## 6.3 ApiSpec / Endpoint API

```text
POST /api/projects/{project_id}/api-specs/import
GET  /api/projects/{project_id}/api-specs
GET  /api/projects/{project_id}/endpoints
GET  /api/endpoints/{endpoint_id}
PUT  /api/endpoints/{endpoint_id}
POST /api/projects/{project_id}/endpoints/manual
```

## 6.4 TestCase API

```text
POST   /api/projects/{project_id}/test-cases
GET    /api/projects/{project_id}/test-cases
GET    /api/test-cases/{case_id}
PUT    /api/test-cases/{case_id}
DELETE /api/test-cases/{case_id}
POST   /api/test-cases/{case_id}/approve
POST   /api/test-cases/{case_id}/disable
POST   /api/test-cases/{case_id}/duplicate
POST   /api/test-cases/{case_id}/run
```

## 6.5 TestSuite API

```text
POST   /api/projects/{project_id}/test-suites
GET    /api/projects/{project_id}/test-suites
GET    /api/test-suites/{suite_id}
PUT    /api/test-suites/{suite_id}
DELETE /api/test-suites/{suite_id}
POST   /api/test-suites/{suite_id}/cases
PUT    /api/test-suites/{suite_id}/cases/reorder
POST   /api/test-suites/{suite_id}/run
```

## 6.6 TestRun API

```text
POST /api/projects/{project_id}/test-runs
GET  /api/projects/{project_id}/test-runs
GET  /api/test-runs/{run_id}
POST /api/test-runs/{run_id}/cancel
GET  /api/test-runs/{run_id}/results
GET  /api/test-runs/{run_id}/metrics
```

## 6.7 Fixture API

```text
POST   /api/projects/{project_id}/fixtures
GET    /api/projects/{project_id}/fixtures
GET    /api/fixtures/{fixture_id}
DELETE /api/fixtures/{fixture_id}
```

## 6.8 TestPack API

```text
GET  /api/testpacks
POST /api/testpacks/import
POST /api/projects/{project_id}/testpacks/{testpack_id}/apply
GET  /api/projects/{project_id}/testpacks
```

## 6.9 CodeScan API

```text
POST /api/projects/{project_id}/code-scans
GET  /api/projects/{project_id}/code-scans
GET  /api/code-scans/{scan_id}
```

## 6.10 AI API

```text
POST /api/ai/generate-test-cases
POST /api/ai/summarize-failure
POST /api/ai/summarize-quality
GET  /api/projects/{project_id}/ai-records
POST /api/ai-records/{record_id}/accept
POST /api/ai-records/{record_id}/reject
```

## 6.11 Report API

```text
POST /api/test-runs/{run_id}/reports
GET  /api/reports/{report_id}
GET  /api/reports/{report_id}/download
```

## 6.12 Integration API

```text
GET  /api/integrations
GET  /api/integrations/{integration_id}/templates
POST /api/integrations/{integration_id}/validate
GET  /api/projects/{project_id}/integration-configs
POST /api/projects/{project_id}/integration-configs
POST /api/projects/{project_id}/integration-configs/ai-generate
PUT  /api/integration-configs/{config_id}
DELETE /api/integration-configs/{config_id}
GET  /api/integration-configs/{config_id}/export.csv
GET  /api/projects/{project_id}/integration-runtime-configs
POST /api/projects/{project_id}/integration-runtime-configs
PUT  /api/integration-runtime-configs/{config_id}
DELETE /api/integration-runtime-configs/{config_id}
GET  /api/integration-runtime-configs/{config_id}/download
```

当前 API 负责目录发现、模板读取、行级表格维护、UTF-8 CSV 导出、AI 草稿和项目配置持久化，
不执行旧脚本。后续执行应由固定入口适配器提交到隔离 Worker，统一转换为 TestRun、TestResult
和 Artifact。

## 6.13 AI Provider Config API

```text
GET    /api/projects/{project_id}/ai-provider-configs
POST   /api/projects/{project_id}/ai-provider-configs
PUT    /api/ai-provider-configs/{config_id}
DELETE /api/ai-provider-configs/{config_id}
```

## 7. 测试执行器规格

## 7.1 输入结构

```json
{
  "project_id": 1,
  "environment_id": 1,
  "suite_id": 10,
  "test_case_ids": [1, 2, 3],
  "run_variables": {
    "username": "test_user"
  }
}
```

## 7.2 执行流程

1. 创建 TestRun。
2. 加载 Environment。
3. 加载 TestSuite 或 TestCase。
4. 初始化变量上下文。
5. 按顺序执行 TestStep。
6. 替换 path、headers、query、body 中的变量。
7. 发送 HTTP 请求。
8. 记录请求快照。
9. 记录响应快照。
10. 执行断言。
11. 执行变量提取。
12. 记录 TestResult。
13. 更新 TestRun 统计。
14. 生成 QualityMetric。

## 7.3 变量替换规则

变量格式：

```text
{{variable_name}}
```

变量作用域优先级：

```text
step local > case > suite > run > environment
```

如果变量不存在，执行器必须报错，不得静默替换为空字符串。

## 7.4 请求构造规则

支持：

1. method。
2. path。
3. headers。
4. query_params。
5. json body。
6. form data。
7. multipart file。
8. timeout。

暂不支持：

1. 任意 Python 脚本。
2. 任意 shell 命令。
3. 浏览器录制回放脚本。

## 7.5 响应记录规则

必须记录：

1. status_code。
2. headers。
3. response_body。
4. response_time_ms。
5. error_message。

响应体超过限制时截断保存。

默认最大响应体保存大小：

```text
MAX_RESPONSE_BODY_SIZE=200000
```

## 8. 断言引擎规格

## 8.1 状态码断言

```json
{
  "type": "status_code",
  "operator": "eq",
  "expected": 200
}
```

## 8.2 响应时间断言

```json
{
  "type": "response_time",
  "operator": "lt",
  "expected": 3000
}
```

## 8.3 JSONPath 存在断言

```json
{
  "type": "json_path_exists",
  "path": "$.data.id"
}
```

## 8.4 JSONPath 值断言

```json
{
  "type": "json_path_value",
  "path": "$.success",
  "operator": "eq",
  "expected": true
}
```

## 8.5 JSONPath 类型断言

```json
{
  "type": "json_path_type",
  "path": "$.data.items",
  "expected": "array"
}
```

## 8.6 字符串包含断言

```json
{
  "type": "body_contains",
  "expected": "success"
}
```

## 8.7 数组长度断言

```json
{
  "type": "json_array_length",
  "path": "$.data.items",
  "operator": "gte",
  "expected": 1
}
```

## 8.8 操作符

支持：

1. eq。
2. ne。
3. gt。
4. gte。
5. lt。
6. lte。
7. contains。
8. not_contains。
9. regex。

## 9. Test Pack 规格

## 9.1 Test Pack 目录结构

```text
testpacks/research_analysis/
  metadata.yaml
  fixtures/
    classification_sample.csv
    regression_sample.csv
    missing_values.csv
  suites/
    smoke_suite.yaml
    training_flow_suite.yaml
    prediction_flow_suite.yaml
  cases/
    upload_dataset.yaml
    train_model.yaml
    predict.yaml
    ai_analysis.yaml
  README.md
```

## 9.2 metadata.yaml

```yaml
name: research_analysis
version: 0.1.0
target_type: research_analysis
description: Test pack for research analysis systems
required_features:
  - openapi
  - file_upload
  - auth_optional
  - async_task_optional
```

## 9.3 Test Pack Case 示例

```yaml
name: Upload classification dataset
case_type: file_upload
priority: P1
source: testpack
tags:
  - research_analysis
  - dataset
  - upload
steps:
  - name: Upload CSV file
    method: POST
    path: /api/datasets/upload
    headers: {}
    query_params: {}
    file_refs:
      file: classification_sample.csv
    assertions:
      - type: status_code
        operator: eq
        expected: 200
      - type: json_path_exists
        path: $.data.id
    extractors:
      - name: dataset_id
        source: json
        path: $.data.id
```

注意：`dataset_id` 只存在于变量和响应提取器中，不进入平台核心表字段。

## 10. AI 模块规格

## 10.1 AI Provider

支持：

1. mock。
2. openai_compatible。
3. local_http。

MVP 默认使用 mock，避免测试依赖真实模型。

## 10.2 用例生成输入

```json
{
  "project_id": 1,
  "endpoint": {
    "method": "POST",
    "path": "/api/items",
    "request_schema": {},
    "response_schema": {}
  },
  "context": {
    "project_description": "Generic API project",
    "existing_cases": []
  }
}
```

## 10.3 用例生成输出

AI 必须输出 JSON 数组：

```json
[
  {
    "name": "Create item successfully",
    "case_type": "api",
    "priority": "P1",
    "description": "Create an item with valid payload",
    "steps": [
      {
        "name": "Send create request",
        "method": "POST",
        "path": "/api/items",
        "headers": {},
        "query_params": {},
        "request_body": {
          "name": "test item"
        },
        "assertions": [
          {
            "type": "status_code",
            "operator": "eq",
            "expected": 200
          }
        ],
        "extractors": []
      }
    ]
  }
]
```

后端必须校验：

1. 必须是 JSON。
2. 必须是数组。
3. 每个用例必须有 name。
4. 每个用例必须至少有一个 step。
5. 每个 step 必须有 method 和 path。
6. assertions 必须符合断言 schema。

通过校验后创建用例，状态为 pending_review。

## 10.4 失败摘要输入

```json
{
  "test_case_name": "Create item successfully",
  "request_snapshot": {},
  "response_status_code": 500,
  "response_body": "...",
  "assertion_results": [],
  "error_message": "Internal Server Error"
}
```

## 10.5 失败摘要输出

```json
{
  "phenomenon": "The API returned HTTP 500.",
  "possible_causes": [
    "Unhandled server exception",
    "Invalid request body not handled correctly"
  ],
  "impact": "The create flow is blocked.",
  "suggested_checks": [
    "Check backend error log",
    "Check request schema validation"
  ],
  "test_case_issue_possible": true,
  "system_issue_possible": true
}
```

## 10.6 AI 安全规则

1. AI 不执行测试。
2. AI 不修改被测系统代码。
3. AI 不批准测试用例。
4. AI 不覆盖原始日志。
5. AI 不保存密钥。
6. AI 输出必须可追溯。
7. AI 失败不得导致测试执行失败。

## 11. 代码质量扫描规格

## 11.1 Ruff 扫描

命令模板：

```bash
uv run ruff check .
```

保存：

1. command。
2. stdout。
3. stderr。
4. exit_code。
5. issue_count。
6. started_at。
7. finished_at。

## 11.2 pytest 扫描

命令模板：

```bash
uv run pytest
```

覆盖率命令：

```bash
uv run pytest --cov=app --cov-report=term-missing
```

## 11.3 执行限制

1. 只能扫描配置允许的 target_path。
2. 不允许执行任意用户输入命令。
3. 命令参数必须白名单化。
4. 扫描结果不能包含敏感环境变量。

## 12. 前端页面规格

## 12.1 页面列表

1. Dashboard。
2. Project List。
3. Project Detail。
4. Environment Management。
5. API Spec Import。
6. Endpoint List。
7. Test Case List。
8. Test Case Editor。
9. Test Suite List。
10. Test Suite Detail。
11. Test Run List。
12. Test Run Detail。
13. Quality Dashboard。
14. Code Scan。
15. AI Records。
16. Test Pack Management。
17. Reports。

## 12.2 前端约束

1. API 类型必须统一定义。
2. 页面组件不得过长。
3. 图表数据转换抽到 hooks 或 utils。
4. 请求错误必须展示可读提示。
5. 表单必须有校验。
6. 不允许把核心测试结果写死在前端。
7. mock 数据只能用于开发模式。
8. 空数据状态必须可显示。
9. 加载状态必须可显示。
10. 错误状态必须可显示。

## 13. Docker Compose 规格

MVP 服务：

```text
postgres
redis
quality-backend
quality-frontend
```

可选服务：

```text
demo-sut
research-analysis-backend
research-analysis-frontend
```

环境变量示例：

```text
DATABASE_URL=postgresql://quality:quality@postgres:5432/quality_db
REDIS_URL=redis://redis:6379/0
APP_ENV=dev
AI_PROVIDER=mock
AI_API_KEY=
TEST_REQUEST_TIMEOUT_SECONDS=30
MAX_RESPONSE_BODY_SIZE=200000
ALLOWED_TEST_TARGETS=http://localhost:8000,http://localhost:8080,http://demo-sut:9000
```

## 14. uv 命令规范

初始化：

```bash
uv init backend
```

添加依赖：

```bash
uv add fastapi uvicorn sqlalchemy alembic pydantic pydantic-settings httpx pytest pytest-cov ruff psycopg2-binary
```

运行：

```bash
uv run uvicorn app.main:app --reload
```

测试：

```bash
uv run pytest
```

覆盖率：

```bash
uv run pytest --cov=app --cov-report=term-missing
```

检查：

```bash
uv run ruff check .
```

格式化：

```bash
uv run ruff format .
```

## 15. 安全规格

1. 不执行用户上传代码。
2. 不执行自由 shell 命令。
3. 测试目标地址必须在允许列表中。
4. 请求必须设置 timeout。
5. 响应体必须限制长度。
6. Token、Cookie、Authorization 必须脱敏。
7. fixture 文件必须限制类型和大小。
8. 不允许上传路径穿越文件。
9. 不允许在日志中打印 .env。
10. 不允许将 API Key 提交到仓库。
11. AI 输入前应过滤敏感字段。
12. AI 输出不得自动生效。

## 16. 测试规格

## 16.1 后端测试

必须覆盖：

1. Project CRUD。
2. Environment CRUD。
3. OpenAPI 解析。
4. TestCase 创建。
5. TestSuite 执行顺序。
6. 变量替换。
7. 断言引擎。
8. HTTP runner 成功场景。
9. HTTP runner 失败场景。
10. HTTP runner 超时场景。
11. AI 输出解析。
12. TestPack 导入。
13. 质量指标计算。
14. 代码扫描命令白名单。

## 16.2 前端测试

MVP 至少覆盖：

1. 项目列表渲染。
2. 测试用例表单。
3. 断言编辑组件。
4. 测试结果详情页面。
5. 空状态。
6. 错误状态。

## 17. 里程碑

## 17.1 M1：基础框架

交付：

1. 后端项目初始化。
2. 前端项目初始化。
3. PostgreSQL 接入。
4. 基础配置。
5. ruff 与 pytest 配置。
6. 健康检查 API。

## 17.2 M2：项目与接口资产

交付：

1. Project。
2. Environment。
3. ApiSpec。
4. Endpoint。
5. OpenAPI 导入。

## 17.3 M3：测试资产

交付：

1. TestCase。
2. TestStep。
3. TestSuite。
4. Fixture。
5. 用例编辑页面。
6. 套件管理页面。

## 17.4 M4：测试执行闭环

交付：

1. HTTP runner。
2. Assertion engine。
3. Variable engine。
4. TestRun。
5. TestResult。
6. 测试结果页面。

## 17.5 M5：质量分析

交付：

1. 质量指标计算。
2. 质量看板。
3. Ruff 扫描。
4. pytest 扫描。
5. 测试报告。

## 17.6 M6：Test Pack

交付：

1. TestPack loader。
2. TestPack validator。
3. TestPack importer。
4. research_analysis testpack。
5. demo_sut testpack。

## 17.7 M7：AI 辅助

交付：

1. mock AI provider。
2. 用例生成。
3. 失败摘要。
4. AI record。
5. 审核流程。

## 18. Definition of Done

一个开发任务完成必须满足：

1. 功能可运行。
2. API 有 schema。
3. 错误处理明确。
4. 数据库模型合理。
5. 核心逻辑有测试。
6. ruff 通过。
7. pytest 通过。
8. 前端无明显运行错误。
9. 不包含密钥。
10. 没有科研分析系统核心硬编码。
