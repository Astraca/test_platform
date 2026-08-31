# 内部平台应用管理 API 文档

本文档基于 2026-08-10 在管理后台实际操作“添加应用、上线、分发”时捕获的请求整理。文中的 `172.28.xxx.xxx` 是脱敏占位地址，运行前必须替换为实际门户地址。

> 注意：这些接口是管理后台使用的内部接口，并非已发布的稳定开放 API。平台升级后，路径、字段或认证方式可能变化。文档中的“必传”表示前端本次实际发送，不代表服务端接口定义已正式确认。

## 1. 基本信息

| 项目 | 值 |
| --- | --- |
| 管理后台 | `https://172.28.xxx.xxx/sysadmin/` |
| AppForm API 前缀 | `https://172.28.xxx.xxx/appform` |
| Sysadmin API 前缀 | `https://172.28.xxx.xxx/sysadmin` |
| 数据格式 | JSON 或 `application/x-www-form-urlencoded` |
| 认证方式 | 登录后通过同一 Cookie 会话访问 |
| TLS | 当前证书由内部 CA `appform-ca` 签发 |

自动化程序应使用 Cookie 容器，并在登录及后续请求之间复用同一个 HTTP Session。生产任务建议把内部 CA 加入系统信任，不要长期使用“跳过证书校验”。

当前网关还要求管理请求带浏览器来源头，否则登录接口可能直接返回 HTTP 403。以下 `xxx` 必须替换为实际地址：

```http
Origin: https://172.28.xxx.xxx
Referer: https://172.28.xxx.xxx/sysadmin/
X-Requested-With: XMLHttpRequest
```

## 2. 完整调用顺序

```text
GET  /sysadmin/                                      初始化 Cookie
POST /appform/ajaxlogin                              登录
GET  /sysadmin/appInfoMgt/v1/getAppInfo              查询资源规格
GET  /sysadmin/desktopResource/v1/getDesktopResourceList  查询会话复用资源池（含回收策略）
POST /sysadmin/desktopResource/v1/modifyDesktopResource    修改会话复用资源池（含回收策略）
GET  /appform/apprelease/serverStructure             查询可用节点
POST /appform/appstore/app-info/v1/manager/checkAppInfo
POST /appform/appstore/app-info/v1/manager/createBaseInfo
POST /appform/appstore/app-info/v1/manager/updateBaseInfo
POST /sysadmin/permissions/authorize
POST /appform/appstore/app-info/v1/manager/updateBaseInfo (下线时 appStatus=offline)
DELETE /appform/appstore/app-info/v1/manager/deleteBaseInfo (删除前必须先下线)
GET  /appform/env/queryenvvar                     查询应用环境变量（可选）
POST /appform/env/add                             新增应用环境变量（可选）
```

应用创建后初始状态为 `offline`，必须调用 `updateBaseInfo` 上线，然后才能按部门分发。

## 3. 登录

### 3.1 初始化会话

```http
GET /sysadmin/ HTTP/1.1
Host: 172.28.xxx.xxx
```

客户端必须保存服务端设置的全部 Cookie。

### 3.2 登录接口

```http
POST /appform/ajaxlogin
Content-Type: application/x-www-form-urlencoded;charset=UTF-8
```

请求字段：

| 字段 | 类型 | 本次值 | 说明 |
| --- | --- | --- | --- |
| `username` | string | `<用户名>` | 管理员账号 |
| `password` | string | `<RSA密文>` | RSA/PKCS#1 v1.5 加密后再 Base64 编码，不是明文 |
| `desktop` | string | `0` | 固定值 |
| `from` | string | `sysadmin` | 登录来源 |
| `local` | string | `0` | 本地登录标志 |
| `locale` | string | `zh_CN` | 语言，可改为 `en_US` |

表单示例：

```text
username=<USERNAME>&password=<RSA_BASE64>&desktop=0&from=sysadmin&local=0&locale=zh_CN
```

前端当前使用 2048 位 RSA 公钥和 PKCS#1 v1.5 padding。公钥 Base64 内容为：

```text
MIIBIjANBgkqhkiG9w0BAQEFAAOCAQ8AMIIBCgKCAQEAhyGbxiGnZ4wxYFq6m7KFp5SHOf/5io9nZanE2XkRLbSqfO+JjXO1KxXwI/eNYOYkt3nCW9iscJCsBOL+0VgN9k5PEk+HOa4RNGfjM2fBF1Z9piDf9g1IRiKBsIPxcH+W1Jt9da3nCtdMh92JB3kwyq6wDbA2fwI45som+cqiCr3PCmbA//mDGGnl8SSJqsr7doyyzRWkjdzew8xk/1RfoSCY92OvT+t3YkAdPeuFAFhivzG49VJhEWfl/ZKAVVf8L/UVOI4T64pitlnATpcxldJRbyWAXOwtz+e9q4UwA2L5E/TkPQccCsSLTl4fSIG1ecJBGpb5YSy47yROcYVHeQIDAQAB
```

成功响应示例：

```json
{
  "result": "success",
  "message": null,
  "data": [
    {
      "loginUser": "<USERNAME>",
      "sessionId": "<SESSION_ID>",
      "AuthToken": "<AUTH_TOKEN>",
      "userDep": "1",
      "departmentName": "defaultDep"
    }
  ]
}
```

成功判断：`result == "success"`。不要把密码、`AuthToken`、`sessionId` 或 Cookie 写入日志。

## 4. 查询创建参数

### 4.1 查询默认资源规格

```http
GET /sysadmin/appInfoMgt/v1/getAppInfo?appType=desktop
```

成功判断：`code == 0`。

关键响应字段：

```json
{
  "code": 0,
  "data": {
    "appType": "desktop",
    "resourceComboList": [
      { "id": 1, "name": "2核", "host": "all" },
      { "id": 2, "name": "4核", "host": "all" },
      { "id": 3, "name": "8核", "host": "all" }
    ]
  }
}
```

创建应用时，把选中规格的 `id` 传入 `resourceComboId`。当前环境的对应关系为：

| `resourceComboId` | 规格名称 |
| --- | --- |
| `1` | 2核 |
| `2` | 4核 |
| `3` | 8核 |

资源规格可能随环境配置变化，自动化程序应在每次执行时查询，按名称选择 ID，不应永久写死数字 ID。

同一响应中的 `desktopResourceList` 是 Windows 会话复用使用的资源池列表：

```json
{
  "desktopResourceList": [
    {
      "id": 1,
      "name": "Windows复用会话资源池",
      "os": "windows",
      "host": ["all"],
      "resourceComboId": 1,
      "resourceComboName": "2核",
      "enableSelectResourceCombo": false
    }
  ]
}
```

启用会话复用时，创建请求使用 `desktopResourceId` 选择资源池。资源池内部已经关联节点和资源规格，此时不要再按普通应用的方式依赖 `appHost`、`resourceComboId`。

### 4.1.1 查询会话复用资源池（含回收策略）

工具实际通过独立接口读取资源池完整对象，其中包含会话回收策略等 `getAppInfo` 未提供的字段：

```http
GET /sysadmin/desktopResource/v1/getDesktopResourceList
```

成功判断：`code == 0`，`data` 为资源池数组：

```json
{
  "code": 0,
  "errMsg": null,
  "warnMsg": null,
  "data": [
    {
      "id": 1,
      "name": "Windows复用会话资源池",
      "os": "windows",
      "host": ["all"],
      "resourceComboId": 1,
      "resourceComboName": "2核",
      "enableSelectResourceCombo": false,
      "cpuUsage": 95,
      "cpuUnbindProtected": false,
      "enableLimitMemory": false,
      "idleTime": null,
      "idleCpuThreshold": null,
      "useGpu": false,
      "gpuNums": null,
      "gpuTurbo": false,
      "depId": null,
      "depName": null,
      "uneditable": false,
      "undeletable": false,
      "appIds": null
    }
  ]
}
```

### 4.1.2 修改会话复用资源池回收策略

会话复用（multiapp）应用在 CSV 中配置 `idleTime` / `idleCpuThreshold` 时，工具在 `create` / `all` 流程调用修改接口把策略写回共享资源池。接口需要提交完整资源池对象：

```http
POST /sysadmin/desktopResource/v1/modifyDesktopResource
```

请求负载示例（`idleTime` / `idleCpuThreshold` 为字符串；只覆盖 CSV 显式配置的字段，其余保持资源池当前值）：

```json
{
  "id": 1,
  "name": "Windows复用会话资源池",
  "os": "windows",
  "host": ["all"],
  "resourceComboId": 1,
  "enableSelectResourceCombo": false,
  "cpuUsage": 95,
  "idleTime": "7",
  "idleCpuThreshold": "23",
  "useGpu": false,
  "cpuUnbindProtected": false,
  "enableLimitMemory": false
}
```

成功判断：`code == 0`，`data` 为 `null`。

### 4.2 查询可用节点

```http
GET /appform/apprelease/serverStructure?os=linux&appId=&appCwd=%24%7BHOME%7D&appPath=&appStartOpt=&isSandbox=false
```

查询参数：

| 字段 | 说明 |
| --- | --- |
| `os` | 应用操作系统，本次为 `linux` |
| `appId` | 新建时为空，编辑时可传应用 ID |
| `appCwd` | 工作目录，本次为 `${HOME}`，需 URL 编码 |
| `appPath` | 启动路径；尚未输入时为空 |
| `appStartOpt` | 启动参数；尚未输入时为空 |
| `isSandbox` | 节点查询的“沙箱节点”筛选开关。本工具始终使用 `false` 查询常规应用节点；它不同于创建载荷中的应用漫游 `startType=SANDBOX`。 |

响应示例：

```json
{
  "success": true,
  "data": [
    {
      "name": "Linux节点",
      "type": "all-host",
      "items": [
        {
          "name": "jhmaster",
          "en_name": "jhmaster",
          "type": "host"
        }
      ]
    }
  ]
}
```

把节点项的 `en_name` 作为创建接口的 `appHost`。当前环境抓到的可用 Linux 节点为 `jhmaster`。

2026-08-12 实际环境中，同一响应还会出现节点组 `all-linux-server`。自动化程序只能收集 `type == "host"` 的 `en_name`，不能把节点组或 `all-host` 聚合项当作物理节点。当前物理 Linux 节点为 `rhel8103260`。

查询 Windows 节点时把 `os` 改为 `windows`：

```http
GET /appform/apprelease/serverStructure?os=windows&appId=&appCwd=&appPath=&appStartOpt=&isSandbox=false
```

2026-08-17 实际环境验证：同一 WordPad 配置使用 `isSandbox=false` 返回 Windows 节点 `winserver3262`；使用 `isSandbox=true` 时仍返回 Windows 节点分组，但 `items` 为空。因此，`isSandbox` 不能由应用漫游的 `startType=SANDBOX` 推导。普通 Windows、实名启动和应用漫游均使用 `isSandbox=false` 解析 `appHost`；只有会话复用使用资源池配置而不解析普通节点。

## 5. 校验应用 ID

```http
POST /appform/appstore/app-info/v1/manager/checkAppInfo
Content-Type: application/x-www-form-urlencoded;charset=UTF-8
```

请求示例：

```text
appId=test1&remarks=appId&keyWord=add
```

| 字段 | 类型 | 说明 |
| --- | --- | --- |
| `appId` | string | 要创建的应用唯一 ID |
| `remarks` | string | 校验字段，本流程固定为 `appId` |
| `keyWord` | string | 操作类型，新建为 `add` |

自动化工具在本地先校验 `appId` 必须匹配 `[A-Za-z0-9_]+`，即只能包含英文大小写字母、数字和下划线；不符合时不会访问门户。

成功响应：

```json
{
  "code": 200,
  "result": "success",
  "message": "请求成功",
  "data": null
}
```

成功判断：HTTP 状态为 200，并且 `result == "success"`。

## 6. 创建应用

```http
POST /appform/appstore/app-info/v1/manager/createBaseInfo
Content-Type: application/json
```

完整请求示例：

```json
{
  "appId": "test1",
  "appName": "test1",
  "enName": "test1",
  "appVersion": "",
  "appType": "desktop",
  "appDetail": "",
  "helpDocumentType": 0,
  "helpDocument": "",
  "appImages": "",
  "keyWord": "add",
  "copyAppClass": "isAnApp",
  "useLabel": "",
  "enableChangeCwd": true,
  "idleTime": null,
  "idleCpuThreshold": null,
  "appPortocol": "jhapp",
  "cpuUsage": "95",
  "appMode": "app",
  "appOs": "linux",
  "appPath": "/usr/bin/xterm",
  "appStartOpt": "",
  "appStartPrefix": "",
  "appStartSuffix": "",
  "appShell": "/bin/bash",
  "appCwd": "${HOME}",
  "appHost": "jhmaster",
  "appMainProcs": [],
  "startType": "NORMAL",
  "useGpu": false,
  "resourceComboId": 1,
  "enableSelectStartParams": 0,
  "isDocker": false,
  "dockerImage": "",
  "dockerParams": "--shm-size 4G",
  "useVulkan": false,
  "shareSession": false,
  "appStartParams": [
    {
      "appStartPrefix": "",
      "appStartSuffix": ""
    }
  ],
  "isOpenCache": false
}
```

### 6.1 核心字段

| 字段 | 类型 | 说明 |
| --- | --- | --- |
| `appId` | string | 应用唯一 ID |
| `appName` | string | 中文名称 |
| `enName` | string | 英文名称 |
| `appType` | string | 本流程固定为 `desktop` |
| `appOs` | string | 本流程为 `linux` |
| `appPath` | string | 应用可执行文件或启动脚本路径 |
| `appStartOpt` | string | 启动参数 |
| `appStartPrefix` | string | 启动命令前缀 |
| `appStartSuffix` | string | 启动命令后缀 |
| `appCwd` | string | 应用工作目录；Windows 必须对应快捷方式属性中的“起始位置”目录，不能填写 exe 文件路径 |
| `appHost` | string | 指定节点，取节点接口返回的 `en_name` |
| `resourceComboId` | integer | 默认资源规格 ID |
| `enableSelectStartParams` | integer | 是否允许用户选择启动参数/资源，本次为 `0` |
| `appMode` | string | 启动模式，具体映射见下文 |
| `desktopType` | string | 桌面类型，仅桌面会话模式使用 |
| `appShell` | string | Linux 启动 Shell |
| `startType` | string | 本流程为普通应用 `NORMAL`；不要与界面“启动模式”混淆 |
| `appPortocol` | string | 当前请求字段确实拼写为 `appPortocol`，本次为 `jhapp` |
| `cpuUsage` | string | 可调度节点的 CPU 利用率上限，本次为 `95` |
| `idleTime` | integer/null | 会话空闲回收时长，单位分钟；`null` 表示不启用该条件 |
| `idleCpuThreshold` | integer/null | 会话空闲 CPU 阈值，页面显示单位为 `%`；`null` 表示不启用该条件 |
| `isDocker` | boolean | 是否容器应用 |
| `dockerImage` | string | 容器镜像；非容器应用为空 |
| `dockerParams` | string | 容器扩展参数 |
| `useGpu` | boolean | 是否使用 GPU |
| `shareSession` | boolean | 是否启用 Windows 会话复用 |
| `desktopResourceId` | integer | 会话复用资源池 ID |
| `desktopResourceName` | string | 会话复用资源池名称 |
| `useRealAccountStart` | boolean | 是否实名启动 |
| `sandboxConfig` | object | 漫游配置；启用漫游时与 `startType=SANDBOX` 一起提交 |

### 6.1.1 页面必填项和默认值

2026-08-12 在实际管理页面只读确认，交互应用表单标星必填项为应用 ID、应用名称、启动路径、指定节点和默认资源规格。Linux 表单的默认值为：

| 字段 | 页面默认值 |
| --- | --- |
| `appMode` | `app` |
| `appShell` | `/bin/bash` |
| `appCwd` | `${HOME}` |
| `cpuUsage` | `95` |
| `idleTime`、`idleCpuThreshold` | 空；自动化请求使用 `null`，表示不启用会话回收条件 |
| 会话复用、GPU、Vulkan、容器、高速缓存 | 关闭 |

Windows 表单默认关闭会话复用、实名启动和应用漫游。CSV 自动化可以对这些页面默认字段使用相同默认值，但条件字段仍需按操作系统和开关组合校验。

2026-08-12 自动化实测发现，`createBaseInfo` 不能使用只包含非空字段的稀疏 JSON。省略前端完整请求中的空字符串、`null` 或空数组字段时，服务端返回 HTTP 200 的 HTML 异常页，并出现 `NullPointerException`。因此 CSV 中字段为空可以表示用户无需填写，但自动化构造创建请求时仍应提交本节完整示例中的固定字段和默认空值。

### 6.2 启动模式映射

界面选项与最终请求字段并非一一相同：

| 界面选择 | `appMode` | `desktopType` |
| --- | --- | --- |
| 应用 | `app` | 不传 |
| GNOME | `desktop` | `gnome` |
| MATE | `desktop` | `mate` |
| XFCE | `desktop` | `xfce` |
| JWM | `desktop` | `jwm` |
| Security | `desktop` | `security` |

本次抓包选择的是“应用”，因此请求为：

```json
{
  "appMode": "app"
}
```

### 6.3 启动 Shell

当前前端提供两个 Linux Shell 选项：

| 界面值 | 请求值 |
| --- | --- |
| bash | `/bin/bash` |
| csh | `/bin/csh` |

### 6.4 指定节点和资源规格示例

把应用固定到 `jhmaster`，默认使用 4 核规格：

```json
{
  "appHost": "jhmaster",
  "resourceComboId": 2
}
```

创建成功时，响应 `data.appStatus` 为 `offline`：

```json
{
  "code": 200,
  "result": "success",
  "message": null,
  "data": {
    "appId": "test1",
    "appStatus": "offline",
    "appHost": "jhmaster",
    "resourceComboId": 1
  }
}
```

成功判断：`code == 200 && result == "success"`。

### 6.5 Windows 会话复用

启用会话复用的请求片段：

```json
{
  "appOs": "windows",
  "shareSession": true,
  "desktopResourceId": 1,
  "desktopResourceName": "Windows复用会话资源池",
  "appShell": ""
}
```

本次请求使用资源池 `1`，创建响应确认：

```json
{
  "appHost": "all",
  "shareSession": true,
  "desktopResourceId": 1,
  "desktopResourceName": "Windows复用会话资源池",
  "resourceComboId": null
}
```

会话复用模式的约束：

- 适用于 Windows 应用；Linux 创建页面会把 `shareSession` 强制为 `false`。
- 启用时使用 `desktopResourceId`/`desktopResourceName`，本次请求没有提交 `appHost` 和 `resourceComboId`。
- 当前资源池自身配置为所有 Windows 节点、默认 2 核规格。
- 未启用会话复用时，传 `shareSession: false`，并使用 `appHost` 和 `resourceComboId` 指定节点及规格。

未启用复用的 Windows 示例：

```json
{
  "appOs": "windows",
  "shareSession": false,
  "appHost": "win-rbvalolti9b",
  "resourceComboId": 1
}
```

### 6.6 Windows 漫游

启用漫游时设置 `startType` 为 `SANDBOX`，并提交 `sandboxConfig`：

```json
{
  "startType": "SANDBOX",
  "sandboxConfig": {
    "appId": "wordpad_example",
    "includePaths": [
      "C:\\Users\\%USER%\\AppData\\Roaming"
    ],
    "excludePaths": [],
    "excludeFiles": [],
    "profileSuffixes": [
      ".cfg",
      ".conf",
      ".ini",
      ".json",
      ".xml",
      ".yaml"
    ],
    "replaceHost": false
  }
}
```

| 字段 | 类型 | 说明 |
| --- | --- | --- |
| `sandboxConfig.appId` | string | 必须与外层应用 ID 一致 |
| `includePaths` | string[] | 需要漫游的目录；支持 `%USER%` 占位符 |
| `excludePaths` | string[] | 排除的目录 |
| `excludeFiles` | string[] | 排除的文件或通配模式 |
| `profileSuffixes` | string[] | 需要处理的配置文件后缀或名称 |
| `replaceHost` | boolean | 是否替换配置中的节点名 |

本次抓包中，会话复用和普通 Windows 应用均成功提交了漫游配置。关闭漫游时使用 `startType: "NORMAL"` 并省略 `sandboxConfig`。

### 6.7 实名启动

未启用会话复用的 Windows 应用已验证以下字段：

```json
{
  "useRealAccountStart": true
}
```

关闭实名启动时传 `false`。本次会话复用请求没有显式提交该字段，但创建响应返回了 `useRealAccountStart: true`，因此会话复用模式下它可能由资源池或服务端默认值控制，不能假定客户端字段一定覆盖资源池配置。

### 6.8 自动化 appId 状态标记约定

以下规则是本项目 CSV 自动化的命名约定，不是门户接口强制要求。工具将状态标记解析为创建载荷字段，以便同一基础应用的变体能够只通过 `appId` 区分：

| 末尾标记 | 创建载荷效果 |
| --- | --- |
| `_multiapp` | `shareSession: true`，动态解析 `desktopResourceId`/`desktopResourceName` |
| `_roaming` | `startType: "SANDBOX"`，提交 `sandboxConfig` |
| `_realname` | `useRealAccountStart: true` |

标记必须连续位于基础应用名之后，顺序无关。例如 `wordpad_multiapp_roaming` 和 `wordpad_roaming_multiapp` 等价；`wordpad_realname_roaming` 与 `wordpad_roaming_realname` 等价。`multiapp` 与 `realname` 互斥，工具会在访问门户前阻止该组合。

漫游标记只能使用 `roaming`。`romaing` 被视为拼写错误，工具会在访问门户前拒绝执行。一旦 appId 带有状态标记，自动化工具以标记覆盖同类 CSV 开关；未带标记的旧数据继续支持手工填写 `shareSession`、`startType`、`sandboxConfig` 和 `useRealAccountStart`。

`*_multiapp` 未指定资源池时，只在 `desktopResourceList` 中存在唯一 Windows 资源池时自动选择。当前门户只读验证结果为：`Windows复用会话资源池`（ID `1`）。多个候选时预检必须失败并要求 CSV 指定名称或 ID，不能按顺序盲选。

`*_multiapp` 在 CSV 中配置 `idleTime` / `idleCpuThreshold` 时，工具在 `create` / `all` 流程调用 `modifyDesktopResource`（见 4.1.2）把回收策略写回共享资源池，只覆盖 CSV 显式配置的字段。普通应用的这两个字段仍只随 `createBaseInfo` 载荷提交。

`*_roaming` 未提供 `sandboxConfig` 时，工具使用本节 6.6 的已验证默认配置；需要软件特定目录时由 CSV 提供 JSON 覆盖。会话复用资源池与实名启动同时启用的服务端行为尚未验证，因此该组合由工具禁止。

会话复用创建载荷不提交 `useRealAccountStart`，与实际页面已捕获请求保持一致；该字段可能由资源池服务端配置决定。

### 6.9 修改已有应用

修改已有应用仍调用创建接口，但必须提交应用的完整配置，并把 `keyWord` 改为 `update`：

```http
POST /appform/appstore/app-info/v1/manager/createBaseInfo
Content-Type: application/json
```

Linux 应用修改示例片段：

```json
{
  "appId": "TEST001",
  "appName": "TEST001",
  "keyWord": "update",
  "appOs": "linux",
  "appPath": "/usr/bin/xterm",
  "appHost": "jhmaster",
  "resourceComboId": 2
}
```

实际请求不能只发送该片段，应以创建请求的完整 JSON 为基础修改目标字段。已验证修改 `TEST001` 的启动路径后，服务端将应用状态变回 `offline`，因此保存成功后必须再次调用上线接口，并回查应用路径和状态。

## 7. 应用上线

```http
POST /appform/appstore/app-info/v1/manager/updateBaseInfo
Content-Type: application/x-www-form-urlencoded;charset=UTF-8
```

请求示例：

```text
appIdList%5B%5D=test1&appStatus=online&appDep=1
```

解码后的字段：

| 字段 | 类型 | 说明 |
| --- | --- | --- |
| `appIdList[]` | string/list | 要上线的应用 ID；数组字段可重复 |
| `appStatus` | string | 上线为 `online` |
| `appDep` | string | 应用所属部门 ID，本次为 `1` |

成功响应关键字段：

```json
{
  "code": 200,
  "result": "success",
  "message": "请求成功",
  "data": [
    {
      "appId": "test1",
      "appStatus": "online"
    }
  ]
}
```

成功判断：`code == 200 && result == "success"`，并确认目标应用的 `appStatus == "online"`。

## 7.1 应用下线

管理页面使用同一个 `updateBaseInfo` 接口，将状态改为 `offline`：

```http
POST /appform/appstore/app-info/v1/manager/updateBaseInfo
Content-Type: application/x-www-form-urlencoded;charset=UTF-8
```

请求字段：

```text
appId=terminal_xfce&appStatus=offline
```

自动化程序必须同时确认 HTTP 成功、`code == 200`、`result == "success"`，以及返回数据中目标 `appId` 的 `appStatus == "offline"`。

## 7.2 应用删除

从门户应用管理页面前端脚本确认的删除请求为：

```http
DELETE /appform/appstore/app-info/v1/manager/deleteBaseInfo?appId=terminal_xfce
```

删除前应先调用本节下线接口并确认状态为 `offline`。删除属于破坏性操作，自动化工具必须要求显式应用 ID、成功结果报告和二次确认，不允许按整份 CSV 自动删除。

## 8. 应用分发

```http
POST /sysadmin/permissions/authorize
Content-Type: application/json
```

按部门分发示例：

```json
{
  "useId": "defaultDep",
  "useType": "dep",
  "appIds": [
    "test1"
  ]
}
```

| 字段 | 类型 | 说明 |
| --- | --- | --- |
| `useId` | string | 分发目标 ID，本次为部门标识 `defaultDep` |
| `useType` | string | 分发目标类型，本次按部门为 `dep` |
| `appIds` | string[] | 要授权的应用 ID 列表 |

成功响应：

```json
{
  "code": 0,
  "errMsg": null,
  "warnMsg": null,
  "data": null
}
```

成功判断：`code == 0`。

## 9. 应用环境变量

环境变量不包含在 `createBaseInfo` 中，需要通过独立接口管理。本次操作顺序是应用创建并上线后新增环境变量，再调用查询接口确认。

### 9.1 查询应用环境变量

只查询应用级变量：

```http
GET /appform/env/queryenvvar?os=windows&type=admin_app&appId=wordpad_example
```

同时加载应用级和管理员全局变量，并过滤应用级变量：

```http
GET /appform/env/queryenvvar?os=windows&type=admin_app,admin_global&appId=wordpad_example&filter=admin_app
```

请求字段：

| 字段 | 说明 |
| --- | --- |
| `os` | 操作系统，本次为 `windows` |
| `type` | 变量范围；应用级为 `admin_app`，查询时可同时包含 `admin_global` |
| `appId` | 应用 ID |
| `filter` | 可选，过滤返回范围 |

响应示例：

```json
{
  "data": [
    {
      "id": 4,
      "effectUser": null,
      "key": "APP_CONFIG_PATH",
      "value": "C:\\ProgramData\\Example",
      "os": "windows",
      "appId": "wordpad_example",
      "range": "admin_app",
      "description": ""
    }
  ]
}
```

### 9.2 新增应用环境变量

```http
POST /appform/env/add
Content-Type: application/x-www-form-urlencoded; charset=UTF-8
```

请求示例：

```text
appId=wordpad_example&key=APP_CONFIG_PATH&value=C%3A%5CProgramData%5CExample&os=windows&type=admin_app&description=
```

| 字段 | 类型 | 说明 |
| --- | --- | --- |
| `appId` | string | 目标应用 ID |
| `key` | string | 环境变量名 |
| `value` | string | 环境变量值，需要表单 URL 编码 |
| `os` | string | 本次为 `windows` |
| `type` | string | 应用级变量为 `admin_app` |
| `description` | string | 可选说明 |

本次新增接口返回 HTTP 200，但响应体为空。自动化程序应随后调用 `queryenvvar`，按 `appId + key + value` 回查确认，而不能只依赖 HTTP 状态。

## 10. 自动化实现要求

1. 使用同一个 Session 完成初始化、登录及所有管理请求。
2. 密码从环境变量或凭据系统读取，运行时进行 RSA 加密，不在配置文件中保存明文。
3. 创建前调用 `checkAppInfo`；重复运行时不能盲目再次创建同一个 `appId`，冲突应阻止流程。
4. 节点通过 `serverStructure` 动态查询并校验。
5. 资源规格通过 `getAppInfo` 按名称查找 ID，并检查该规格是否适用于目标节点。
6. 不能只判断 HTTP 200；AppForm 接口还要判断 `result/code`，Sysadmin 接口通常判断 `code == 0`。
7. 记录应用 ID、节点、规格、上线和分发结果，但不要记录密码、Token 或 Cookie。
8. Windows 会话复用按资源池名称动态查找 `desktopResourceId`；普通模式才按节点和资源规格配置。
9. 环境变量新增后调用查询接口回查，避免空响应体造成误判。

## 11. 当前未确认项

- 本次流程没有上传或替换安装包，因此尚未获得“每天换包”的上传 API。
- 本次只选择了一个节点，多个节点或节点组在 `appHost` 中的编码格式尚未验证。
- `permissions/authorize` 已确认可给部门新增应用授权，但批量调用是否替换已有授权集合尚未验证。
- 环境变量的修改、删除接口，以及 `admin_global` 全局变量的新增请求尚未抓取。
- 会话复用模式下，实名启动是否允许通过 `useRealAccountStart` 覆盖资源池默认值尚未验证。

## 12. 用户批量导入

用户导入与应用管理共用同一登录 Cookie Session。详细的模板列说明和完整响应见 [USER_IMPORT_API.md](./USER_IMPORT_API.md)。

### 12.1 相关接口

```text
GET  /sysadmin/deparment/deparmentTree?showEnName=true
POST /sysadmin/userConf/getAllUserConf
POST /sysadmin/userMgt/getAllUserRoles
GET  /sysadmin/deparment/isSyncDepToScheduler
GET  /sysadmin/userMgt/downloadUserTemp
POST /sysadmin/userMgt/import
POST /sysadmin/userMgt/getUsersByDepId
```

当前根部门为 `depId=1`、英文名 `defaultDep`、中文名“本单位”。Excel 的所属部门列应写 `本单位(defaultDep)`，多级部门使用 `/` 分隔。

### 12.2 模板

平台只接受 `.xlsx`：

```text
/sysadmin/static/template/import-user-with-conf.xlsx
/sysadmin/static/template/import-user-not-with-conf.xlsx
```

含密级模板为 9 列，不含密级模板为 8 列。两者的前四列均为必填：登录账号、用户中文名、用户密码、所属部门。含密级模板还要求填写“一般”“重要”或“核心”。

### 12.3 导入请求

```http
POST /sysadmin/userMgt/import
Content-Type: multipart/form-data; boundary=<客户端自动生成>
```

multipart 只有一个文件字段：

| 字段 | 类型 | 说明 |
| --- | --- | --- |
| `file` | binary | `.xlsx` 用户导入文件 |

Python 示例：

```python
with open("users.xlsx", "rb") as stream:
    response = session.post(
        "https://172.28.xxx.xxx/sysadmin/userMgt/import",
        files={
            "file": (
                "users.xlsx",
                stream,
                "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
            )
        },
        timeout=120,
    )
result = response.json()
```

### 12.4 结果判断

HTTP 200 和顶层 `code=0` 不代表所有用户导入成功，还必须检查：

```python
data = result.get("data") or {}
assert result.get("code") == 0
assert data.get("status") != "failed"
assert data.get("userFailedCount", 0) == 0
assert data.get("userSuccessCount") == data.get("userTotalCount")
```

本次抓包处理了 210 条记录，成功 0 条、失败 210 条，失败原因均为“用户已存在”。重复用户会被计为业务失败，不具备天然幂等性。

### 12.5 导入后回查

```http
POST /sysadmin/userMgt/getUsersByDepId
Content-Type: application/x-www-form-urlencoded;charset=UTF-8
```

请求示例：

```text
depId=1&json=%7B%22page%22%3A1%2C%22pageSize%22%3A2000%7D
```

响应用户列表位于 `data.data`，总数位于 `data.total`，登录账号字段为 `user_name`。用户数超过一页时必须分页回查。
