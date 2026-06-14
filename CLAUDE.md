# AGENTS.md：AI Coding Agent 开发规范

## 1. 项目目标

本项目是“软件项目质量分析与智能测试平台”。

平台用于管理多个被测系统的测试资产，执行接口自动化测试，分析测试结果，扫描代码质量，并提供 AI 辅助测试设计能力。

当前已有的科研分析系统可以作为第一个被测系统，但平台不能被实现成科研分析系统专用工具。

## 2. 最高优先级规则

### 2.1 禁止业务硬编码

禁止在平台核心代码中硬编码科研分析系统的业务概念。

禁止在核心 model、schema、service、runner、analyzer 中出现以下字段作为固定字段：

1. dataset_id。
2. model_name。
3. training_task_id。
4. prediction_id。
5. experiment_id。
6. ai_analysis_id。
7. classification_task。
8. regression_task。

如果这些字段需要使用，只能放在：

1. testpack。
2. fixture。
3. request_body。
4. assertion。
5. extractor。
6. variable context。
7. response snapshot。
8. tags。

### 2.2 平台核心必须通用

核心代码必须围绕以下通用概念开发：

1. Project。
2. Environment。
3. ApiSpec。
4. Endpoint。
5. TestCase。
6. TestStep。
7. TestSuite。
8. TestRun。
9. TestResult。
10. Fixture。
11. Assertion。
12. Variable。
13. TestPack。
14. QualityMetric。
15. CodeScan。
16. AiRecord。

### 2.3 Test Pack 承载业务差异

所有业务系统专用测试资产必须放入 Test Pack。

示例：

```text
testpacks/research_analysis/
testpacks/demo_sut/
```

Test Pack 可以包含业务路径、业务请求体、业务断言、业务 fixture，但不能修改平台核心表结构。

## 3. Agent 工作流程

每次执行任务前必须：

1. 阅读 docs/PRD.md。
2. 阅读 docs/SPEC.md。
3. 阅读 AGENTS.md。
4. 确认任务属于哪个模块。
5. 给出简短实现计划。
6. 修改最小必要范围。
7. 完成后运行测试和检查。

默认命令：

```bash
uv run ruff check .
uv run pytest
```

如果涉及格式化：

```bash
uv run ruff format .
```

如果涉及后端启动：

```bash
uv run uvicorn app.main:app --reload
```

## 4. 技术栈约束

## 4.1 后端

必须使用：

1. Python。
2. uv。
3. FastAPI。
4. Pydantic。
5. SQLAlchemy 或 SQLModel。
6. PostgreSQL。
7. pytest。
8. Ruff。
9. httpx。

禁止：

1. 混用 Poetry。
2. 混用 Pipenv。
3. 混用 Conda 管理项目依赖。
4. 在业务代码中使用 print。
5. 在 route 中堆复杂业务逻辑。
6. 为简单功能引入大型框架。

## 4.2 前端

必须使用：

1. React。
2. TypeScript。
3. Vite。
4. 组件化开发。
5. 统一 API client。
6. 统一类型定义。
7. 统一错误处理。

禁止：

1. 大量使用 any。
2. 页面组件中写死测试结果。
3. 页面组件中堆复杂数据转换。
4. 跳过表单校验。
5. 忽略 loading、empty、error 状态。

## 5. 后端架构规范

后端必须遵循：

```text
api routes -> schemas -> services -> models/db
                                  -> runners
                                  -> analyzers
                                  -> ai
                                  -> testpacks
```

## 5.1 route 层

职责：

1. 接收请求。
2. 调用 schema 校验参数。
3. 调用 service。
4. 返回响应。

不得：

1. 直接写 SQL。
2. 直接执行测试。
3. 直接调用 AI provider。
4. 直接执行 shell 命令。
5. 写复杂业务逻辑。

## 5.2 service 层

职责：

1. 业务规则。
2. 数据库事务。
3. 调用 runner、analyzer、ai、testpack 模块。
4. 返回结构化结果。

## 5.3 runner 层

职责：

1. 构建请求。
2. 执行 HTTP 请求。
3. 执行断言。
4. 提取变量。
5. 生成测试结果。

不得：

1. 执行任意 Python 代码。
2. 执行任意 shell 命令。
3. 访问非白名单目标。
4. 保存完整敏感信息。

## 5.4 ai 层

职责：

1. 构造 prompt。
2. 调用 AI provider。
3. 校验 AI 输出。
4. 保存 AI record。
5. 返回候选内容。

不得：

1. 直接批准测试用例。
2. 直接执行测试。
3. 直接修改被测系统代码。
4. 覆盖原始失败日志。
5. 生成未校验内容直接入库为正式数据。

## 5.5 testpack 层

职责：

1. 加载测试包。
2. 校验测试包格式。
3. 导入测试套件。
4. 导入测试用例。
5. 导入 fixture。
6. 绑定到 Project。

不得：

1. 修改核心数据库结构。
2. 引入业务专用 ORM。
3. 绕过 service 直接写库。
4. 在核心代码中注册业务 if/else。

错误示例：

```python
if project.project_type == "research_analysis":
    run_training_test()
```

正确方式：

```python
testpack_service.apply(project_id, testpack_name="research_analysis")
```

## 6. 安全规范

必须遵守：

1. 不执行用户上传代码。
2. 不执行自由 shell 命令。
3. 不把 API Key、Token、Cookie 写入日志。
4. 不提交 .env。
5. 不提交真实密钥。
6. 不访问非白名单测试目标。
7. 不保存超大响应体。
8. 不允许路径穿越。
9. 不允许无限超时。
10. 不允许 AI 输出自动生效。

敏感字段脱敏规则：

1. Authorization 只保留前 8 位和后 4 位。
2. Cookie 默认完全隐藏。
3. api_key 默认完全隐藏。
4. password 默认完全隐藏。
5. token 默认完全隐藏。

## 7. 测试执行规范

## 7.1 HTTP Runner 必须支持

1. GET。
2. POST。
3. PUT。
4. PATCH。
5. DELETE。
6. headers。
7. query params。
8. JSON body。
9. form data。
10. multipart file。
11. timeout。
12. variable substitution。
13. extractors。
14. assertions。

## 7.2 HTTP Runner 必须处理

1. 成功响应。
2. 4xx 响应。
3. 5xx 响应。
4. 请求超时。
5. 连接失败。
6. JSON 解析失败。
7. 断言失败。
8. 变量缺失。
9. fixture 文件缺失。
10. 非白名单目标。

所有异常都必须转为结构化 TestResult，不得导致进程崩溃。

## 7.3 断言引擎必须支持

1. status_code。
2. response_time。
3. json_path_exists。
4. json_path_value。
5. json_path_type。
6. body_contains。
7. json_array_length。
8. header_exists。
9. header_value。
10. regex。

新增断言类型必须新增测试。

## 8. AI 规范

## 8.1 AI 用例生成

AI 生成用例必须：

1. 基于 Endpoint。
2. 基于 request_schema。
3. 基于 response_schema。
4. 输出 JSON。
5. 通过 schema 校验。
6. 创建为 pending_review。
7. 标记 source=ai_generated。
8. 保存 AiRecord。

禁止：

1. 直接创建 approved 用例。
2. 直接加入正式测试套件。
3. 直接执行。
4. 输出不可追溯文本后丢弃上下文。

## 8.2 AI 失败摘要

AI 失败摘要必须：

1. 保留原始失败信息。
2. 只作为辅助说明。
3. 关联 TestResult。
4. 保存输入上下文。
5. 保存输出内容。

不得：

1. 覆盖 error_message。
2. 删除 response_body。
3. 将推测当作事实。
4. 自动关闭缺陷或失败项。

## 8.3 Mock AI

所有 AI 功能必须支持 mock provider。

测试环境默认使用：

```text
AI_PROVIDER=mock
```

单元测试不得依赖真实外部 AI API。

## 9. 代码风格规范

## 9.1 Python

1. 所有函数必须有类型注解。
2. 公共函数应有简短 docstring。
3. 复杂函数必须拆分。
4. 单函数尽量不超过 60 行。
5. 不使用隐式全局状态。
6. 不使用 print。
7. 不静默吞异常。
8. Pydantic schema 与 ORM model 分离。
9. 配置从 pydantic-settings 读取。
10. 日志使用统一 logger。

## 9.2 TypeScript

1. API 响应类型必须定义。
2. 组件 props 必须定义类型。
3. 避免 any。
4. 复杂表单独立为组件。
5. 图表数据转换放入 utils 或 hooks。
6. API 错误统一处理。
7. 页面必须处理 loading。
8. 页面必须处理 empty。
9. 页面必须处理 error。
10. 不在页面中硬编码业务测试数据。

## 10. 数据库规范

1. 表名使用复数或统一命名风格。
2. 主键使用 id。
3. 时间字段使用 created_at、updated_at。
4. 外键关系明确。
5. JSON 字段只用于弹性结构。
6. 不滥用 JSON 替代关系建模。
7. 响应体保存必须截断。
8. 敏感配置必须加密或脱敏。
9. 删除操作优先考虑软删除，MVP 可先硬删除但需明确。
10. migration 文件不得随意重写历史。

## 11. Test Pack 规范

## 11.1 允许内容

Test Pack 可以包含：

1. metadata.yaml。
2. suite yaml。
3. case yaml。
4. fixture 文件。
5. README。
6. 变量模板。

## 11.2 禁止内容

Test Pack 不允许包含：

1. 任意 Python 执行脚本。
2. shell 脚本。
3. 私钥。
4. 真实 Token。
5. 真实敏感数据。
6. 会修改平台核心 schema 的代码。

## 11.3 research_analysis Test Pack 规则

允许包含：

1. 数据集上传测试用例。
2. 模型训练测试用例。
3. 预测测试用例。
4. AI 分析测试用例。
5. CSV fixture。
6. 业务标签。

禁止：

1. 修改核心模型。
2. 在 runner 中写 training 特殊逻辑。
3. 在 analyzer 中写 research_analysis 特殊统计。
4. 在项目表中添加 dataset_id 等字段。

## 12. Git 与提交规范

分支命名：

```text
feature/project-management
feature/http-runner
feature/testpack-loader
fix/assertion-jsonpath
test/runner-timeout
docs/update-spec
```

提交格式：

```text
feat: add project management APIs
feat: implement http runner
fix: mask authorization header in logs
test: add assertion engine tests
docs: update AGENTS rules
refactor: split test run service
```

提交前必须运行：

```bash
uv run ruff check .
uv run pytest
```

如果改动前端，还需运行：

```bash
npm run lint
npm run build
```

具体命令以 frontend/package.json 为准。

## 13. Agent 任务模板

使用 Codex 或 Claude Code 时，建议按以下格式发任务：

```text
任务：实现 TestCase 管理 API

必须阅读：
- docs/PRD.md
- docs/SPEC.md
- AGENTS.md

上下文：
- 后端使用 FastAPI + uv
- 数据库使用 PostgreSQL
- TestCase 是通用模型
- 不允许加入科研分析系统专用字段

目标：
- 实现 TestCase ORM model
- 实现 Pydantic schemas
- 实现 service
- 实现 CRUD routes
- 支持按 project_id、status、source、case_type 筛选
- AI 生成用例默认 pending_review

验收：
- uv run ruff check . 通过
- uv run pytest 通过
- 新增单元测试
- 不修改无关模块
- 不引入无关依赖

禁止：
- 不要添加 dataset_id、model_name、training_task_id 等业务字段
- 不要把 mock 数据写死在 API
- 不要跳过测试
```

## 14. 推荐任务拆分

## 14.1 任务 1：项目骨架

目标：

1. 初始化后端。
2. 初始化前端。
3. 配置 uv。
4. 配置 ruff。
5. 配置 pytest。
6. 配置基础环境变量。
7. 实现 health check。

验收：

1. 后端可启动。
2. 前端可启动。
3. ruff 通过。
4. pytest 通过。

## 14.2 任务 2：Project 与 Environment

目标：

1. Project model。
2. Environment model。
3. CRUD API。
4. 前端项目列表。
5. 前端环境配置。

验收：

1. 能创建项目。
2. 能配置 base_url。
3. 能配置认证方式。
4. 不出现业务专用字段。

## 14.3 任务 3：OpenAPI 导入

目标：

1. ApiSpec model。
2. Endpoint model。
3. OpenAPI JSON/YAML 解析。
4. Endpoint 列表页面。

验收：

1. 能导入接口文档。
2. 能展示 method、path、summary、tags。
3. 解析失败有明确错误。

## 14.4 任务 4：TestCase 与 TestSuite

目标：

1. TestCase model。
2. TestStep model。
3. TestSuite model。
4. CRUD API。
5. 用例编辑页面。
6. 套件管理页面。

验收：

1. 能创建多步骤用例。
2. 能配置断言。
3. 能配置变量提取。
4. 能把用例加入套件。

## 14.5 任务 5：HTTP Runner

目标：

1. 请求构造。
2. 变量替换。
3. HTTP 请求。
4. 响应记录。
5. 断言执行。
6. 变量提取。
7. 结果保存。

验收：

1. 成功场景通过。
2. 断言失败场景可记录。
3. 超时场景可记录。
4. 连接失败场景可记录。
5. 敏感信息被脱敏。

## 14.6 任务 6：质量看板

目标：

1. 通过率。
2. 失败率。
3. 接口覆盖率。
4. 响应时间统计。
5. 失败接口排行。
6. 前端图表。

验收：

1. 空数据不崩溃。
2. 有测试结果时能展示指标。
3. 图表数据来自真实后端 API。

## 14.7 任务 7：Code Scan

目标：

1. Ruff 扫描。
2. pytest 扫描。
3. 结果保存。
4. 前端展示。

验收：

1. 命令白名单。
2. stdout/stderr 保存。
3. 扫描失败不会导致平台崩溃。
4. 不暴露敏感环境变量。

## 14.8 任务 8：Test Pack

目标：

1. TestPack metadata 解析。
2. suite yaml 解析。
3. case yaml 解析。
4. fixture 导入。
5. 应用到 Project。

验收：

1. 能导入 research_analysis testpack。
2. 能创建测试套件和用例。
3. 不修改核心模型。
4. 不硬编码业务逻辑。

## 14.9 任务 9：AI 辅助

目标：

1. mock AI client。
2. 用例生成。
3. 失败摘要。
4. AiRecord。
5. 审核流程。

验收：

1. AI 用例 pending_review。
2. 输出 schema 校验。
3. AI 失败不影响主流程。
4. 单元测试使用 mock。

## 15. 禁止行为清单

Agent 不得：

1. 把平台做成科研分析系统专用测试后台。
2. 在核心表中添加业务字段。
3. 在 runner 中写业务系统 if/else。
4. 伪造测试通过率。
5. 用前端 mock 代替后端真实逻辑。
6. 跳过测试。
7. 删除已有测试。
8. 引入无关重型依赖。
9. 提交密钥。
10. 读取或输出真实隐私数据。
11. 执行用户上传代码。
12. 生成不可追溯 AI 结论。
13. 把 AI 推测当作事实。
14. 修改与任务无关的大量文件。
15. 重写项目结构而不说明原因。

## 16. Definition of Done

每个任务完成必须满足：

1. 功能符合 PRD。
2. 实现符合 SPEC。
3. 没有业务硬编码。
4. 代码有类型注解。
5. 错误处理明确。
6. 核心逻辑有测试。
7. ruff 通过。
8. pytest 通过。
9. 前端页面可运行。
10. 无密钥泄露。
11. 文档同步更新。
12. 变更范围可解释。

## 17. CLAUDE.md 建议内容

如果使用 Claude Code，可在项目根目录创建 CLAUDE.md，内容保持简短，并引用 AGENTS.md：

```text
# CLAUDE.md

Before modifying this repository, read:

1. docs/PRD.md
2. docs/SPEC.md
3. AGENTS.md

This project is a generic software quality analysis and intelligent testing platform.

The existing research analysis system is only one SUT. Do not hardcode research-analysis-specific concepts into core models, services, runners, or analyzers.

Use uv for Python dependency and command execution.

Required checks before completion:

uv run ruff check .
uv run pytest

Follow all rules in AGENTS.md.
```

## 18. Codex 使用建议

如果使用 Codex，应保持 AGENTS.md 在仓库根目录。

每次任务应提供：

1. 当前目标。
2. 允许修改范围。
3. 禁止修改范围。
4. 验收命令。
5. 禁止业务硬编码提醒。
6. 是否允许新增依赖。
7. 是否需要更新文档。

推荐提示词开头：

```text
请先阅读 AGENTS.md、docs/PRD.md、docs/SPEC.md。
本任务只实现指定模块。
不要修改无关文件。
不要把科研分析系统业务字段写入核心模型。
完成后运行 uv run ruff check . 和 uv run pytest。
```

# Git 版本控制规范补充

## 1. 强制要求

完成任何开发任务、修复任务、重构任务、文档更新任务后，必须进行 Git 版本控制。

除非用户明确要求不提交，否则每个完整任务结束后都必须：

1. 查看当前变更。
2. 运行必要检查。
3. 更新 docs/WORKLOG.md。
4. 暂存相关文件。
5. 使用中文 commit message 提交。
6. 在最终回复中说明提交哈希和提交内容。

## 2. 提交前必须执行的命令

每次提交前必须执行：

```bash
git status
```

如果修改了后端代码，必须执行：

```bash
uv run ruff check .
uv run pytest
```

如果修改了前端代码，必须执行：

```bash
npm run lint
npm run build
```

如果只是修改文档，可以不运行代码测试，但必须在 `docs/WORKLOG.md` 中说明：

```text
本次仅修改文档，未运行后端/前端测试。
```

## 3. Git 提交流程

标准流程如下：

```bash
git status
git diff
uv run ruff check .
uv run pytest
git add <相关文件>
git commit -m "类型：中文描述"
git status
```

如果涉及前端：

```bash
npm run lint
npm run build
```

如果项目尚未初始化 Git 仓库，应先执行：

```bash
git init
git status
```

然后进行首次提交。

## 4. 中文 commit message 规范

提交信息必须使用中文描述主要变化。格式如下：

```text
类型：简要说明
```

推荐类型：

```text
初始化：用于项目初始化
新增：用于新增功能
修复：用于缺陷修复
调整：用于功能调整
重构：用于代码结构优化
文档：用于文档更新
测试：用于测试相关变更
配置：用于工程配置变更
安全：用于安全相关变更
```

示例：

```bash
git commit -m "初始化：创建质量测试平台后端项目骨架"
git commit -m "新增：实现项目管理接口"
git commit -m "新增：实现测试用例管理模块"
git commit -m "修复：处理 HTTP Runner 请求超时异常"
git commit -m "调整：优化测试套件执行顺序逻辑"
git commit -m "重构：拆分断言引擎和变量替换逻辑"
git commit -m "文档：更新 PRD、SPEC 和 Agent 开发规范"
git commit -m "测试：补充断言引擎单元测试"
git commit -m "配置：增加 Ruff 和 pytest 配置"
```

## 5. 提交粒度

一个 commit 应对应一个清晰任务。

允许：

1. 一个功能模块一个 commit。
2. 一个 bug 修复一个 commit。
3. 一次文档更新一个 commit。
4. 一次配置调整一个 commit。

不推荐：

1. 多个无关功能放进同一个 commit。
2. 文档、后端、前端大量无关修改混在一起。
3. 未完成代码直接提交到主分支。
4. 用“更新”“修改”“fix”等模糊提交信息。

错误示例：

```bash
git commit -m "更新"
git commit -m "修改代码"
git commit -m "fix"
git commit -m "测试一下"
```

正确示例：

```bash
git commit -m "新增：实现 Environment 测试环境管理接口"
git commit -m "修复：避免变量缺失时被替换为空字符串"
git commit -m "文档：增加 WORKLOG 开发记录规范"
```

## 6. 分支规范

每个较大的功能任务应使用独立分支。

分支命名建议使用英文，便于工具识别：

```bash
git checkout -b feature/project-management
git checkout -b feature/http-runner
git checkout -b feature/testpack-loader
git checkout -b fix/variable-missing-error
git checkout -b docs/worklog
```

如果任务较小，可以在当前开发分支完成，但仍然必须保持 commit 信息清晰。

## 7. WORKLOG 与 Git 的关系

`docs/WORKLOG.md` 必须记录任务级变化，Git commit 记录代码级变化。

每次 commit 前，必须确认 `docs/WORKLOG.md` 已更新。

`docs/WORKLOG.md` 至少记录：

1. 任务名称。
2. 完成内容。
3. 修改文件。
4. 影响模块。
5. 测试结果。
6. 遗留问题。
7. 关联 commit 哈希。

如果提交前尚不知道 commit 哈希，可以先写：

```text
关联提交：提交后补充
```

提交完成后，再补充 commit 哈希，并进行一个文档补充提交；或者在最终回复中说明 commit 哈希。推荐第一种方式用于正式开发，第二种方式用于快速迭代。

## 8. Agent 最终回复要求

Agent 完成任务后的最终回复必须包含：

1. 完成了什么。
2. 修改了哪些主要文件。
3. 执行了哪些检查。
4. Git commit 信息。
5. 当前是否还有未提交变更。
6. 遗留问题。

示例：

```text
已完成 Project 管理模块。

主要修改：
- backend/app/models/project.py
- backend/app/schemas/project.py
- backend/app/services/project_service.py
- backend/app/api/routes_projects.py
- docs/WORKLOG.md

检查结果：
- uv run ruff check .：通过
- uv run pytest：通过

Git 提交：
- 提交信息：新增：实现 Project 项目管理模块
- 提交哈希：abc1234

当前工作区：
- 无未提交变更
```

## 9. 禁止行为

Agent 不得：

1. 完成代码修改后不提交。
2. 使用英文或模糊 commit message 代替中文说明。
3. 在未运行必要检查的情况下声称测试通过。
4. 将密钥、`.env`、临时文件、缓存文件提交到 Git。
5. 把无关改动混入同一次提交。
6. 用 `git add .` 盲目提交所有文件，除非已确认所有变更都属于当前任务。
7. 执行 `git push --force`。
8. 执行破坏性 Git 操作，例如 `git reset --hard`、`git clean -fd`，除非用户明确要求。
9. 修改 Git 历史，除非用户明确要求。

## 10. 推荐 .gitignore

项目根目录应包含 `.gitignore`，至少包括：

```gitignore
# Python
__pycache__/
*.py[cod]
.pytest_cache/
.ruff_cache/
.coverage
htmlcov/
.venv/
dist/
build/

# Node
node_modules/
npm-debug.log*
yarn-debug.log*
pnpm-debug.log*
.vite/
frontend/dist/

# Env
.env
.env.*
!.env.example

# IDE
.vscode/
.idea/

# OS
.DS_Store
Thumbs.db

# Logs
*.log
logs/

# Uploaded files / generated reports
uploads/
reports/generated/
tmp/
```
