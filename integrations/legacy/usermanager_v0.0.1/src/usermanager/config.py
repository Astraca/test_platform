from __future__ import annotations

import configparser
import os
import ssl
from dataclasses import dataclass
from pathlib import Path
from urllib.parse import urlsplit

from .errors import ConfigurationError


DEFAULT_PORTAL_CONFIG_PATH = Path("config/portal.ini")
DEFAULT_ROLE_CATALOG_PATH = Path("config/roles.csv")
DEFAULT_INPUT_PATH = Path("input/user.csv")
DEFAULT_DEPARTMENT_CATALOG_PATH = Path("config/portal_departments.json")
DEFAULT_REPORT_DIR = Path("reports")
DEFAULT_LOG_DIR = Path("logs")
DEFAULT_METADATA_DIR = Path("config")
DEFAULT_ROLE_CATALOG_HISTORY_PATH = Path("config/role_catalog_history.json")
DEFAULT_USERNAME = "CHANGE_ME"
REQUIRED_PORTAL_KEYS = {"base_url", "username", "password"}


@dataclass(frozen=True)
class PortalConfig:
    base_url: str
    username: str
    password: str
    ca_bundle: str = ""
    timeout: int = 60
    insecure: bool = False

    @property
    def sysadmin_url(self) -> str:
        return self.base_url.rstrip("/") + "/sysadmin"

    @property
    def appform_url(self) -> str:
        return self.base_url.rstrip("/") + "/appform"

    def ssl_context(self) -> ssl.SSLContext:
        if self.insecure:
            return ssl._create_unverified_context()
        return ssl.create_default_context(cafile=self.ca_bundle or None)


def _bool_value(value: str) -> bool:
    return value.strip().lower() in {"1", "true", "yes", "on"}


def validate_base_url(value: str) -> str:
    normalized = str(value or "").strip().rstrip("/")
    parsed = urlsplit(normalized)
    if parsed.scheme not in {"http", "https"} or not parsed.hostname:
        raise ConfigurationError("base_url 必须是完整的 http:// 或 https:// 地址")
    if parsed.username or parsed.password:
        raise ConfigurationError("base_url 不能包含用户名或密码")
    if parsed.path not in {"", "/"} or parsed.query or parsed.fragment:
        raise ConfigurationError("base_url 只能填写门户根地址，不能包含路径、查询参数或片段")
    if "xxx" in parsed.hostname.lower() or "change_me" in normalized.lower():
        raise ConfigurationError("base_url 仍是占位地址，请填写真实门户地址")
    return normalized


def validate_username(value: str) -> str:
    normalized = str(value or "").strip()
    if not normalized:
        raise ConfigurationError("username 不能为空")
    if normalized.upper() == DEFAULT_USERNAME:
        raise ConfigurationError("username 仍是占位值，请填写真实门户用户名")
    return normalized


def validate_password(value: str) -> str:
    password = str(value or "")
    if not password:
        raise ConfigurationError("password 不能为空")
    if password == DEFAULT_USERNAME:
        raise ConfigurationError("password 仍是占位值，请填写真实门户密码")
    return password


def load_config(path: str | Path) -> PortalConfig:
    source = Path(path)
    # 门户密码可能包含 `%`，不能让 ConfigParser 把它当作插值语法。
    parser = configparser.ConfigParser(interpolation=None)
    if not source.is_file():
        raise ConfigurationError("配置文件不存在: {}；请复制 config/portal.ini.example 后填写".format(source))
    try:
        parser.read(source, encoding="utf-8")
    except (OSError, configparser.Error) as exc:
        raise ConfigurationError("无法读取配置文件 {}: {}".format(source, exc)) from exc
    if not parser.has_section("portal"):
        raise ConfigurationError("配置文件 {} 缺少 [portal] 段".format(source))
    section = parser["portal"]
    missing = sorted(REQUIRED_PORTAL_KEYS - set(section))
    if missing:
        raise ConfigurationError("配置文件缺少必填字段: {}".format(", ".join(missing)))
    values = parser["portal"] if parser.has_section("portal") else {}
    base_url = os.environ.get("USERMANAGER_BASE_URL", values.get("base_url", "")).strip()
    username = os.environ.get("USERMANAGER_USERNAME", values.get("username", "")).strip()
    password = os.environ.get("USERMANAGER_PASSWORD", values.get("password", ""))
    ca_bundle = os.environ.get("USERMANAGER_CA_BUNDLE", values.get("ca_bundle", "")).strip()
    timeout_value = os.environ.get("USERMANAGER_TIMEOUT", values.get("timeout", "60"))
    insecure = _bool_value(os.environ.get("USERMANAGER_INSECURE", values.get("insecure", "false")))
    if not base_url or not username or not password:
        raise ConfigurationError("portal 配置必须包含 base_url、username 和 password")
    try:
        timeout = int(timeout_value)
    except ValueError as exc:
        raise ConfigurationError("timeout 必须为整数") from exc
    if timeout <= 0:
        raise ConfigurationError("timeout 必须大于 0")
    return PortalConfig(
        validate_base_url(base_url),
        validate_username(username),
        validate_password(password),
        ca_bundle,
        timeout,
        insecure,
    )
