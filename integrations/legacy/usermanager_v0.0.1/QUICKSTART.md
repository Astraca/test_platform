# 最小化使用指南

本指南只覆盖“本地校验 -> 门户预检 -> 逐条创建”的最短流程。工具调用的是门户手工新增用户接口，不使用门户现有的 XLSX 导入功能。

## 1. 准备环境

```bash
cd /path/to/usermanager
uv sync
```

## 2. 配置门户

```bash
cp config/portal.ini.example config/portal.ini
chmod 600 config/portal.ini
```

编辑 `config/portal.ini`，填写门户根地址、登录账号和密码。`base_url` 只填写类似 `https://172.28.32.60` 的根地址，不要追加 `/sysadmin` 或 `/appform`。

## 3. 准备名单

CSV 或 XLSX 至少包含：

```text
登录账号,用户中文名,用户密码,所属部门ID
```

默认只填写 `所属部门ID`，程序从最新门户部门目录自动映射完整路径，不修改输入文件。若部门 ID 不存在，`preflight` 只提醒并跳过相关用户；执行 `all` 时输入 `0` 终止整批，输入 `1` 继续并跳过这些用户。账号过期时间必须为 `YYYY-MM-DD`，且至少是明天。

当前默认名单是 [`input/user.csv`](input/user.csv)。该文件含初始密码，已被 `.gitignore` 忽略，不要提交到版本库。

## 4. 本地校验

```bash
uv run usermanager validate
```

工具默认使用彩色终端输出。如果当前终端或 IDE 设置了 `NO_COLOR=1`，需要显示颜色时使用：

```bash
USERMANAGER_FORCE_COLOR=1 uv run usermanager validate
```

只有看到本地校验通过后，才进入预检。

## 5. 门户预检

```bash
uv run usermanager preflight
```

三个动作都会先检查固定位置 `config/portal.ini` 的 `base_url`、`username` 和 `password`。预检会检查门户地址可访问性并登录，然后把当前部门和角色保存到 `config/portal_metadata.json`、`config/portal_departments.json` 和 `config/portal_roles.json`；这些 JSON 由程序维护，不要手工编辑。后续预检会检测门户配置变化并自动同步；登录后会先更新 `config/roles.csv`，再使用最新部门目录按 ID 映射名单中的所属部门，路径只存在于内存。每次预检也会生成 `reports/portal-snapshot-<run_id>.json`，检查其中的部门路径、部门 ID 和角色英文编码。

如果部门角色无法对应，整批会阻塞；部门 ID 不存在时，预检只提醒，正式执行时再由用户输入 `0` 或 `1` 选择。部门路径只在旧格式名单中使用。角色被门户删除时不能通过确认绕过，需要先修正名单或角色目录。

## 6. 执行创建

确认预检报告无问题后：

```bash
uv run usermanager all --yes
```

默认发现已存在用户会跳过并继续创建其他账号：

```bash
uv run usermanager all --yes
```

当前不启用自动覆盖/删除；`--existing-user replace` 会阻塞并要求先确认门户删除接口。

创建结果、快照和失败原因均保存在 `reports/` 中。

## 7. 只处理部分账号

默认处理全部记录；需要只处理部分账号时，使用一个或多个 `--object-id`：

```bash
uv run usermanager preflight \
  --input input/user.csv \
  --object-id lqpat1 --object-id lqpat5
```

更多字段、角色规则和接口说明见 [README.md](README.md) 与 [API.md](API.md)。
