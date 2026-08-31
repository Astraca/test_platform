import os
import tomllib
from dataclasses import dataclass
from pathlib import Path

from dotenv import load_dotenv


class ConfigError(RuntimeError):
    """Raised when required runtime configuration is missing."""


@dataclass(frozen=True)
class Config:
    base_url: str
    login_url: str
    portal_url: str
    username: str
    password: str
    target_app: str
    width: int = 1920
    height: int = 1080
    target_app_x: int | None = None
    target_app_y: int | None = None
    monitor_interval_ms: int = 1000
    ssh_nodes: tuple[dict[str, object], ...] = ()
    ssh_connect_timeout_sec: int = 10

    @classmethod
    def from_env(cls) -> "Config":
        load_dotenv()
        config_path = Path(os.environ.get("CONFIG_FILE", "config.toml"))
        toml_config = (
            tomllib.loads(config_path.read_text(encoding="utf-8"))
            if config_path.exists()
            else {}
        )
        platform = toml_config.get("platform", {})
        display = toml_config.get("display", {})
        monitor = toml_config.get("monitor", {})
        proxy = toml_config.get("proxy", {})
        ssh = toml_config.get("ssh", {})
        values = {key: os.environ.get(key, platform.get(key.lower(), "")) for key in (
            "BASE_URL", "LOGIN_URL", "PORTAL_URL", "APP_USERNAME", "APP_PASSWORD", "TARGET_APP"
        )}
        missing = [key for key, value in values.items() if not value]
        if missing:
            raise ConfigError("Missing configuration values: " + ", ".join(missing))
        if proxy.get("server"):
            if not os.environ.get("CHROME_PROXY_SERVER"):
                os.environ["CHROME_PROXY_SERVER"] = str(proxy["server"])
        else:
            # Prevent a stale process environment from re-enabling the proxy
            # when the project configuration explicitly disables it.
            os.environ.pop("CHROME_PROXY_SERVER", None)
        if "ignore_cert_errors" in proxy and not os.environ.get("CHROME_IGNORE_CERT_ERRORS"):
            os.environ["CHROME_IGNORE_CERT_ERRORS"] = "1" if proxy["ignore_cert_errors"] else "0"
        interval_ms = int(os.environ.get("MONITOR_INTERVAL_MS", monitor.get("interval_ms", 1000)))
        if interval_ms <= 0:
            raise ConfigError("monitor.interval_ms must be greater than zero")
        x = os.environ.get("TARGET_APP_X")
        y = os.environ.get("TARGET_APP_Y")
        return cls(values["BASE_URL"], values["LOGIN_URL"], values["PORTAL_URL"],
                   values["APP_USERNAME"], values["APP_PASSWORD"], values["TARGET_APP"],
                   int(os.environ.get("DISPLAY_WIDTH", display.get("width", "1920"))),
                   int(os.environ.get("DISPLAY_HEIGHT", display.get("height", "1080"))),
                   int(x) if x else None, int(y) if y else None,
                   interval_ms,
                   tuple(ssh.get("nodes", ())),
                   int(ssh.get("connect_timeout_sec", 10)))
