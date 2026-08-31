"""访问门户 AppForm 和 Sysadmin 接口的认证 HTTP 客户端。"""

from __future__ import annotations

import base64
import logging
from dataclasses import dataclass
from typing import Any, Mapping, Optional, Union

import requests
import urllib3
from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric import padding

from .config import AppConfig, PortalConfig, validate_base_url


PUBLIC_KEY_DER_BASE64 = (
    "MIIBIjANBgkqhkiG9w0BAQEFAAOCAQ8AMIIBCgKCAQEAhyGbxiGnZ4wxYFq6m7KFp5SH"
    "Of/5io9nZanE2XkRLbSqfO+JjXO1KxXwI/eNYOYkt3nCW9iscJCsBOL+0VgN9k5PEk+"
    "HOa4RNGfjM2fBF1Z9piDf9g1IRiKBsIPxcH+W1Jt9da3nCtdMh92JB3kwyq6wDbA2fw"
    "I45som+cqiCr3PCmbA//mDGGnl8SSJqsr7doyyzRWkjdzew8xk/1RfoSCY92OvT+t3Yk"
    "AdPeuFAFhivzG49VJhEWfl/ZKAVVf8L/UVOI4T64pitlnATpcxldJRbyWAXOwtz+e9q4"
    "UwA2L5E/TkPQccCsSLTl4fSIG1ecJBGpb5YSy47yROcYVHeQIDAQAB"
)


class PortalError(RuntimeError):
    """门户拒绝操作时抛出的异常。"""


class AppExistsError(PortalError):
    """请求的应用 ID 已存在时抛出的异常。"""


@dataclass(frozen=True)
class LoginContext:
    user_dep: str
    department_name: str


@dataclass(frozen=True)
class ResolvedApp:
    app: AppConfig
    payload: dict[str, Any]
    host: str
    resource_label: str


def encrypt_password(password: str) -> str:
    """使用与管理后台一致的方式加密登录密码。"""

    public_key = serialization.load_der_public_key(base64.b64decode(PUBLIC_KEY_DER_BASE64))
    encrypted = public_key.encrypt(password.encode("utf-8"), padding.PKCS1v15())
    return base64.b64encode(encrypted).decode("ascii")


class PortalClient:
    def __init__(
        self,
        config: PortalConfig,
        *,
        verify_tls: Optional[Union[bool, str]] = None,
        session: Optional[requests.Session] = None,
        logger: Optional[logging.Logger] = None,
    ) -> None:
        # 网络客户端不能使用文档中的 xxx 占位地址，避免误请求无效目标。
        self.base_url = validate_base_url(config.base_url)
        self.timeout = config.timeout_seconds
        self.session = session or requests.Session()
        self.session.verify = config.verify_tls if verify_tls is None else verify_tls
        self.session.headers.update(
            {
                "Accept": "application/json",
                "Origin": self.base_url,
                "Referer": f"{self.base_url}/sysadmin/",
                "X-Requested-With": "XMLHttpRequest",
            }
        )
        if self.session.verify is False:
            urllib3.disable_warnings(urllib3.exceptions.InsecureRequestWarning)
        self.logger = logger or logging.getLogger("app_manager")
        self._resource_cache: Optional[Mapping[str, Any]] = None
        self._connectivity_checked = False

    def _url(self, path: str) -> str:
        return f"{self.base_url}/{path.lstrip('/')}"

    def _request(self, method: str, path: str, **kwargs: Any) -> requests.Response:
        """发送一条已脱敏并记录日志的请求，同时检查 HTTP 成功状态。"""

        try:
            response = self.session.request(
                method, self._url(path), timeout=self.timeout, **kwargs
            )
            self.logger.info(
                "HTTP method=%s path=%s status=%s",
                method,
                path.split("?", 1)[0],
                response.status_code,
            )
            if response.status_code >= 400:
                message = ""
                try:
                    error_payload = response.json()
                    if isinstance(error_payload, dict):
                        message = str(
                            error_payload.get("message")
                            or error_payload.get("errMsg")
                            or ""
                        )
                except ValueError:
                    pass
                detail = f": {message}" if message else ""
                raise PortalError(
                    f"请求失败: {method} {path}: HTTP {response.status_code}{detail}"
                )
            return response
        except PortalError:
            raise
        except (requests.RequestException, OSError) as exc:
            raise PortalError(f"请求失败: {method} {path}: {exc}") from exc

    def _json(self, response: requests.Response, action: str) -> Mapping[str, Any]:
        try:
            payload = response.json()
        except ValueError as exc:
            content_type = response.headers.get("Content-Type", "")
            preview = " ".join(response.text[:200].split())
            self.logger.error(
                "API action=%s nonJson=true finalUrl=%s contentType=%s redirects=%s preview=%r",
                action,
                response.url,
                content_type,
                len(response.history),
                preview,
            )
            raise PortalError(
                f"{action} 返回的不是 JSON (Content-Type={content_type or '未知'})"
            ) from exc
        if not isinstance(payload, dict):
            raise PortalError(f"{action} 返回格式错误")
        return payload

    def _log_business(self, action: str, payload: Mapping[str, Any]) -> None:
        self.logger.info(
            "API action=%s code=%s result=%s message=%s",
            action,
            payload.get("code"),
            payload.get("result"),
            payload.get("message") or payload.get("errMsg") or "",
        )

    def check_connectivity(self) -> None:
        """登录前确认管理入口可访问。"""

        response = self._request("GET", "/sysadmin/")
        self._connectivity_checked = True
        self.logger.info(
            "CONNECTIVITY baseUrl=%s status=reachable httpStatus=%s",
            self.base_url,
            response.status_code,
        )

    def login(self, username: str, password: str) -> LoginContext:
        # 即使库调用者没有显式检查连通性，也要先获取门户要求的初始 Cookie。
        if not self._connectivity_checked:
            self.check_connectivity()
        response = self._request(
            "POST",
            "/appform/ajaxlogin",
            data={
                "username": username,
                "password": encrypt_password(password),
                "desktop": "0",
                "from": "sysadmin",
                "local": "0",
                "locale": "zh_CN",
            },
        )
        payload = self._json(response, "登录")
        self._log_business("login", {"result": payload.get("result")})
        if payload.get("result") != "success":
            raise PortalError(f"登录失败: {payload.get('message') or '未知原因'}")
        entries = payload.get("data") or []
        entry = entries[0] if entries and isinstance(entries[0], dict) else {}
        return LoginContext(
            user_dep=str(entry.get("userDep") or "1"),
            department_name=str(entry.get("departmentName") or "defaultDep"),
        )

    def _resource_data(self) -> Mapping[str, Any]:
        if self._resource_cache is not None:
            return self._resource_cache
        response = self._request(
            "GET", "/sysadmin/appInfoMgt/v1/getAppInfo", params={"appType": "desktop"}
        )
        payload = self._json(response, "查询资源规格")
        self._log_business("getAppInfo", payload)
        if payload.get("code") != 0 or not isinstance(payload.get("data"), dict):
            raise PortalError(f"查询资源规格失败: {payload.get('message') or payload.get('code')}")
        self._resource_cache = payload["data"]
        return self._resource_cache

    def available_hosts(self, app: AppConfig) -> list[str]:
        # ``startType=SANDBOX`` 表示创建后的应用启用漫游配置，并不表示
        # 节点必须属于门户的“沙箱节点”池。当前门户在 isSandbox=true 时
        # 会过滤掉所有普通 Windows 节点，导致漫游应用无法通过预检。
        # 因此，所有非会话复用应用都从常规节点树解析 appHost；漫游配置
        # 仍由创建载荷中的 startType 和 sandboxConfig 表达。
        response = self._request(
            "GET",
            "/appform/apprelease/serverStructure",
            params={
                "os": app.app_os,
                "appId": "",
                "appCwd": app.app_cwd,
                "appPath": app.app_path,
                "appStartOpt": app.app_start_opt,
                "isSandbox": "false",
            },
        )
        payload = self._json(response, "查询可用节点")
        self._log_business("serverStructure", payload)
        if payload.get("success") is not True:
            raise PortalError("查询可用节点失败")
        names: set[str] = set()

        def collect(value: Any) -> None:
            if isinstance(value, list):
                for item in value:
                    collect(item)
            elif isinstance(value, dict):
                if value.get("type") == "host" and value.get("en_name"):
                    names.add(str(value["en_name"]))
                collect(value.get("items"))

        collect(payload.get("data"))
        if not names:
            raise PortalError(f"没有查询到 {app.app_os} 可用节点")
        return sorted(names)

    def resolve_host(self, app: AppConfig) -> str:
        hosts = self.available_hosts(app)
        if app.app_host:
            if app.app_host not in hosts:
                raise PortalError(
                    f"节点 {app.app_host!r} 不可用，可选节点: {', '.join(hosts)}"
                )
            return app.app_host
        if len(hosts) != 1:
            raise PortalError(
                f"appHost 为空且查询到多个节点，请在 CSV 指定: {', '.join(hosts)}"
            )
        return hosts[0]

    @staticmethod
    def _combo_allows_host(combo: Mapping[str, Any], host: str) -> bool:
        allowed = combo.get("host")
        if allowed in (None, "", "all"):
            return True
        if isinstance(allowed, str):
            allowed = [allowed]
        return host in allowed

    def resolve_resource_combo(self, app: AppConfig, host: str) -> tuple[int, str]:
        combos = self._resource_data().get("resourceComboList") or []
        if app.resource_combo_name:
            matches = [item for item in combos if item.get("name") == app.resource_combo_name]
            selector = f"名称 {app.resource_combo_name!r}"
        else:
            matches = [item for item in combos if int(item.get("id", -1)) == app.resource_combo_id]
            selector = f"ID {app.resource_combo_id}"
        if len(matches) != 1:
            raise PortalError(f"资源规格{selector}匹配数量为 {len(matches)}")
        combo = matches[0]
        if not self._combo_allows_host(combo, host):
            raise PortalError(f"资源规格 {combo.get('name')!r} 不适用于节点 {host!r}")
        return int(combo["id"]), str(combo.get("name") or combo["id"])

    def _desktop_resource_list(self) -> list[Mapping[str, Any]]:
        """读取门户完整资源池列表，包含会话回收策略等完整字段。"""

        response = self._request(
            "GET", "/sysadmin/desktopResource/v1/getDesktopResourceList"
        )
        payload = self._json(response, "查询会话复用资源池")
        self._log_business("getDesktopResourceList", payload)
        if payload.get("code") != 0 or not isinstance(payload.get("data"), list):
            raise PortalError(
                f"查询会话复用资源池失败: {payload.get('errMsg') or payload.get('code')}"
            )
        return [item for item in payload["data"] if isinstance(item, Mapping)]

    def _find_desktop_resource(self, app: AppConfig) -> Mapping[str, Any]:
        """按 CSV 的 ID/名称定位唯一 Windows 会话复用资源池，返回完整对象。"""

        resources = [
            item
            for item in self._desktop_resource_list()
            if str(item.get("os", "windows")).lower() == "windows"
        ]
        if app.desktop_resource_name:
            matches = [item for item in resources if item.get("name") == app.desktop_resource_name]
            selector = f"名称 {app.desktop_resource_name!r}"
        elif app.desktop_resource_id is not None:
            matches = [
                item
                for item in resources
                if int(item.get("id", -1)) == app.desktop_resource_id
            ]
            selector = f"ID {app.desktop_resource_id}"
        else:
            # *_multiapp 未在 CSV 选择资源池时，仅在门户存在唯一 Windows
            # 资源池时自动选择；多个候选必须由操作者在 CSV 中明确指定。
            matches = resources
            selector = "自动选择"
        if len(matches) != 1:
            candidates = ", ".join(
                f"{item.get('name') or '<未命名>'} (ID {item.get('id')})"
                for item in resources
            ) or "无"
            raise PortalError(
                f"Windows 会话复用资源池{selector}匹配数量为 {len(matches)}；"
                f"可选资源池: {candidates}"
            )
        return matches[0]

    def resolve_desktop_resource(self, app: AppConfig) -> tuple[int, str]:
        resource = self._find_desktop_resource(app)
        return int(resource["id"]), str(resource["name"])

    def apply_desktop_resource_recycling(self, app: AppConfig) -> Mapping[str, Any]:
        """把 CSV 中的会话回收策略写回共享资源池。

        仅当应用为会话复用(multiapp)且 CSV 配置了 idleTime 或 idleCpuThreshold
        时调用。modifyDesktopResource 需要提交完整资源池对象，因此先查询
        当前资源池完整字段，再仅覆盖 CSV 显式配置的回收策略字段，其余保持
        资源池当前值不变，避免误清共享池中未配置的回收条件。
        """

        if app.idle_time is None and app.idle_cpu_threshold is None:
            return {}
        resource = self._find_desktop_resource(app)
        payload = dict(resource)
        # 接口负载中这两个字段为字符串。
        if app.idle_time is not None:
            payload["idleTime"] = str(app.idle_time)
        if app.idle_cpu_threshold is not None:
            payload["idleCpuThreshold"] = str(app.idle_cpu_threshold)
        response = self._request(
            "POST",
            "/sysadmin/desktopResource/v1/modifyDesktopResource",
            json=payload,
        )
        result = self._json(response, "修改会话复用资源池回收策略")
        self._log_business("modifyDesktopResource", result)
        if result.get("code") != 0:
            raise PortalError(
                f"修改会话复用资源池失败: {result.get('errMsg') or result.get('code')}"
            )
        return {
            "resourceId": int(resource["id"]),
            "resourceName": str(resource["name"]),
            "idleTime": payload["idleTime"],
            "idleCpuThreshold": payload["idleCpuThreshold"],
        }

    def check_app_id(self, app_id: str) -> None:
        response = self._request(
            "POST",
            "/appform/appstore/app-info/v1/manager/checkAppInfo",
            data={"appId": app_id, "remarks": "appId", "keyWord": "add"},
        )
        payload = self._json(response, "校验应用 ID")
        self._log_business("checkAppInfo", payload)
        if payload.get("result") == "success" and payload.get("code") == 200:
            return
        message = str(payload.get("message") or "应用 ID 不可创建")
        normalized_message = message.lower()
        # 当前门户对“已有 appId”返回 code=500/result=failed/message=
        # app-info-error，不会返回“重复”文字；该业务码已通过实际页面
        # 行为确认。只把这个明确的业务码归类为冲突，其他错误仍保留原样。
        if (
            message == "app-info-error"
            or any(
                token in normalized_message
                for token in ("存在", "重复", "exist", "duplicate")
            )
        ):
            raise AppExistsError(f"应用 ID {app_id!r} 校验失败: {message}")
        raise PortalError(f"应用 ID {app_id!r} 校验失败: {message}")

    def resolve(self, app: AppConfig) -> ResolvedApp:
        # 创建接口会在服务端读取前端默认字段。只发送非空字段可能返回
        # HTML NullPointerException，因此请求结构要与实际管理表单保持一致。
        payload: dict[str, Any] = {
            "appId": app.app_id,
            "appName": app.app_name,
            "enName": app.en_name,
            "appVersion": "",
            "appType": app.app_type,
            "appDetail": "",
            "helpDocumentType": 0,
            "helpDocument": "",
            "appImages": "",
            "keyWord": "add",
            "copyAppClass": "isAnApp",
            "useLabel": "",
            "enableChangeCwd": True,
            "appPortocol": app.app_protocol,
            "cpuUsage": app.cpu_usage,
            "appMode": app.app_mode,
            "appOs": app.app_os,
            "appPath": app.app_path,
            "appStartOpt": app.app_start_opt,
            "appStartPrefix": app.app_start_prefix,
            "appStartSuffix": app.app_start_suffix,
            "appCwd": app.app_cwd,
            "appShell": app.app_shell if app.app_os == "linux" else "",
            "appMainProcs": [],
            "startType": app.start_type,
            "useGpu": app.use_gpu,
            "enableSelectStartParams": app.enable_select_start_params,
            "isDocker": app.is_docker,
            "dockerImage": app.docker_image,
            "dockerParams": app.docker_params,
            "useVulkan": app.use_vulkan,
            "shareSession": app.share_session,
            "appStartParams": [
                {
                    "appStartPrefix": app.app_start_prefix,
                    "appStartSuffix": app.app_start_suffix,
                }
            ],
            "isOpenCache": False,
        }
        if app.app_mode == "desktop":
            payload["desktopType"] = app.desktop_type
        # 会话复用的回收策略属于共享资源池，不属于应用创建载荷。
        # AppForm 前端在 shareSession=true 时也会省略这两个字段；普通应用
        # 才按 CSV 将它们提交到 createBaseInfo。
        if not app.share_session:
            payload["idleTime"] = app.idle_time
            payload["idleCpuThreshold"] = app.idle_cpu_threshold
        # 会话复用时实名启动可能由资源池配置控制。实际页面的复用请求
        # 不显式提交该字段，且 multiapp 与 realname 已在本地被禁止组合。
        if app.app_os == "windows" and not app.share_session:
            payload["useRealAccountStart"] = app.use_real_account_start

        if app.share_session:
            resource_id, resource_name = self.resolve_desktop_resource(app)
            payload["desktopResourceId"] = resource_id
            payload["desktopResourceName"] = resource_name
            host = "all"
            resource_label = resource_name
        else:
            host = self.resolve_host(app)
            combo_id, combo_name = self.resolve_resource_combo(app, host)
            payload["appHost"] = host
            payload["resourceComboId"] = combo_id
            resource_label = f"{combo_name} (ID {combo_id})"

        if app.start_type == "SANDBOX" and app.sandbox_config is not None:
            sandbox = dict(app.sandbox_config)
            sandbox["appId"] = app.app_id
            payload["sandboxConfig"] = sandbox
        return ResolvedApp(app, payload, host, resource_label)

    def preflight(self, app: AppConfig) -> ResolvedApp:
        self.check_app_id(app.app_id)
        return self.resolve(app)

    def create_resolved(self, resolved: ResolvedApp) -> Mapping[str, Any]:
        response = self._request(
            "POST",
            "/appform/appstore/app-info/v1/manager/createBaseInfo",
            json=resolved.payload,
        )
        result = self._json(response, "创建应用")
        self._log_business("createBaseInfo", result)
        data = result.get("data") or {}
        if result.get("code") != 200 or result.get("result") != "success":
            raise PortalError(f"创建应用失败: {result.get('message') or result.get('code')}")
        if data.get("appId") != resolved.app.app_id or data.get("appStatus") != "offline":
            raise PortalError(f"创建响应未确认 {resolved.app.app_id} 处于 offline")
        return data

    def online(self, app: AppConfig, login: LoginContext) -> Mapping[str, Any]:
        app_dep = app.app_dep or login.user_dep
        response = self._request(
            "POST",
            "/appform/appstore/app-info/v1/manager/updateBaseInfo",
            data={"appIdList[]": app.app_id, "appStatus": "online", "appDep": app_dep},
        )
        result = self._json(response, "上线应用")
        self._log_business("updateBaseInfo", result)
        data = result.get("data") or []
        confirmed = any(
            item.get("appId") == app.app_id and item.get("appStatus") == "online"
            for item in data
            if isinstance(item, dict)
        )
        if result.get("code") != 200 or result.get("result") != "success" or not confirmed:
            raise PortalError(f"上线响应未确认 {app.app_id} 处于 online")
        return {"appId": app.app_id, "appStatus": "online", "appDep": app_dep}

    def offline(self, app: AppConfig) -> Mapping[str, Any]:
        """下线单个应用，不修改其余配置。"""

        response = self._request(
            "POST",
            "/appform/appstore/app-info/v1/manager/updateBaseInfo",
            data={"appId": app.app_id, "appStatus": "offline"},
        )
        result = self._json(response, "下线应用")
        self._log_business("updateBaseInfo.offline", result)
        data = result.get("data") or {}
        entries = data if isinstance(data, list) else [data]
        confirmed = any(
            isinstance(item, dict)
            and item.get("appId") == app.app_id
            and item.get("appStatus") == "offline"
            for item in entries
        )
        if result.get("code") != 200 or result.get("result") != "success" or not confirmed:
            raise PortalError(f"下线响应未确认 {app.app_id} 处于 offline")
        return {"appId": app.app_id, "appStatus": "offline"}

    def delete(self, app: AppConfig) -> Mapping[str, Any]:
        """调用管理页面确认过的删除接口。"""

        response = self._request(
            "DELETE",
            "/appform/appstore/app-info/v1/manager/deleteBaseInfo",
            params={"appId": app.app_id},
        )
        if response.status_code == 204:
            return {"appId": app.app_id, "deleted": True}
        result = self._json(response, "删除应用")
        self._log_business("deleteBaseInfo", result)
        if result.get("code") != 200 or result.get("result") != "success":
            raise PortalError(
                f"删除应用失败: {result.get('message') or result.get('errMsg') or result.get('code')}"
            )
        return {"appId": app.app_id, "deleted": True}

    def authorize(self, app: AppConfig, login: LoginContext) -> Mapping[str, Any]:
        use_type = app.authorize_use_type or "dep"
        use_id = app.authorize_use_id or login.department_name
        response = self._request(
            "POST",
            "/sysadmin/permissions/authorize",
            json={"useId": use_id, "useType": use_type, "appIds": [app.app_id]},
        )
        result = self._json(response, "授权应用")
        self._log_business("authorize", result)
        if result.get("code") != 0:
            raise PortalError(f"授权应用失败: {result.get('errMsg') or result.get('code')}")
        return {"appId": app.app_id, "useType": use_type, "useId": use_id}
