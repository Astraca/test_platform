# 门户接口记录

本文档记录目标门户“系统管理 / 用户与组织管理”页面实际使用的接口。工具只复用手工添加用户流程，不使用页面上的“导入”功能。

发现日期：2026-08-14。门户版本未在页面中公开，接口属于管理后台内部接口，部署版本变化后应重新核对。

## 认证和通用约定

- 目标根地址：`https://172.28.32.60`，工具配置中不包含 `/sysadmin` 或 `/appform`。
- 一次运行使用一个 Cookie 会话。
- 登录请求的密码使用门户前端固定 RSA 公钥做 RSA/PKCS#1 v1.5 加密，再 Base64 编码；创建用户时 `userPassword` 采用相同规则。
- JSON 接口以业务 `code` 为成功条件，`0` 或字符串 `"0"` 表示成功。登录还要求 `result` 为 `success`，并通过 `/sysadmin/login/info` 确认会话。
- 请求、响应和报告不得记录明文密码、RSA 密文、Cookie 或完整登录响应。

## 运行前检查和元数据缓存

三个命令动作固定为 `validate`、`preflight` 和 `all`，门户配置固定读取 `config/portal.ini`。三个动作都会先检查 `base_url`、`username` 和 `password` 是否存在且不是占位值；`preflight` 和 `all` 还会先 GET `/sysadmin/` 检查地址可访问，再执行登录。

首次成功登录并完成部门、角色查询后，当前门户元数据保存到 `config/`。其中 `portal.ini` 是人工维护的配置；`roles.csv` 由门户角色同步流程维护，以下 JSON 是程序自动同步的运行时缓存，不应手工修改：

```text
config/portal_metadata.json
config/portal_departments.json
config/portal_roles.json
config/role_catalog_history.json
```

后续每次远程预检都重新查询门户，并按部门/角色内容的 SHA-256 指纹、`base_url` 和 `username` 检测变化。变化或本地缓存文件缺失时自动重写 `config/` 下的 JSON 文件；每次运行另外在 `reports/` 保存带运行 ID 的快照。缓存只包含部门、角色和连接身份，不包含密码、Cookie 或令牌。

## 接口清单

### 登录

```text
POST /appform/ajaxlogin
Content-Type: application/x-www-form-urlencoded
```

表单字段：`username`、RSA 加密后的 `password`、`desktop=0`、`from=sysadmin`、`local=0`、`locale=zh_CN`。

登录成功后：

```text
GET /sysadmin/login/info
```

要求返回业务 `code=0`。服务端通过 Cookie 维持后续请求的登录态。

### 查询部门树

```text
GET /sysadmin/deparment/deparmentTree?selectedId=0
```

成功条件为 `code=0`。工具从 `data` 部门树中按 `中文名(英文名)` 路径逐级匹配，并使用匹配部门的 `department.depId` 作为 `userDep`。部门路径不唯一或找不到时，行在预检阶段失败，不猜测目标。

当前实测部门结构为：

```text
本单位(defaultDep) [depId=1]
├── 后勤部(TT) [depId=4]
└── 开发部(Dev) [depId=2]
    └── 质量部(QA) [depId=3]
```

批量文件必须保存完整路径，例如 `本单位(defaultDep)/开发部(Dev)/质量部(QA)`。路径的每一级都必须是完整的 `中文名(英文名)`，空段、尾部 `/` 和半路径会在本地校验或解析时失败。

输入表中的 `所属部门ID` 是默认部门字段。工具使用当前 `config/portal_departments.json`，或远程动作本次刚获取的部门快照，按 ID 在内存中映射完整 `中文名(英文名)` 路径，不修改输入 CSV。若 ID 不存在，`preflight` 只提醒并跳过相关用户；正式 `all` 执行时由用户输入 `0` 终止整批或 `1` 继续并跳过这些用户。旧格式仍支持直接填写完整部门路径。

### 查询角色

```text
POST /sysadmin/userMgt/getAllUserRoles
Content-Type: application/x-www-form-urlencoded
```

空表单请求，成功条件为 `code=0`。角色编码与页面复选框值一致，门户也可以返回自定义角色。远程动作会先过滤禁用角色和 `UserGroupManager`，用当前启用角色同步 `config/roles.csv`，再重新解析输入文件；已有数字绑定保持不变，新角色分配新的本地编号。

`config/roles.csv` 同时负责本地数字到英文编码的解析和当前可用于新增用户的角色目录。门户新增、删除、禁用或修改角色中文名后，下一次 `preflight` 或 `all` 会先同步它；`config/role_catalog_history.json` 用于避免删除角色后的编号复用。批量文件也可以直接填写门户返回的自定义英文编码，但该编码仍须在远程预检时可用。

### 查询调度用户组

```text
GET /sysadmin/config/usergroup/list
```

远程预检会读取部门用户组及其嵌套成员引用，并将其写入本次门户快照。用户组存在无效的 `group_member` 引用时，整批在调用 `addUser` 前阻塞。

当前门户的新增用户表单不允许根部门选择 `DepAdmin`，但允许其用于二级及当前已启用的三级部门；同时不能与 `Admin`、`Auditor`、`Security` 同时选择。工具在本地校验阶段提前拒绝根部门和角色冲突，三级部门是否可用仍由门户预检和创建接口最终确认。

角色管理页使用英文名作为角色稳定键：新增接口为 `POST /userrole/add`，修改接口为 `POST /userrole/modify`，删除接口为 `POST /userrole/delete`。修改表单不允许修改角色英文名，只允许修改中文名和说明，因此本地数字目录在中文名修改后仍然有效。删除角色后，原数字目录不会自动改指向其他角色；预检时找不到对应英文编码，该行失败且不会调用 `addUser`。

角色列表中存在特殊的 `UserGroupManager`，用户新增页会主动过滤它；它不会写入 `roles.csv`，也不能作为本项目普通用户创建的角色。其他自定义角色使用门户显示的英文名，并由同步流程自动增加唯一数字映射。

### 查询用户默认配置

```text
POST /sysadmin/userConf/getAllUserConf
```

门户新增用户表单使用返回列表中的第一个 `userConf` 作为默认用户配置。工具在每次远程预检时重新查询该列表；如果门户没有返回可用配置，则阻塞创建，避免发送空的 `userConf`。

每次预检都会保存当前部门树、角色清单和调度用户组快照。快照与本次预检报告使用同一个运行 ID，便于确认预检时门户的实际状态；快照只记录门户元数据，不记录密码、Cookie 或令牌。门户删除角色、部门路径无法对应或未知部门 ID 未处理时，预检阻塞整批创建。

### 校验登录账号

```text
POST /sysadmin/userMgt/checkUserName
Content-Type: application/x-www-form-urlencoded
```

```text
userName=<登录账号>&originalUserName=
```

### 校验身份证号码

```text
POST /sysadmin/userMgt/checkUserCard
Content-Type: application/x-www-form-urlencoded
```

```text
userCard=<身份证号码>&originalUserName=
```

名单没有身份证号码时不调用此接口。

如果 `checkUserName` 返回不可用，工具将其识别为已存在用户。默认 `skip` 将该行标记为“跳过”并继续其他用户；`--existing-user abort` 会阻塞整批。门户用户删除接口尚未从当前页面接口证据中确认，因此 `--existing-user replace` 会安全阻塞，不会猜测删除请求。

### 校验密码

```text
POST /sysadmin/userMgt/checkUserPwd
Content-Type: application/x-www-form-urlencoded
```

```text
userPwd=<明文密码>
```

该请求只在 TLS 会话内发送，并且密码不会写入本地日志或报告。

### 手工创建用户

```text
POST /sysadmin/userMgt/addUser
Content-Type: application/json
```

工具为每个通过预检的名单行单独发送一个 JSON 请求：

```json
{
  "userName": "登录账号",
  "userNameCn": "用户中文名",
  "userCard": "身份证号码或空字符串",
  "userDep": 1,
  "userTel": "电话号码或空字符串",
  "userMail": "邮箱或空字符串",
  "userNote": "描述或备注信息或空字符串",
  "userConf": "inner",
  "userNoExpiration": true,
  "synchronizeValue": false,
  "userRole": "CommonUser,Security",
  "userPassword": "RSA/PKCS#1 v1.5 Base64 密文",
  "userExpireTime": ""
}
```

`userNoExpiration=true` 表示永不过期；输入了 `账号过期时间` 时为 `false`，日期放入 `userExpireTime`。成功条件为 `code=0`。该接口就是页面“添加 / 用户 / 确定”操作对应的逐用户创建接口。

门户子部门还必须完成调度器用户组初始化。预检会检查部门树中的 `depTId` 和 `gidNumber`；子部门出现 `depTId=0` 或 `gidNumber=0` 时，报告会指出具体部门并阻止创建，避免门户返回含义不明确的“无效的用户组成员”。

## 失败和恢复

远程 HTTP 错误、非 JSON 响应和业务 `code` 非零都会保留接口阶段并记录到该次运行报告。批量默认继续处理其他行，不会自动删除已经创建成功的用户；应根据报告中的成功记录人工确认后再进行后续管理。
