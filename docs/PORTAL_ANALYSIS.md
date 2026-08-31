# 门户可视化测试分析

## 1. 访问范围与结论

2026-08-31 对管理门户和应用工作区进行了只读可达性与公开前端资源分析。两个地址均返回
HTTP 200。当前会话没有可用的交互式浏览器服务，因此未提交登录表单，也未执行创建、上线、
授权、删除、启动或回收操作。

管理门户是 Vue/Pinia 应用，负责应用目录、应用发布、资源池、会话池和环境变量管理。应用门户
是 Vue/Arco 工作区，负责展示可用应用、启动桌面应用和维护用户会话。两者共享同一门户 Cookie
会话，但不是同一个前端应用。

## 2. 已观察到的页面与接口边界

以下路径来自公开静态脚本和仓库内既有自动化客户端，属于内部实现接口，不应视为稳定开放 API。

### 2.1 管理门户

页面入口包括：

- 应用列表：`/sysadmin/#/main/tab`、`/appstore_manager/AppList`
- 会话资源池：`/appstore_manager/SessionPool`
- 应用环境变量：`/appform/env/appenvvar`、`/appform/env/setvariable`
- 应用发布/主机资源：`/appform/apprelease/loadServerPage`

只读接口重点包括：

```text
GET  /sysadmin/login/info
GET  /sysadmin/appInfoMgt/v1/getAppInfo?appType=desktop
GET  /sysadmin/desktopResource/v1/getDesktopResourceList
GET  /appform/apprelease/serverStructure
GET  /appform/env/queryenvvar
```

旧脚本还记录了应用定义校验、发布状态、资源池更新和环境变量新增接口。这些接口涉及写操作，
必须由明确授权的执行动作触发，不能放在页面加载或预检中。

管理门户登录前端会先初始化 Cookie，密码使用 RSA/PKCS#1 v1.5 加密，并要求浏览器来源头。
平台适配器不能把明文密码写入配置、日志或 TestResult；认证信息应绑定项目 Environment 的
密钥引用。

### 2.2 应用门户

仓库中的 `session_scripts` 已验证以下 API 链路：

```text
POST /appform/j_spring_security_check       登录
GET  /appform/appstore/app-info/v1/user/queryBaseInfoByPk
GET  /appform/existstarting                  启动状态
GET  /appform/workspace/getAppList           应用列表
POST /appform/appstore/app-info/v1/user/findChooseBaseList
POST /appform/mydesktop/graphicList          当前图形会话
GET  /appform/mydesktop/checkHasRunJobByDesktopIds
POST /appform/startApp                       启动应用
GET  /appform/application/destroySession     回收会话
```

可视化测试的关键关联键是 `desktopId`：启动响应必须返回它，随后在 `graphicList` 中确认出现，
使用期间记录应用和会话状态，回收后确认它连续多次从列表消失。`idleTime`、
`idleCpuThreshold` 是门户的会话回收策略，远程节点日志/进程只作为辅助证据，门户状态是主信号。

## 3. 平台功能如何调整

### 3.1 项目、环境和集成

集成目录是全局能力清单，`IntegrationConfig` 是项目资产。一个项目可以绑定多套配置，例如：

```text
项目：产品 A
├── Environment: test
├── Environment: staging
├── appmanager / validate
├── appmanager / preflight
├── session_scripts / preflight
└── session_scripts / validate
```

环境负责 `base_url`、超时、代理和密钥引用；集成基本配置负责脚本专用的 INI、`.env`、YAML、
TOML 参数；CSV 模板只保存动作的批量行数据和版本。三者分离后，测试数据可以跨环境复用，
但不会把账号密码复制到 CSV 或测试用例中。

### 3.2 表格模板与 CSV

平台应把 CSV 看作可导入/导出的交换格式，而不是运行时唯一数据源：

1. 数据库保存行级模板和版本，字段包含 `project_id`、`integration_id`、`action_id`、
   `template_version`、`review_status` 和 `rows`。
2. 前端使用表格提供增删改查、复制行、批量粘贴、必填校验和整数/日期校验。
3. 导出统一使用 UTF-8（建议带 BOM 以兼容 Windows Excel），固定列顺序来自集成清单。
4. 导入 CSV 先解析为草稿，展示差异和校验错误，审核通过后才替换版本。
5. AI 生成的“lqp1 到 lqb20 用户”等内容只能创建 `pending_review` 草稿，不能直接执行。

当前仓库已实现项目内表格编辑、行增删改查和复制、模板版本、审核状态、UTF-8 with BOM CSV
导出及受控的 AI 批量草稿。AI 仅支持显式编号范围并保存为 `pending_review`；缺失的部门、密码
等字段必须由操作人员用真实业务值或 `secret://` 引用补充。CSV 导入差异预览和列映射仍待实现。

## 4. 可视化测试执行模型

可视化测试不能塞入 HTTP Runner。建议增加固定动作的 Browser/Portal Worker：

```text
TestSuite
  -> VisualActionPlan
  -> Portal Adapter
  -> 隔离 Worker（Playwright/Selenium + 固定动作）
  -> desktopId/session timeline
  -> TestResult + Artifact
```

第一阶段动作：打开门户、登录、按 `appId` 启动、等待会话出现、读取状态、等待空闲策略、请求
回收、确认会话消失。每个动作必须有超时、重试上限和取消标志；截图、DOM 摘要和脱敏网络事件
写入 Artifact，密码、Cookie、AuthToken 和完整响应不得保存。

适配器通过版本化 contract 解析响应，不在核心代码中硬编码门户业务字段：

- `endpoint_contract_version` 记录探测到的接口版本。
- 对 `code/result/data` 等响应包装做兼容解析。
- 执行前进行只读 capability probe，缺失接口时标记 `unsupported`，不盲目写操作。
- 将门户 API 变化记录为适配器告警，并保留原始脱敏摘要供排查。

## 5. 其他平台模块的公司化落地

- 环境：按产品、部署环境和权限范围管理 URL、超时、非敏感变量和密钥引用；当前受控测试环境
  不配置证书或 CA 文件。
- 接口：导入产品 OpenAPI，维护接口覆盖率；门户内部 API 作为受控适配器接口，不伪装成公共 API。
- 套件：拆成发布冒烟、应用启动、长时间使用、空闲回收、异常恢复和回归套件。
- 执行：统一 TestRun 状态，区分平台 HTTP、门户 API 和浏览器视觉执行器。
- 质量：增加启动耗时、会话回收耗时、回收成功率、视觉步骤失败率等通用指标。
- 扫描：持续运行平台自身 Ruff/pytest，并扫描适配器依赖和配置泄露。
- 测试包：按产品存放字段映射、场景模板和断言，不修改核心模型。
- AI：生成模板和测试草稿、总结失败证据；所有输出可追溯并需人工审核。

## 6. 推荐实施顺序

1. 增加 CSV 导入的差异预览、列映射和“审核后替换版本”流程。
2. 增加 Environment 密钥引用解析与门户只读 capability probe。
3. 实现 `session_scripts` 的固定入口适配器，先只做预检和会话查询。
4. 实现启动-使用-回收的 Browser/Portal Worker，并统一 Artifact/TestResult。
5. 接入 CI 定时冒烟和发布门禁，再扩展 appmanager/user manager 的写操作。
6. 最后接入 AI 批量生成的自然语言 schema、失败摘要和变更影响分析。
