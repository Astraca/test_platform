# 门户批量用户管理

本工具读取 CSV 或 XLSX 名单，调用“用户与组织管理”页面使用的手工新增接口，按名单逐条创建用户。它不会调用门户现有的 XLSX 导入接口。

最短操作路径见 [QUICKSTART.md](QUICKSTART.md)。

## 安全边界

- `validate` 只做本地校验，不登录门户。
- `preflight` 登录后只查询部门、角色和唯一性，不创建用户。
- `all` 必须同时使用 `--yes`，并且每一行先通过预检后才调用一次 `addUser`。
- 不提供 `--object-id` 时默认处理输入文件中的全部记录；需要缩小范围时可重复使用 `--object-id`。
- 已存在用户默认跳过并继续其他记录；可用 `--existing-user abort` 终止整批，`--existing-user replace` 目前仍会安全阻塞。
- 门户登录密码只从本地配置或环境变量读取，不放入命令行参数、日志或报告；待创建用户的初始密码按输入字段读取，永不写入报告。配置文件已被 `.gitignore` 忽略。

## 配置

```bash
cp config/portal.ini.example config/portal.ini
chmod 600 config/portal.ini
```

编辑 `config/portal.ini` 中的门户地址、用户名和密码。内部门户如果使用未被本机信任的证书，只在受控环境把 `insecure` 设置为 `true`；正式运行应配置 `ca_bundle`。

`base_url` 只填写门户根地址，例如 `https://172.28.32.60`，不要追加 `/sysadmin` 或 `/appform`。

## 输入文件

CSV 或 XLSX 的表头使用门户模板字段。必填字段是：

```text
登录账号,用户中文名,用户密码,所属部门ID
```

`所属部门ID` 是默认名单的部门字段；程序使用当前 `config/portal_departments.json`（远程动作使用本次刚获取的门户部门数据）自动映射出完整部门路径，只在内存中使用，不回写 `user.csv`。旧格式仍可直接填写完整 `所属部门` 路径。其他可选字段为：`电话号码`、`邮箱`、`身份证号码`、`描述或备注信息`、`用户角色`/`用户角色编号`、`账号过期时间`。多级部门路径使用 `/` 分隔，例如 `本单位(defaultDep)/研发部(dev)`；角色可以填写数字编号、中文名称或英文编码，多个角色用逗号分隔。

角色数字目录位于 [`config/roles.csv`](config/roles.csv)，当前内置映射如下：

```text
系统管理员 Admin
安全审计员 Auditor
普通用户 CommonUser
部门管理员 DepAdmin
授权管控员 Security
```

表格中建议使用扩展字段 `用户角色编号`，例如普通用户填写 `3`，系统管理员填写 `1`。如果整份名单使用同一角色，可以省略角色列并在命令中使用一个或多个 `--role 3`。

当前提交表结构为：

```text
登录账号,用户中文名,用户密码,所属部门,所属部门ID,电话号码,邮箱,身份证号码,描述或备注信息,用户角色编号,账号过期时间
```

其中 `用户中文名` 和部门字段仍是手工新增表单的必填信息；推荐只填写 `所属部门ID`，将 `所属部门` 留空。若 ID 在当前门户部门目录中不存在，`validate` 和 `preflight` 只提醒并跳过该用户；`all` 正式执行时才提示选择，输入 `0` 终止整批，输入 `1` 继续并跳过这些用户。程序不会修改输入文件。没有身份证、电话、邮箱或过期时间时留空即可。身份证一旦填写，会先做长度、日期和 18 位校验码检查，再调用门户的唯一性接口。账号过期时间必须严格为 `YYYY-MM-DD`，且不能早于明天；例如当前日期为 `2026-08-14` 时，最早填写 `2026-08-15`。

`config/roles.csv` 是批量文件数字编号到门户英文角色编码的本地目录。每次 `preflight` 或 `all` 登录后都会先读取门户当前启用角色，自动同步该文件，再重新加载它解析输入文件；例如门户新增 `QA` 时会自动追加类似 `6,QA,qa` 的映射。门户角色的完整原始响应仍保存在 `config/portal_roles.json`，角色编号历史保存在 `config/role_catalog_history.json`。角色中文名变化会同步到 `roles.csv`，门户删除或禁用角色会从可用目录移除并在预检中阻塞使用它的记录。不要把 `UserGroupManager` 写入用户表，它是角色管理页的特殊角色，用户新增表单会过滤它。

页面规则也会在本地校验：`部门管理员` 不能分配给根部门，且不能与系统管理员、安全审计员或授权管控员同时选择。当前门户已启用多级部门管理员，因此三级部门可以填写 `DepAdmin`；如果门户配置发生变化，应以新增表单的实际可选状态为准，并重新进行预检。

## 运行

终端结果默认使用颜色；如果运行环境设置了 `NO_COLOR=1`，可用 `USERMANAGER_FORCE_COLOR=1` 强制显示颜色。

先做本地校验：

```bash
uv run user validate
```

只读预检：

```bash
uv run user preflight
```

三个动作都会先检查固定位置 `config/portal.ini` 中的 `base_url`、`username` 和 `password`。`preflight` 和 `all` 随后检查门户地址可访问性、登录信息，并获取实时部门、角色和调度用户组配置。

首次远程运行会把门户配置保存到 `config/portal_metadata.json`、`config/portal_departments.json` 和 `config/portal_roles.json`；其中 JSON 由程序维护，不要手工编辑。之后每次预检都会重新获取并比较部门、角色、`base_url` 和 `username`，发生变化时自动更新这些文件，并先同步 `roles.csv` 再解析名单。每次远程运行还会在 `reports/` 保存带运行 ID 的门户快照作为审计证据。若部门 ID 不存在，预检只提醒并跳过相关用户；正式 `all` 执行时输入 `0` 终止整批，输入 `1` 继续并跳过这些用户。部门或角色无法对应时整批会阻塞，不会调用 `addUser`。门户中已删除的角色仍然会硬阻塞，不能靠确认绕过。子部门的 `depTId` 或 `gidNumber` 为 `0` 时，预检会提示门户尚未完成调度器用户组初始化并阻塞创建；这类状态不能通过修改 CSV 或重复提交解决。

确认预检报告后执行逐条创建：

```bash
uv run user all --yes
```

发现名单中的用户已经存在时，默认跳过并继续其他账号：

```bash
uv run user all --yes
```

`--existing-user replace` 目前只作为安全占位策略：即使添加 `--confirm-existing-delete`，程序也会阻塞，因为门户用户删除接口的路径和字段尚未完成确认，不会猜测接口或自动删除用户。

当前默认名单位于 [`input/user.csv`](input/user.csv)，使用部门 ID `1`、普通用户编号 `3` 和管理员编号 `1`。该文件含有初始密码，已加入 `.gitignore`，只应在本机受控使用。

也可以只处理指定账号：

```bash
uv run user preflight \
  --input input/users.csv \
  --object-id user_001 --object-id user_002
```

每次运行在 `reports/` 下生成 JSON 和 Markdown 报告。普通用户名、身份证和密码等行级校验失败时默认不会阻止其他行继续处理；部门或角色与门户状态不一致属于全局阻塞，整批不会调用 `addUser`。需要首个普通行级失败后停止时添加 `--fail-fast`。

## 开发检查

项目使用 uv 管理依赖，支持 Python 3.9 及以上；使用 uv 时可直接运行：

```bash
uv run user validate
uv run user preflight
uv run user all --yes
```

旧格式名单如果同时填写了部门路径和部门 ID，仍可使用门户漂移确认选项：

```bash
uv run user all --confirm-portal-drift --yes
```

底层检查命令：

```bash
PYTHONPYCACHEPREFIX=/tmp/portal-user-manager-pycache \
  PYTHONPATH=src python3 -m compileall -q src tests
PYTHONPATH=src python3 -m unittest discover -s tests -v
```

接口发现和请求字段见 [API.md](API.md)。
