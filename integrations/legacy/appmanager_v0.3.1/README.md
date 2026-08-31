# 应用门户批量自动化工具

本项目通过 `api.csv` 批量管理内部应用门户中的应用，支持本地校验、远程预检、创建、上线和部门授权。工具使用 Python 编写，由 `uv` 管理解释器、虚拟环境、依赖和锁文件。

默认门户地址模板为 `https://172.28.xxx.xxx`。程序会自动读取 `config/portal.ini`，不需要在终端导入地址、用户名或密码。当前已使用 `terminal_xfce` 完成创建、上线和授权的真实验证。

## 最小使用指南

以下命令适用于 macOS/Linux。先进入项目目录并准备环境：

```bash
cd /path/to/appmanager_v0.2.0
chmod +x scripts/setup.sh
./scripts/setup.sh
```

编辑自动加载的门户配置文件：

```ini
[portal]
base_url = https://172.28.xxx.xxx
username = CHANGE_ME
password = CHANGE_ME
ca_bundle = /path/to/appform-ca.pem
timeout = 60
insecure = false
```

最简单的方式是运行一键脚本。它会从 `api.csv` 批量读取所有启用应用，依次执行环境准备、`validate` 和 `preflight`。预检通过后，输入 `yes`、`y` 或 `1` 才会继续执行真实的 `all` 操作。

```bash
chmod +x scripts/run-minimal.sh
./scripts/run-minimal.sh
```

如果 `preflight` 只有部分应用失败，脚本会显示失败摘要并再次询问。输入 `yes`、`y` 或 `1` 后，只对本次预检成功的应用执行 `all`，预检失败的应用会被跳过；输入 `no`、`n` 或 `0` 终止。交互默认等待 30 秒，超时或输入无法识别时均默认终止。可用环境变量调整等待秒数，例如 `RUN_MINIMAL_CONFIRM_TIMEOUT=60 ./scripts/run-minimal.sh`。

在交互终端中，脚本会保留 `preflight` 的 Rich 彩色表格，并在预检结束后明确显示继续/终止提示和倒计时。若将脚本输出重定向到文件或管道，颜色会按非终端输出规则关闭。

> [!WARNING]
> `preflight` 部分失败时，`./scripts/run-minimal.sh --yes` 会跳过询问，并仅继续处理本次预检成功的应用；如果没有任何应用通过预检，脚本仍会终止。使用前仍应确认预检报告中的成功应用范围。

受控自动化环境可显式跳过确认：

```bash
./scripts/run-minimal.sh --yes
```

也可按以下方式分别运行本地校验和远程预检：

```bash
uv run app validate --config api.csv --all
uv run app preflight --config api.csv --all
```

确认预检显示的应用、节点和资源规格正确后，对同一批应用执行完整流程：

```bash
uv run app all --config api.csv --all
```

> [!IMPORTANT]
> `https://172.28.xxx.xxx` 和 `CHANGE_ME` 都是占位值，必须分别替换为实际门户根地址和登录用户名。不要在地址后添加 `/sysadmin` 或 `/appform`。

> [!NOTE]
> `validate` 只检查本地配置，不登录、不访问门户，也不会改变应用状态。

> [!WARNING]
> `all --all` 会真实处理 CSV 中所有启用应用。当前 CSV 没有 `enabled` 列，因此每一行都默认启用。

> [!CAUTION]
> `config/portal.ini` 包含明文密码，已被 `.gitignore` 排除。不要提交、发送或共享该文件；安装脚本会把权限设置为仅当前用户可读写。

## 1. 功能范围

工具提供以下命令：

| 命令 | 是否登录 | 功能 |
| --- | --- | --- |
| `validate` | 否 | 检查 CSV、字段类型、默认值和条件字段 |
| `preflight` | 是 | 检查应用 ID、可用节点、资源规格或资源池，不创建应用 |
| `create` | 是 | 创建应用并确认状态为 `offline` |
| `online` | 是 | 将已经存在的应用上线 |
| `offline` | 是 | 将应用下线；必须指定成功结果报告和 `--yes` |
| `authorize` | 是 | 将已经存在的应用授权给部门或其他对象 |
| `delete` | 是 | 先下线再删除应用；必须指定成功结果报告和 `--yes` |
| `all` | 是 | 按顺序执行预检、创建、上线和授权 |

批量执行时只登录一次。默认情况下，一行失败后会继续处理其他应用；使用 `--fail-fast` 可在首个失败后停止。

工具不会覆盖已存在的应用。CSV 内部重复 `appId` 会在读取阶段直接阻止命令；门户中已存在的 `appId` 会在 `preflight`/`create`/`all` 中报告为失败并阻止该行。`appName` 可以重复，修正方式是保留名称并修改唯一的 `appId`。

## 2. 项目结构

```text
.
├── API.md                  # 管理后台接口、参数及实际调用发现
├── README.md               # 本使用说明
├── api.csv                 # 当前应用配置，批量任务的数据源
├── api.xlsx                # 早期整理文件，仅供参考
├── pyproject.toml          # Python 版本、依赖和命令入口
├── uv.lock                 # uv 锁文件，保证依赖版本可复现
├── config/
│   ├── portal.ini          # 本机连接和凭据，自动加载且不会提交
│   └── portal.ini.example  # 可提交的注释模板
├── scripts/setup.sh        # uv、项目文件和依赖环境检查/安装
├── scripts/run-minimal.sh  # 最小指南的一键执行脚本
├── scripts/manage-report-app.sh # 按成功报告下线/删除单个应用
├── src/app_manager/
│   ├── cli.py              # 命令行入口及退出码
│   ├── config.py           # CSV/XLSX 读取、默认值和校验
│   ├── client.py           # 登录、资源解析及 API 请求
│   ├── workflow.py         # 批量工作流及故障恢复
│   └── reporting.py        # 终端表格和文件日志
└── tests/                  # 单元测试和模拟 API 测试
```

运行时会自动创建 `logs/`。`.venv/`、缓存和日志均已加入 `.gitignore`。

## 3. 运行要求

- 可访问实际门户地址的网络环境。
- Python `3.9` 或更高版本。通常不需要手动安装 Python，`uv` 可按项目要求准备解释器。
- 已安装 `uv`。
- 具有应用管理权限的门户账号。
- 正式运行时建议准备内部 CA 证书文件。

项目提供环境准备脚本。首次使用建议执行：

```bash
chmod +x scripts/setup.sh
./scripts/setup.sh
```

脚本会依次：

- 检测操作系统、Shell、项目必要文件和 `curl`。
- 检查 `uv`；缺失时下载并运行 uv 官方安装脚本。
- 根据 `uv.lock` 执行 `uv sync --locked`。
- 检查 Python 版本并验证 `app` 命令入口。

为兼容用户缓存目录不可写的受限环境，脚本默认把 uv 缓存放在系统临时目录的 `app-portal-manager-uv-cache` 中。可在运行前设置 `UV_CACHE_DIR` 覆盖该位置。

只检查、不安装或同步依赖：

```bash
./scripts/setup.sh --check
```

环境脚本会在缺少时从模板创建 `config/portal.ini` 并设置权限为 `600`，但不会读取其中的密码或访问应用门户。uv 官方安装说明：<https://docs.astral.sh/uv/getting-started/installation/>。

> [!TIP]
> 已经安装过依赖时，可先运行 `./scripts/setup.sh --check`，快速确认 `uv`、项目文件和虚拟环境是否就绪。

## 4. 安装项目依赖

进入项目目录：

```bash
cd /path/to/appmanager_v0.2.0
```

根据 `pyproject.toml` 和 `uv.lock` 创建 `.venv` 并安装全部依赖：

```bash
uv sync
```

项目无需手动激活虚拟环境。后续统一使用 `uv run app ...`，`uv` 会自动使用项目的 `.venv`。

验证命令入口：

```bash
uv run app --help
```

如需运行测试：

```bash
uv run pytest -q
```

## 5. 配置门户连接和账号

连接信息不写在 `api.csv` 中。程序启动时自动读取 `config/portal.ini`：

```ini
[portal]
# 门户根地址，不要包含 /sysadmin 或 /appform。
base_url = https://172.28.xxx.xxx

# 门户登录用户名和密码。
username = CHANGE_ME
password = CHANGE_ME

# 内部 CA 绝对路径；留空时使用系统信任库。
ca_bundle =

# 单次 HTTP 请求超时秒数。
timeout = 60

# 仅临时测试时改为 true。
insecure = false
```

首次执行 `scripts/setup.sh` 时，如果配置不存在，会自动复制 `config/portal.ini.example` 生成该文件。也可以手动创建：

```bash
cp config/portal.ini.example config/portal.ini
chmod 600 config/portal.ini
```

| INI 字段 | 是否必需 | 说明 |
| --- | --- | --- |
| `base_url` | 是 | 门户根地址，必须替换 `xxx` |
| `username` | 是 | 登录用户名，必须替换 `CHANGE_ME` |
| `password` | 是 | 登录密码，必须替换 `CHANGE_ME` |
| `ca_bundle` | 否 | 内部 CA 证书绝对路径 |
| `timeout` | 否 | 正整数，默认 `60` 秒 |
| `insecure` | 否 | `true/false`，默认 `false` |

> [!CAUTION]
> `portal.ini` 保存的是明文密码。程序不会把密码写入日志，但无法加密本地配置本身。该文件已加入 `.gitignore`，仍应限制为 `600` 权限并避免通过聊天、邮件或网盘分发。

> [!WARNING]
> `insecure = true` 会关闭 TLS 服务端身份校验，只适合受控网络中的首次测试。正式任务应设置为 `false` 并配置内部 CA。

### 5.1 临时覆盖配置

通常无需设置环境变量。需要临时切换环境时，可使用 `--portal-config` 指向另一份 INI，或通过 `--base-url`、`--username`、`--ca-bundle`、`--timeout`、`--insecure` 覆盖非密码字段：

```bash
uv run app preflight \
  --portal-config config/portal-test.ini \
  --config api.csv \
  --app-id terminal
```

环境变量 `APP_PORTAL_BASE_URL`、`APP_PORTAL_USERNAME`、`APP_PORTAL_PASSWORD`、`APP_PORTAL_CA_BUNDLE`、`APP_PORTAL_TIMEOUT` 和 `APP_PORTAL_INSECURE` 仍兼容自动化平台，但日常使用不需要在终端导入。

配置优先级为：命令行参数 > 环境变量 > `portal.ini` > 内置占位值。密码不提供命令行参数，避免进入 Shell 历史。

### 5.2 运行时配置检查

除 `validate` 外，每个命令都会在读取密码和登录之前执行以下检查：

1. 检查 Base URL 是否为完整的 `http://` 或 `https://` 地址。
2. 拒绝包含账号密码、接口路径、查询参数或片段的地址。
3. 拒绝仍包含 `xxx` 的占位地址。
4. 拒绝仍为 `CHANGE_ME` 的占位用户名或密码。
5. 校验 `timeout` 和 `insecure` 的类型。
6. 请求 `<Base URL>/sysadmin/`，确认网络、TLS 和管理入口可访问。

地址、用户名格式或占位值错误返回退出码 `2`；网络、TLS 或入口不可达返回退出码 `3`。`validate` 是纯本地命令，允许保留占位值且不会执行连通性检查。

## 6. 配置应用数据

默认读取项目根目录的 `api.csv`。第一行为字段名，之后每行代表一个应用。CSV 建议保存为 UTF-8 或 UTF-8 with BOM。

标准 CSV 没有可靠的注释行语法，请不要在 `api.csv` 中加入以 `#` 开头的说明行或额外说明列；它们会被当作应用数据或未知字段。各配置字段的注释和规则统一维护在本节中。

> [!TIP]
> 修改 CSV 后先对目标应用运行 `validate`。使用 `--app-id` 小批量验证，比直接使用 `--all` 更容易定位字段问题。

### 6.1 最小 Linux 单应用示例

```csv
appId,appName,appPath,appOs,resourceComboId
terminal,terminal,/usr/bin/gnome-terminal,linux,2
```

当前实际 `api.csv` 包含 30 列，空白字段会根据字段语义使用默认值、留空或触发条件校验。

### 6.2 核心字段

| CSV 字段 | 是否必需 | 说明 |
| --- | --- | --- |
| `appId` | 是 | 应用唯一 ID；重复 ID 不会覆盖已有应用；可用末尾状态标记派生 Windows 配置 |
| `appName` | 是 | 应用显示名称 |
| `appPath` | 是 | Linux 可执行文件或 Windows 程序的完整路径 |
| `appOs` | 是 | 只能是 `linux` 或 `windows` |
| `appHost` | 条件必需 | 目标节点；为空且只查到一个匹配节点时自动选择 |
| `resourceComboId` | 二选一 | 普通节点的资源规格 ID |
| `resourceComboName` | 二选一 | 普通节点的资源规格名称，优先级高于 ID |
| `idleTime` | 否 | 普通应用的空闲时长回收条件，单位为分钟；会话复用（multiapp）应用填写时表示写入共享资源池的回收策略 |
| `idleCpuThreshold` | 否 | 普通应用的空闲 CPU 阈值，单位为 `%`；会话复用（multiapp）应用填写时表示写入共享资源池的回收策略 |

推荐优先填写 `resourceComboName`，因为不同环境中的规格 ID 可能不同。脚本会实时验证规格是否存在并适用于目标节点。

### 6.3 默认值

| 字段 | CSV 为空时的值 |
| --- | --- |
| `enName` | 使用 `appName` |
| `appType` | `desktop` |
| `appMode` | `app`，即单应用模式 |
| `startType` | `NORMAL` |
| `appPortocol` | `jhapp`，字段名沿用门户接口拼写 |
| `cpuUsage` | `95` |
| `idleTime`、`idleCpuThreshold` | `null`，即不启用对应会话回收条件 |
| Linux `appShell` | `/bin/bash` |
| Linux `appCwd` | `${HOME}` |
| Windows `appCwd` | 从 `appPath` 提取 exe 所在目录，即快捷方式属性中的“起始位置” |
| `dockerParams` | `--shm-size 4G` |
| 布尔开关 | `false`，`enabled` 除外 |
| `enabled` | `true` |

布尔值支持 `true/false`、`yes/no`、`1/0`、`是/否`、`启用/禁用`、`开启/关闭`。其他非空值会在访问 API 前报错。

> [!IMPORTANT]
> Windows 的 `appPath` 应填写完整 exe 路径，例如 `C:\Program Files\App\app.exe`；`appCwd` 必须填写该软件快捷方式“属性 -> 起始位置”中的目录，例如 `C:\Program Files\App`。`appCwd` 为空时脚本会自动取 exe 所在目录；如果填成 exe、cmd、bat 或 com 文件，脚本会在联网前拒绝执行。

> [!NOTE]
> `--all` 会直接批量读取 `api.csv`。有 `enabled` 列时只选择值为 `true` 或空白的行；没有该列时所有行默认启用。需要排除某些应用时，建议增加 `enabled` 列并为对应行填写 `false`。

### 6.4 使用 appId 派生 Windows 状态

应用 ID 可以在基础名称后追加一个或多个状态标记。该规则是本工具的自动化约定，不会改变门户的 `appId` 唯一性规则。状态标记必须连续放在 `appId` 末尾，标记之间的顺序无关：

| appId 末尾标记 | 自动配置 | 额外规则 |
| --- | --- | --- |
| `_multiapp` | `shareSession=true`，启用会话复用 | 仅 Windows；使用 `desktopResourceId`/`desktopResourceName` 资源池，不使用普通节点和规格 |
| `_roaming` | `startType=SANDBOX`，启用应用漫游 | 仅 Windows；空 `sandboxConfig` 使用已验证的默认漫游目录；自定义目录仍可填写 JSON |
| `_realname` | `useRealAccountStart=true`，启用实名启动 | 仅 Windows |

示例：

```text
wordpad_multiapp
wordpad_multiapp_roaming
wordpad_roaming_multiapp
wordpad_realname
wordpad_realname_roaming
wordpad_roaming_realname
```

`multiapp` 和 `realname` 不能同时存在，例如 `wordpad_multiapp_realname` 会在 `validate` 阶段失败。漫游标记只能使用 `roaming`；`romaing` 会在 `validate` 阶段提示拼写错误并阻止执行。

只要 `appId` 包含上述任一状态标记，标记优先于 CSV 的 `shareSession`、`useRealAccountStart`、`startType` 和 `sandboxConfig` 开关。工具会记录被覆盖字段的警告。没有状态标记的旧数据继续按 CSV 字段处理，保持兼容。

`*_multiapp` 未填写资源池时，`preflight` 会查询门户的 Windows 资源池：只有一个候选时自动选择；多个候选时失败并列出“名称（ID）”，此时需在 CSV 填写 `desktopResourceName` 或 `desktopResourceId`。当前已验证门户只有一个候选：`Windows复用会话资源池`（ID `1`）。

`*_multiapp` 在 CSV 中填写 `idleTime` 或 `idleCpuThreshold` 时，`create` / `all` 流程会把对应回收策略写入该应用选定的共享资源池（调用 `modifyDesktopResource`，只覆盖 CSV 显式配置的字段，其余保持资源池当前值）。普通应用的这两个字段仍然只随创建载荷提交，不影响资源池。

> [!NOTE]
> 应用漫游的 `startType=SANDBOX` 只控制创建载荷和 `sandboxConfig`，不要求节点查询传入 `isSandbox=true`。2026-08-17 实测该参数会过滤掉当前所有 Windows 节点；工具会继续从常规 Windows 节点树选择 `appHost`。这不影响漫游配置的提交。

会话复用时工具不会提交 `useRealAccountStart`，因为该值可能由资源池决定；因此会话复用与实名启动的组合由本地校验禁止。

> [!WARNING]
> `*_roaming` 的默认漫游目录为 `C:\Users\%USER%\AppData\Roaming`，并使用 `.cfg`、`.conf`、`.ini`、`.json`、`.xml`、`.yaml` 后缀。不同软件的配置目录可能不同；上线前应在 `preflight` 核对，必要时为该行填写自定义 `sandboxConfig`。

### 6.5 条件字段

- `appMode=desktop` 时必须填写有效的 `desktopType`：`gnome`、`mate`、`xfce`、`jwm` 或 `security`。
- Linux 不允许启用 `shareSession`。
- Windows 启用 `shareSession` 时必须填写 `desktopResourceId` 或 `desktopResourceName`，此时不使用普通节点和资源规格。
- `startType=SANDBOX` 仅支持 Windows，并且必须提供 JSON 对象格式的 `sandboxConfig`。
- `useRealAccountStart` 是实名启动开关。旧列名 `userRealAccountStart` 仍兼容，但日志会提示改名。
- `idleTime`、`idleCpuThreshold` 可分别填写 `0-10000` 的整数；前者单位为分钟，后者在页面中显示为百分比。空白不会启用对应的会话回收条件。普通应用的这两个字段只随创建载荷提交；会话复用（multiapp）应用的这两个字段会在 `create` / `all` 流程写入共享资源池。
- `enabled=false` 的行只在使用 `--all` 时被排除；通过 `--app-id` 明确选择时仍可处理。

### 6.6 上线和授权字段

| 字段 | 为空时的行为 |
| --- | --- |
| `appDep` | 使用登录响应中的 `userDep` |
| `authorizeUseType` | 使用 `dep` |
| `authorizeUseId` | 使用登录响应中的 `departmentName` |

授权接口是否替换应用已有的完整授权集合尚未确认。当前工具每次只提交该应用在 CSV 中指定或默认解析出的单个授权目标。

### 6.7 CSV 校验规则

以下问题会在调用远程 API 前报错：

- 配置文件为空或表头为空。
- 同一文件中出现重复 `appId`。
- `appId` 包含除英文大小写字母、数字或下划线以外的字符。
- 未知字段包含非空值。
- 必填字段缺失。
- 非法布尔值、整数或 JSON。
- `idleTime` 或 `idleCpuThreshold` 不是 `0-10000` 的整数。
- Windows、Linux、桌面模式、会话复用或沙箱字段组合无效。
- `multiapp` 与 `realname` 同时出现在 `appId` 末尾，或状态标记没有连续放在末尾。
- `appPath` 仍包含 `TODO` 或“待确认”等占位内容。

> [!WARNING]
> `appId` 是门户唯一键。遇到重复 ID 时工具不会自动追加序号或 UUID，也不会等待后自动创建，因为这会改变用户提供的目标并可能产生无法追踪的应用。请修改 CSV 后重新运行 `validate`；应用名称可以保持不变。

> [!TIP]
> `appId` 允许的格式为 `[A-Za-z0-9_]+`，例如 `wordpad_realname`、`terminal_xfce`；不允许中文、空格、连字符 `-`、点号 `.` 等字符。

## 7. 推荐操作流程

所有命令都必须显式选择应用：重复使用一个或多个 `--app-id`，或者明确使用 `--all`。程序不允许在没有选择参数时默认处理整份 CSV。

### 第一步：本地校验

本地校验不登录、不访问门户，也不会改变应用状态：

```bash
uv run app validate --config api.csv --app-id terminal
```

一次校验多个应用：

```bash
uv run app validate \
  --config api.csv \
  --app-id terminal \
  --app-id terminal_xfce
```

校验全部 `enabled` 行：

```bash
uv run app validate --config api.csv --all
```

### 第二步：远程预检

预检会登录门户并查询应用 ID、节点和规格，但不创建：

```bash
uv run app preflight --config api.csv --app-id terminal
```

只有在预检通过并确认终端显示的节点、资源规格正确后，才建议执行创建。

> [!IMPORTANT]
> 多节点环境中，工具不会自动猜测目标节点。出现多个候选节点时，应在 CSV 中明确填写 `appHost` 并重新预检。

### 第三步：创建应用

```bash
uv run app create --config api.csv --app-id terminal
```

创建成功时，接口响应必须确认该应用处于 `offline`。创建命令不会自动上线或授权。

### 第四步：上线应用

```bash
uv run app online --config api.csv --app-id terminal
```

### 第五步：授权应用

```bash
uv run app authorize --config api.csv --app-id terminal
```

### 下线和删除应用

下线和删除属于破坏性或状态变更操作，不能使用 `--all`。必须提供某次结果报告，并且目标 `appId` 必须出现在该报告的“成功”记录中。

只下线：

```bash
uv run app offline \
  --config api.csv \
  --app-id terminal_xfce \
  --report reports/app-manager-all-YYYYMMDD-HHMMSS-ffffff.md \
  --yes
```

删除：程序会先确认下线成功，再调用门户删除接口：

```bash
uv run app delete \
  --config api.csv \
  --app-id terminal_xfce \
  --report reports/app-manager-all-YYYYMMDD-HHMMSS-ffffff.md \
  --yes
```

也可以使用交互式脚本，避免手工拼接参数：

```bash
./scripts/manage-report-app.sh offline terminal_xfce reports/app-manager-all-YYYYMMDD-HHMMSS-ffffff.md
./scripts/manage-report-app.sh delete terminal_xfce reports/app-manager-all-YYYYMMDD-HHMMSS-ffffff.md
```

脚本会校验 `appId` 是否属于报告成功列表；删除还要求输入 `DELETE`。

> [!CAUTION]
> `delete` 会永久删除门户中的应用配置。当前工具只允许删除指定成功报告中的应用 ID，仍应在执行前核对报告、CSV 和终端确认信息。不会尝试删除报告外或 CSV 外的应用。

### 一次执行完整流程

预检已经确认无误后，可用 `all` 顺序执行创建、上线和授权：

```bash
uv run app all --config api.csv --app-id terminal
```

批量处理指定应用：

```bash
uv run app all \
  --config api.csv \
  --app-id app_one \
  --app-id app_two
```

处理 CSV 中全部 `enabled` 行：

```bash
uv run app all --config api.csv --all
```

第一次运行一批新数据时，建议分开执行 `validate`、`preflight` 和 `create`，核对结果后再执行 `online` 与 `authorize`。删除或下线时应使用对应的成功报告作为安全边界。

> [!WARNING]
> `--all` 会处理 CSV 中所有 `enabled` 行。执行前应检查 `enabled` 字段，并先使用 `validate --all` 和 `preflight --all` 确认范围。

## 8. 命令行参数

| 参数 | 说明 |
| --- | --- |
| `--config PATH` | CSV 或 XLSX 配置路径，默认 `api.csv` |
| `--portal-config PATH` | 门户 INI 配置路径，默认 `config/portal.ini` |
| `--app-id ID` | 选择一个应用，可重复提供 |
| `--all` | 选择配置中全部 `enabled` 应用；不能与 `--app-id` 同时使用 |
| `--base-url URL` | 覆盖门户地址 |
| `--username NAME` | 覆盖登录用户名 |
| `--ca-bundle PATH` | 内部 CA 文件路径 |
| `--timeout SECONDS` | 单次 HTTP 请求超时，默认 60 秒 |
| `--log-dir PATH` | 日志目录，默认 `logs` |
| `--report-dir PATH` | Markdown《应用处理结果》目录，默认 `reports` |
| `--report PATH` | `offline`/`delete` 的安全范围报告；只接受其中成功的应用 |
| `--yes` | 明确确认 `offline`/`delete` 远程变更 |
| `--fail-fast` | 第一条应用失败后停止整批任务 |
| `--insecure` | 临时覆盖 INI，跳过 TLS 校验 |
| `--secure` | 临时覆盖 INI，强制启用 TLS 校验 |

查看最新参数定义：

```bash
uv run app --help
```

## 9. 日志和结果

终端会显示每个应用的状态、阶段、节点、资源规格和业务说明。每次运行同时生成独立日志：

```text
logs/app-manager-YYYYMMDD-HHMMSS-ffffff.log
```

日志包含：

- 运行 ID、命令、配置路径、Base URL 和选中的应用。
- 每个应用的处理阶段、节点、规格、耗时和结果。
- HTTP 方法、脱敏路径、HTTP 状态码、业务码和服务端错误消息。
- 成功、跳过、失败数量汇总。
- 创建后上线失败或上线后授权失败时的恢复命令。

日志不会记录明文密码、RSA 密文、Cookie、Token、Session ID 或完整登录响应。不要在 CSV、命令参数或手工日志中写入密码。

> [!NOTE]
> 创建后上线失败或上线后授权失败时，日志会给出可恢复命令。应用不会因为后续阶段失败而被自动删除。

每次产生应用处理结果时，还会保存便于人工查看的 Markdown 报告。文件名和标题会明确标识执行阶段：

```text
reports/app-manager-validate-YYYYMMDD-HHMMSS-ffffff.md
reports/app-manager-preflight-YYYYMMDD-HHMMSS-ffffff.md
reports/app-manager-all-YYYYMMDD-HHMMSS-ffffff.md
```

报告标题也对应显示“本地校验”“远程预检”或“完整流程”。报告包含命令、配置路径、成功/跳过/失败统计，以及每个应用的阶段、节点、资源规格、耗时、业务说明和可恢复命令。报告与日志使用同一个运行 ID，且同样不记录密码、Cookie、Token 或 Session ID。

> [!IMPORTANT]
> `scripts/run-minimal.sh` 的 `--yes` 会跳过人工确认并直接执行 `all`。仅在 CSV 内容和预检结果已由可靠流程确认时使用。

## 10. 失败恢复和退出码

`all` 可能出现部分成功：

- 创建成功、上线失败：应用会保留在 `offline`，结果和日志提供 `online` 恢复命令。
- 创建并上线成功、授权失败：应用保持在线，但尚未完成目标授权，结果和日志提供 `authorize` 恢复命令。
- 应用 ID 已存在：该行标记为失败并阻止创建，不修改已有配置。可修改 CSV 中的 `appId` 后重新预检。

退出码可用于计划任务和 CI 判断：

| 退出码 | 含义 |
| --- | --- |
| `0` | 全部成功，或只有已存在应用的跳过项 |
| `1` | 至少一条应用处理失败 |
| `2` | CSV、选择参数或其他本地配置错误 |
| `3` | 登录失败或全局连通性失败 |

Shell 示例：

```bash
uv run app preflight --config api.csv --app-id terminal
status=$?
echo "app 命令退出码: ${status}"
```

## 11. 常见问题

### 提示 Base URL 仍是占位地址

编辑 `config/portal.ini` 的 `base_url`，将所有 `xxx` 替换为实际门户地址。只填写门户根地址，不要附加 `/sysadmin` 或 `/appform`。

### 连通性检查失败

先确认当前主机位于可访问门户的网络中，再检查地址、端口、TLS 证书和内部 CA。远程命令会在登录前访问 `<Base URL>/sysadmin/`，失败时返回退出码 `3` 并写入日志。

### 登录返回 HTTP 403

确认 Base URL 已替换为实际门户根地址且没有添加 `/sysadmin`。客户端会自动发送网关要求的 `Origin`、`Referer` 和 `X-Requested-With` 请求头。

### TLS 证书校验失败

正式方案是在 `config/portal.ini` 的 `ca_bundle` 中填写内部 CA 文件路径。确认文件真实存在且当前用户可读。`insecure = true` 只能用于临时排查。

### `appHost` 为空且提示存在多个节点

程序不会猜测目标节点。根据错误中列出的候选值，在对应 CSV 行填写 `appHost`，然后重新执行 `preflight`。

### 资源规格匹配失败

检查 `resourceComboId` 或 `resourceComboName` 是否存在，以及该规格是否允许用于目标节点。推荐填写规格名称并通过 `preflight` 实时解析。

### 创建接口返回非 JSON

服务端在缺少某些前端默认字段时可能返回 HTML 错误页。当前客户端已经按真实管理页面提交完整载荷；请保留日志中的状态码和错误摘要，并结合 `API.md` 排查平台版本是否发生变化。

## 12. 安全和维护建议

- 不要把密码写入 `api.csv`、README、脚本源码或命令行历史。
- 定期轮换门户密码，并同步更新受权限保护的 `config/portal.ini`。
- 正式任务使用内部 CA，不长期使用 `--insecure`。
- 修改 CSV 后先执行 `validate`，再执行 `preflight`。
- 平台升级后先对单个测试应用执行预检，因为这些接口是管理后台内部接口，不是稳定的公开 API。
- 新增或调整接口时同步维护 `API.md`、客户端模拟测试和真实预检记录。

详细接口路径、请求格式和真实平台差异见 [API.md](API.md)。
