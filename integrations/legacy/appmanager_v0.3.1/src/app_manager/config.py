"""读取应用数据，并执行安全的门户和应用配置校验。"""

from __future__ import annotations

import configparser
import csv
import json
import ntpath
import re
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Iterable, Mapping, Optional, Union
from urllib.parse import urlsplit

from openpyxl import load_workbook


# 这是不可路由的占位模板；访问网络前必须配置真实门户地址。
DEFAULT_BASE_URL = "https://172.28.xxx.xxx"
DEFAULT_USERNAME = "CHANGE_ME"
DEFAULT_PORTAL_CONFIG_PATH = Path("config/portal.ini")
PORTAL_CONFIG_KEYS = {
    "base_url",
    "username",
    "password",
    "ca_bundle",
    "timeout",
    "insecure",
}

CSV_FIELDS = {
    # 明确维护允许字段，防止 CSV 拼写错误的非空列被静默忽略。
    "appId",
    "appName",
    "appPath",
    "enName",
    "appType",
    "appOs",
    "appStartOpt",
    "appStartPrefix",
    "appStartSuffix",
    "appCwd",
    "appHost",
    "resourceComboId",
    "resourceComboName",
    "enableSelectStartParams",
    "appMode",
    "desktopType",
    "appShell",
    "startType",
    "appPortocol",
    "cpuUsage",
    "idleTime",
    "idleCpuThreshold",
    "isDocker",
    "dockerImage",
    "dockerParams",
    "useGpu",
    "useVulkan",
    "shareSession",
    "desktopResourceId",
    "desktopResourceName",
    "userRealAccountStart",
    "useRealAccountStart",
    "sandboxConfig",
    "enabled",
    "appDep",
    "authorizeUseType",
    "authorizeUseId",
}

# appId 末尾的保留状态标记。状态标记顺序无关，但必须连续放在基础应用名之后。
APP_ID_VARIANTS = frozenset({"multiapp", "roaming", "realname"})
APP_ID_INVALID_VARIANTS = {"romaing": "roaming"}
APP_ID_VARIANT_LABELS = {
    "multiapp": "会话复用",
    "roaming": "应用漫游",
    "realname": "实名启动",
}


class ConfigError(ValueError):
    """配置无法被安全解析时抛出的异常。"""


def validate_base_url(base_url: str, *, allow_placeholder: bool = False) -> str:
    """校验并规范化门户根地址。

    API 客户端会自行拼接 ``/sysadmin`` 和 ``/appform`` 路径，因此配置值
    必须是不包含凭据和路径的 HTTP(S) 源地址。
    """

    normalized = str(base_url).strip().rstrip("/")
    parsed = urlsplit(normalized)
    if parsed.scheme not in {"http", "https"} or not parsed.hostname:
        raise ConfigError("Base URL 必须是完整的 http:// 或 https:// 地址")
    if parsed.username or parsed.password:
        raise ConfigError("Base URL 不能包含用户名或密码")
    if parsed.path not in {"", "/"} or parsed.query or parsed.fragment:
        raise ConfigError("Base URL 只能填写门户根地址，不能包含路径、查询参数或片段")
    if not allow_placeholder and "xxx" in parsed.hostname.lower():
        raise ConfigError(
            "Base URL 仍是占位地址，请填写 portal.ini 的 base_url"
        )
    return normalized


def validate_username(username: str, *, allow_placeholder: bool = False) -> str:
    """在访问门户前拒绝空用户名或未修改的示例用户名。"""

    normalized = str(username).strip()
    if not normalized:
        raise ConfigError("登录用户名不能为空")
    if not allow_placeholder and normalized.upper() == DEFAULT_USERNAME:
        raise ConfigError("登录用户名仍是占位值，请填写 portal.ini 的 username")
    return normalized


def validate_password(password: str, *, allow_placeholder: bool = False) -> str:
    """要求每个远程命令都配置登录密码。"""

    value = str(password)
    if not value:
        raise ConfigError("登录密码不能为空")
    if not allow_placeholder and value == "CHANGE_ME":
        raise ConfigError("登录密码仍是占位值，请填写 portal.ini 的 password")
    return value


def _text(value: Any, default: str = "") -> str:
    if value is None:
        return default
    text = str(value).strip()
    return text if text else default


def _strip_wrapping_quotes(value: str) -> str:
    """去除路径两端成对的单双引号。"""

    if len(value) >= 2 and value[0] == value[-1] and value[0] in {'"', "'"}:
        return value[1:-1].strip()
    return value


def _windows_start_in(path: str) -> str:
    """根据 Windows 可执行文件路径推导快捷方式的“起始位置”。"""

    normalized = _strip_wrapping_quotes(path.strip()).replace("/", "\\")
    directory = ntpath.dirname(normalized)
    return ntpath.normpath(directory) if directory else ""


def _normalize_windows_directory(path: str) -> str:
    """规范化用户填写的 Windows“起始位置”，保留盘符根目录。"""

    normalized = _strip_wrapping_quotes(path.strip()).replace("/", "\\")
    return ntpath.normpath(normalized) if normalized else ""


def _looks_like_windows_executable(path: str) -> bool:
    """判断工作路径是否被误填成了 Windows 可执行文件。"""

    normalized = _strip_wrapping_quotes(path.strip()).lower()
    return ntpath.splitext(normalized)[1] in {".exe", ".com", ".bat", ".cmd"}


def _optional_bool(value: Any) -> Optional[bool]:
    if value is None or str(value).strip() == "":
        return None
    if isinstance(value, bool):
        return value
    if isinstance(value, (int, float)):
        return value != 0
    normalized = str(value).strip().lower()
    if normalized in {"true", "yes", "y", "1", "是", "启用", "开启"}:
        return True
    if normalized in {"false", "no", "n", "0", "否", "禁用", "关闭"}:
        return False
    raise ConfigError(f"无法识别布尔值: {value!r}")


def _bool(value: Any, default: bool = False) -> bool:
    parsed = _optional_bool(value)
    return default if parsed is None else parsed


def _optional_int(value: Any, field_name: str) -> Optional[int]:
    if value is None or str(value).strip() == "":
        return None
    try:
        return int(str(value).strip())
    except ValueError as exc:
        raise ConfigError(f"{field_name} 必须是整数: {value!r}") from exc


def _json_object(value: Any, field_name: str) -> Optional[dict[str, Any]]:
    if value is None or str(value).strip() == "":
        return None
    if isinstance(value, dict):
        return value
    try:
        parsed = json.loads(str(value))
    except json.JSONDecodeError as exc:
        raise ConfigError(f"{field_name} 必须是 JSON 对象") from exc
    if not isinstance(parsed, dict):
        raise ConfigError(f"{field_name} 必须是 JSON 对象")
    return parsed


def _parse_app_id_variants(app_id: str) -> tuple[frozenset[str], list[str]]:
    """解析 appId 末尾的状态标记，并保证其顺序无关且可审计。"""

    if not app_id:
        return frozenset(), []

    base_segments: list[str] = []
    variants: set[str] = set()
    variant_started = False
    for segment in app_id.split("_"):
        normalized = segment.lower()
        if normalized in APP_ID_INVALID_VARIANTS:
            raise ConfigError(
                f"{app_id}: appId 状态标记 {segment!r} 拼写错误，请使用 "
                f"{APP_ID_INVALID_VARIANTS[normalized]!r}"
            )
        if normalized in APP_ID_VARIANTS:
            if not any(base_segments):
                raise ConfigError(
                    f"{app_id}: appId 必须先包含基础应用名，再追加状态标记"
                )
            variant_started = True
            if normalized in variants:
                raise ConfigError(f"{app_id}: appId 状态标记 {normalized!r} 重复")
            variants.add(normalized)
        elif variant_started:
            raise ConfigError(
                f"{app_id}: 状态标记 multiapp、roaming、realname 必须连续位于 appId 末尾"
            )
        else:
            base_segments.append(segment)

    if {"multiapp", "realname"}.issubset(variants):
        raise ConfigError(f"{app_id}: multiapp 与 realname 不能同时存在")
    return frozenset(variants), []


def _default_roaming_sandbox(app_id: str) -> dict[str, Any]:
    """返回门户页面和 API.md 已验证的 Windows 漫游默认配置。"""

    return {
        "appId": app_id,
        "includePaths": [r"C:\Users\%USER%\AppData\Roaming"],
        "excludePaths": [],
        "excludeFiles": [],
        "profileSuffixes": [".cfg", ".conf", ".ini", ".json", ".xml", ".yaml"],
        "replaceHost": False,
    }


@dataclass(frozen=True)
class PortalSettings:
    """由操作人员维护的门户连接和凭据设置。"""

    base_url: str = DEFAULT_BASE_URL
    username: str = DEFAULT_USERNAME
    password: str = "CHANGE_ME"
    ca_bundle: str = ""
    timeout_seconds: int = 60
    insecure: bool = False


def load_portal_settings(
    path: Path,
    environ: Optional[Mapping[str, str]] = None,
) -> PortalSettings:
    """读取 portal.ini 并应用可选的环境变量覆盖。

    命令行覆盖由 CLI 稍后应用；关闭 ConfigParser 插值，确保包含 ``%``
    的密码按原文读取。
    """

    if not path.exists() or not path.is_file():
        raise ConfigError(
            f"门户配置文件不存在: {path}；请复制 config/portal.ini.example 后填写"
        )

    parser = configparser.ConfigParser(interpolation=None)
    try:
        with path.open("r", encoding="utf-8") as stream:
            parser.read_file(stream)
    except configparser.MissingSectionHeaderError as exc:
        raise ConfigError(f"门户配置文件 {path} 缺少 [portal] 段") from exc
    except (OSError, configparser.Error) as exc:
        raise ConfigError(f"无法读取门户配置文件 {path}: {exc}") from exc

    if not parser.has_section("portal"):
        raise ConfigError(f"门户配置文件 {path} 缺少 [portal] 段")
    section = parser["portal"]
    unknown = sorted(set(section) - PORTAL_CONFIG_KEYS)
    if unknown:
        raise ConfigError(f"门户配置包含未知字段: {', '.join(unknown)}")

    raw_timeout = section.get("timeout", "60").strip() or "60"
    try:
        timeout = int(raw_timeout)
    except ValueError as exc:
        raise ConfigError("portal.ini 的 timeout 必须是正整数") from exc
    if timeout <= 0:
        raise ConfigError("portal.ini 的 timeout 必须是正整数")

    env = environ if environ is not None else {}
    insecure_value = env.get("APP_PORTAL_INSECURE", section.get("insecure", "false"))
    try:
        insecure = _bool(insecure_value, False)
    except ConfigError as exc:
        raise ConfigError(f"portal.ini 的 insecure 配置错误: {exc}") from exc

    env_timeout = env.get("APP_PORTAL_TIMEOUT")
    if env_timeout:
        try:
            timeout = int(env_timeout)
        except ValueError as exc:
            raise ConfigError("APP_PORTAL_TIMEOUT 必须是正整数") from exc
        if timeout <= 0:
            raise ConfigError("APP_PORTAL_TIMEOUT 必须是正整数")

    return PortalSettings(
        base_url=env.get("APP_PORTAL_BASE_URL", section.get("base_url", DEFAULT_BASE_URL)),
        username=env.get("APP_PORTAL_USERNAME", section.get("username", DEFAULT_USERNAME)),
        password=env.get("APP_PORTAL_PASSWORD", section.get("password", "CHANGE_ME")),
        ca_bundle=env.get("APP_PORTAL_CA_BUNDLE", section.get("ca_bundle", "")),
        timeout_seconds=timeout,
        insecure=insecure,
    )


@dataclass(frozen=True)
class PortalConfig:
    base_url: str = DEFAULT_BASE_URL
    timeout_seconds: int = 60
    verify_tls: Union[bool, str] = True


@dataclass
class AppConfig:
    """从一行 CSV 或 XLSX 数据生成的规范化应用配置。"""

    app_id: str
    app_name: str
    app_path: str
    app_os: str
    id_variants: frozenset[str] = field(default_factory=frozenset)
    en_name: str = ""
    app_type: str = "desktop"
    app_start_opt: str = ""
    app_start_prefix: str = ""
    app_start_suffix: str = ""
    app_cwd: str = ""
    app_host: str = ""
    resource_combo_id: Optional[int] = None
    resource_combo_name: str = ""
    enable_select_start_params: int = 0
    app_mode: str = "app"
    desktop_type: str = ""
    app_shell: str = ""
    start_type: str = "NORMAL"
    app_protocol: str = "jhapp"
    cpu_usage: str = "95"
    # 会话回收策略：空值表示不启用相应回收条件。
    idle_time: Optional[int] = None
    idle_cpu_threshold: Optional[int] = None
    is_docker: bool = False
    docker_image: str = ""
    docker_params: str = ""
    use_gpu: bool = False
    use_vulkan: bool = False
    share_session: bool = False
    desktop_resource_id: Optional[int] = None
    desktop_resource_name: str = ""
    use_real_account_start: bool = False
    sandbox_config: Optional[dict[str, Any]] = None
    enabled: bool = True
    app_dep: str = ""
    authorize_use_type: str = ""
    authorize_use_id: str = ""
    warnings: list[str] = field(default_factory=list)

    @property
    def variant_summary(self) -> str:
        """返回按固定顺序展示的 appId 状态说明，便于日志和报告检索。"""

        return ", ".join(
            APP_ID_VARIANT_LABELS[name]
            for name in ("multiapp", "roaming", "realname")
            if name in self.id_variants
        )

    @classmethod
    def from_mapping(cls, row: Mapping[str, Any], row_number: int) -> "AppConfig":
        """处理字段别名，并应用与页面兼容的默认值。"""

        unknown = [
            str(name) if name is not None else "<无表头列>"
            for name, value in row.items()
            if name not in CSV_FIELDS and _text(value)
        ]
        if unknown:
            raise ConfigError(
                f"第 {row_number} 行包含未知的非空字段: {', '.join(sorted(unknown))}"
            )

        warnings: list[str] = []
        app_id = _text(row.get("appId"))
        id_variants, id_variant_warnings = _parse_app_id_variants(app_id)
        warnings.extend(id_variant_warnings)
        old_real_name = _text(row.get("userRealAccountStart"))
        new_real_name = _text(row.get("useRealAccountStart"))
        if old_real_name:
            warnings.append(
                "CSV 列 userRealAccountStart 已兼容，建议改为 useRealAccountStart"
            )
        if old_real_name and new_real_name and old_real_name != new_real_name:
            raise ConfigError(
                f"第 {row_number} 行的 userRealAccountStart 与 useRealAccountStart 冲突"
            )

        app_os = _text(row.get("appOs")).lower()
        app_name = _text(row.get("appName"))
        app_path = _text(row.get("appPath"))
        resource_combo_id = _optional_int(
            row.get("resourceComboId"), "resourceComboId"
        )
        idle_time = _optional_int(row.get("idleTime"), "idleTime")
        idle_cpu_threshold = _optional_int(
            row.get("idleCpuThreshold"), "idleCpuThreshold"
        )
        resource_combo_name = _text(row.get("resourceComboName"))
        desktop_resource_id = _optional_int(
            row.get("desktopResourceId"), "desktopResourceId"
        )
        desktop_resource_name = _text(row.get("desktopResourceName"))
        raw_share_session = _optional_bool(row.get("shareSession"))
        raw_real_account_start = _optional_bool(
            new_real_name if new_real_name else old_real_name
        )
        raw_start_type = _text(row.get("startType")).upper()
        raw_sandbox_config = _json_object(row.get("sandboxConfig"), "sandboxConfig")

        # appId 带状态标记时，标记优先于同类 CSV 开关。这样同一基础应用
        # 的多个变体只需修改 appId，避免 CSV 字段与名称表达相互矛盾。
        if id_variants:
            expected_share_session = "multiapp" in id_variants
            expected_real_account_start = "realname" in id_variants
            expected_start_type = "SANDBOX" if "roaming" in id_variants else "NORMAL"
            if (
                raw_share_session is not None
                and raw_share_session != expected_share_session
            ):
                warnings.append(
                    f"{app_id}: appId 状态标记优先，已忽略 CSV shareSession={raw_share_session}"
                )
            if (
                raw_real_account_start is not None
                and raw_real_account_start != expected_real_account_start
            ):
                warnings.append(
                    f"{app_id}: appId 状态标记优先，已忽略 CSV useRealAccountStart={raw_real_account_start}"
                )
            if raw_start_type and raw_start_type != expected_start_type:
                warnings.append(
                    f"{app_id}: appId 状态标记优先，已忽略 CSV startType={raw_start_type}"
                )
            if "roaming" in id_variants:
                sandbox_config = raw_sandbox_config or _default_roaming_sandbox(app_id)
                if raw_sandbox_config is None:
                    warnings.append(
                        f"{app_id}: 已按 roaming 标记使用默认应用漫游配置；"
                        "如需指定目录，请填写 sandboxConfig"
                    )
            else:
                sandbox_config = None
                if raw_sandbox_config is not None:
                    warnings.append(
                        f"{app_id}: appId 未包含 roaming，已忽略 CSV sandboxConfig"
                    )
            if "multiapp" in id_variants and (resource_combo_id or resource_combo_name):
                warnings.append(
                    f"{app_id}: 会话复用由资源池决定，已忽略 CSV resourceComboId/resourceComboName"
                )
            share_session = expected_share_session
            use_real_account_start = expected_real_account_start
            start_type = expected_start_type
        else:
            share_session = (
                False if raw_share_session is None else raw_share_session
            )
            use_real_account_start = (
                False
                if raw_real_account_start is None
                else raw_real_account_start
            )
            start_type = raw_start_type or "NORMAL"
            sandbox_config = raw_sandbox_config

        app_cwd = _text(row.get("appCwd"))
        if app_os == "windows" and app_cwd:
            app_cwd = _normalize_windows_directory(app_cwd)
        if not app_cwd:
            if app_os == "linux":
                app_cwd = "${HOME}"
            elif app_os == "windows" and app_path:
                app_cwd = _windows_start_in(app_path)

        return cls(
            app_id=app_id,
            app_name=app_name,
            app_path=app_path,
            app_os=app_os,
            id_variants=id_variants,
            en_name=_text(row.get("enName"), app_name),
            app_type=_text(row.get("appType"), "desktop").lower(),
            app_start_opt=_text(row.get("appStartOpt")),
            app_start_prefix=_text(row.get("appStartPrefix")),
            app_start_suffix=_text(row.get("appStartSuffix")),
            app_cwd=app_cwd,
            app_host=_text(row.get("appHost")),
            resource_combo_id=resource_combo_id,
            resource_combo_name=resource_combo_name,
            enable_select_start_params=(
                _optional_int(
                    row.get("enableSelectStartParams"), "enableSelectStartParams"
                )
                or 0
            ),
            app_mode=_text(row.get("appMode"), "app").lower(),
            desktop_type=_text(row.get("desktopType")).lower(),
            app_shell=_text(
                row.get("appShell"), "/bin/bash" if app_os == "linux" else ""
            ),
            start_type=start_type,
            app_protocol=_text(row.get("appPortocol"), "jhapp"),
            cpu_usage=_text(row.get("cpuUsage"), "95"),
            idle_time=idle_time,
            idle_cpu_threshold=idle_cpu_threshold,
            is_docker=_bool(row.get("isDocker"), False),
            docker_image=_text(row.get("dockerImage")),
            docker_params=_text(row.get("dockerParams"), "--shm-size 4G"),
            use_gpu=_bool(row.get("useGpu"), False),
            use_vulkan=_bool(row.get("useVulkan"), False),
            share_session=share_session,
            desktop_resource_id=desktop_resource_id,
            desktop_resource_name=desktop_resource_name,
            use_real_account_start=use_real_account_start,
            sandbox_config=sandbox_config,
            enabled=_bool(row.get("enabled"), True),
            app_dep=_text(row.get("appDep")),
            authorize_use_type=_text(row.get("authorizeUseType")),
            authorize_use_id=_text(row.get("authorizeUseId")),
            warnings=warnings,
        )

    def validate(self) -> None:
        """不访问 API，校验必填字段和条件字段组合。"""

        missing = [
            name
            for name, value in (
                ("appId", self.app_id),
                ("appName", self.app_name),
                ("appPath", self.app_path),
                ("appOs", self.app_os),
            )
            if not value
        ]
        if missing:
            raise ConfigError(
                f"{self.app_id or '<未知应用>'} 缺少字段: {', '.join(missing)}"
            )
        if not re.fullmatch(r"[A-Za-z0-9_]+", self.app_id):
            raise ConfigError(
                f"{self.app_id}: appId 只能包含英文大小写字母、数字和下划线（A-Z、a-z、0-9、_）"
            )
        if self.app_os not in {"linux", "windows"}:
            raise ConfigError(f"{self.app_id}: appOs 必须是 linux 或 windows")
        # 门户页面允许为两个回收条件分别填写 0 到 10000 的整数；空值
        # 表示该条件未启用，不能被默认值意外替换为 0。
        for field_name, value in (
            ("idleTime", self.idle_time),
            ("idleCpuThreshold", self.idle_cpu_threshold),
        ):
            if value is not None and not 0 <= value <= 10000:
                raise ConfigError(
                    f"{self.app_id}: {field_name} 必须是 0 到 10000 的整数，留空表示不启用"
                )
        # 会话复用(multiapp)时，CSV 中的 idleTime / idleCpuThreshold 表示
        # 需要对共享资源池设置的会话回收策略，由创建流程通过
        # modifyDesktopResource 接口写回资源池，而不是拒绝该配置。
        if self.share_session and self.use_real_account_start:
            raise ConfigError(f"{self.app_id}: 会话复用与实名启动不能同时启用")
        if self.use_real_account_start and self.app_os != "windows":
            raise ConfigError(f"{self.app_id}: 实名启动仅支持 Windows 应用")
        if self.app_os == "windows":
            if not self.app_cwd:
                raise ConfigError(
                    f"{self.app_id}: 无法从 appPath 推导 Windows 工作路径，"
                    "请填写快捷方式属性中的‘起始位置’"
                )
            if _looks_like_windows_executable(self.app_cwd):
                raise ConfigError(
                    f"{self.app_id}: appCwd 必须是 Windows 快捷方式的‘起始位置’目录，"
                    "不能填写 exe 或脚本文件路径"
                )
        if "待确认" in self.app_path or "TODO" in self.app_path.upper():
            raise ConfigError(f"{self.app_id}: appPath 仍是占位值")
        if self.app_type != "desktop":
            raise ConfigError(f"{self.app_id}: 当前仅支持 appType=desktop")
        if self.app_mode not in {"app", "desktop"}:
            raise ConfigError(f"{self.app_id}: appMode 必须是 app 或 desktop")
        if self.app_mode == "desktop" and self.desktop_type not in {
            "gnome", "mate", "xfce", "jwm", "security"
        }:
            raise ConfigError(f"{self.app_id}: 桌面模式必须提供有效 desktopType")
        if self.app_os == "linux" and self.share_session:
            raise ConfigError(f"{self.app_id}: Linux 不支持 shareSession")
        if self.app_os == "linux" and self.app_shell not in {"/bin/bash", "/bin/csh"}:
            raise ConfigError(f"{self.app_id}: Linux appShell 必须是 /bin/bash 或 /bin/csh")
        if self.start_type not in {"NORMAL", "SANDBOX"}:
            raise ConfigError(f"{self.app_id}: startType 必须是 NORMAL 或 SANDBOX")
        if self.start_type == "SANDBOX":
            if self.app_os != "windows" or not self.sandbox_config:
                raise ConfigError(
                    f"{self.app_id}: SANDBOX 仅适用于 Windows 且必须提供 sandboxConfig"
                )
            sandbox_app_id = self.sandbox_config.get("appId")
            if sandbox_app_id and sandbox_app_id != self.app_id:
                raise ConfigError(f"{self.app_id}: sandboxConfig.appId 与 appId 不一致")
        elif self.sandbox_config:
            raise ConfigError(f"{self.app_id}: 提供 sandboxConfig 时 startType 必须为 SANDBOX")
        if (
            self.share_session
            and "multiapp" not in self.id_variants
            and not (self.desktop_resource_id or self.desktop_resource_name)
        ):
            raise ConfigError(f"{self.app_id}: 会话复用必须提供 Windows 资源池 ID 或名称")
        if not self.share_session and not (
            self.resource_combo_id or self.resource_combo_name
        ):
            raise ConfigError(f"{self.app_id}: 必须提供资源规格 ID 或名称")


@dataclass
class ConfigSet:
    """全部解析行以及显式的 CLI 选择策略。"""

    apps: list[AppConfig]

    def select(self, app_ids: list[str], select_all: bool) -> list[AppConfig]:
        if select_all:
            selected = [app for app in self.apps if app.enabled]
            if not selected:
                raise ConfigError("CSV 中没有启用的应用")
            return selected
        if not app_ids:
            raise ConfigError("必须指定至少一个 --app-id，或显式使用 --all")
        requested = list(dict.fromkeys(app_ids))
        by_id = {app.app_id: app for app in self.apps}
        missing = [app_id for app_id in requested if app_id not in by_id]
        if missing:
            raise ConfigError(f"CSV 中没有 appId: {', '.join(missing)}")
        return [by_id[app_id] for app_id in requested]


def _read_csv(path: Path) -> list[dict[str, Any]]:
    with path.open("r", encoding="utf-8-sig", newline="") as stream:
        reader = csv.DictReader(stream)
        if not reader.fieldnames:
            raise ConfigError("CSV 缺少表头")
        if any(not _text(name) for name in reader.fieldnames):
            raise ConfigError("CSV 表头包含空列名")
        return [
            dict(row)
            for row in reader
            if any(_text(value) for value in row.values())
        ]


def _read_xlsx(path: Path) -> list[dict[str, Any]]:
    workbook = load_workbook(path, read_only=True, data_only=True)
    sheet = workbook["应用清单"] if "应用清单" in workbook.sheetnames else workbook.active
    rows = list(sheet.iter_rows(values_only=True))
    if not rows:
        raise ConfigError("Excel 没有数据")
    headers = [_text(value) for value in rows[0]]
    if not all(headers):
        raise ConfigError("Excel 表头包含空列名")
    return [
        dict(zip(headers, row))
        for row in rows[1:]
        if any(_text(value) for value in row)
    ]


def load_config(path: Path) -> ConfigSet:
    """读取 CSV/XLSX，并在一条消息中汇总所有行解析错误。"""

    if not path.exists() or path.stat().st_size == 0:
        raise ConfigError(f"配置文件不存在或为空: {path}")
    try:
        rows = _read_csv(path) if path.suffix.lower() == ".csv" else _read_xlsx(path)
    except ConfigError:
        raise
    except Exception as exc:
        raise ConfigError(f"无法读取配置文件 {path}: {exc}") from exc
    if not rows:
        raise ConfigError("配置文件没有应用数据")

    apps: list[AppConfig] = []
    errors: list[str] = []
    for index, row in enumerate(rows, start=2):
        try:
            apps.append(AppConfig.from_mapping(row, index))
        except ConfigError as exc:
            errors.append(str(exc))
    if errors:
        raise ConfigError("; ".join(errors))

    ids = [app.app_id for app in apps if app.app_id]
    duplicates = sorted({app_id for app_id in ids if ids.count(app_id) > 1})
    if duplicates:
        raise ConfigError(f"CSV 中 appId 重复: {', '.join(duplicates)}")
    return ConfigSet(apps=apps)
