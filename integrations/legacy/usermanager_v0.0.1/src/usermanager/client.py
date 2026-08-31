from __future__ import annotations

import http.cookiejar
import json
import urllib.error
import urllib.parse
import urllib.request
from typing import Any, Dict, Tuple

from .config import PortalConfig
from .errors import PortalError
from .rsa import encrypt_password


class PortalClient:
    def __init__(self, config: PortalConfig):
        self.config = config
        self.cookies = http.cookiejar.CookieJar()
        self.opener = urllib.request.build_opener(
            urllib.request.HTTPCookieProcessor(self.cookies),
            urllib.request.HTTPSHandler(context=config.ssl_context()),
        )

    def _request(self, url: str, method: str = "GET", data: Any = None, content_type: str = "application/json") -> Any:
        body = None
        headers = {
            "Accept-Language": "zh-CN,zh;q=0.9",
            "Accept": "application/json, text/plain, */*",
            "Origin": self.config.base_url.rstrip("/"),
            "Referer": self.config.base_url.rstrip("/") + "/sysadmin/",
            "User-Agent": "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 Chrome/131.0 Safari/537.36",
            "X-Requested-With": "XMLHttpRequest",
        }
        if data is not None:
            if content_type == "application/x-www-form-urlencoded":
                body = urllib.parse.urlencode(data).encode("utf-8")
            else:
                body = json.dumps(data, ensure_ascii=False).encode("utf-8")
            headers["Content-Type"] = content_type + "; charset=UTF-8"
        request = urllib.request.Request(url, data=body, headers=headers, method=method)
        try:
            with self.opener.open(request, timeout=self.config.timeout) as response:
                raw = response.read()
                status = response.getcode()
        except urllib.error.HTTPError as exc:
            message = self._error_body(exc)
            raise PortalError(message, urllib.parse.urlsplit(url).path, exc.code) from exc
        except (urllib.error.URLError, TimeoutError) as exc:
            raise PortalError("网络请求失败: {}".format(exc), urllib.parse.urlsplit(url).path) from exc
        try:
            return json.loads(raw.decode("utf-8"))
        except (UnicodeDecodeError, json.JSONDecodeError) as exc:
            raise PortalError("服务端返回不是 JSON", urllib.parse.urlsplit(url).path, status) from exc

    @staticmethod
    def _error_body(error: urllib.error.HTTPError) -> str:
        try:
            parsed = json.loads(error.read().decode("utf-8"))
            if isinstance(parsed, dict):
                return str(parsed.get("errMsg") or parsed.get("message") or "HTTP {}".format(error.code))
        except Exception:
            pass
        return "HTTP {}".format(error.code)

    @staticmethod
    def _message(response: Any) -> str:
        if isinstance(response, dict):
            return str(response.get("errMsg") or response.get("message") or response.get("msg") or "远程接口返回失败")
        return "远程接口返回失败"

    @staticmethod
    def _object_response(response: Any, path: str) -> Dict[str, Any]:
        if not isinstance(response, dict):
            raise PortalError("服务端返回结构不是对象", path)
        return response

    def _sysadmin(self, path: str) -> str:
        return self.config.sysadmin_url + "/" + path.lstrip("/")

    def check_connectivity(self) -> None:
        """Check that the management entry is reachable before login."""
        request = urllib.request.Request(
            self._sysadmin(""),
            headers={
                "Accept-Language": "zh-CN,zh;q=0.9",
                "Accept": "text/html,application/xhtml+xml,application/json;q=0.9,*/*;q=0.8",
                "User-Agent": "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 Chrome/131.0 Safari/537.36",
            },
            method="GET",
        )
        try:
            with self.opener.open(request, timeout=self.config.timeout) as response:
                status = response.getcode()
        except urllib.error.HTTPError as exc:
            raise PortalError("门户地址不可访问: HTTP {}".format(exc.code), "/sysadmin/", exc.code) from exc
        except (urllib.error.URLError, TimeoutError) as exc:
            raise PortalError("门户地址不可访问: {}".format(exc), "/sysadmin/") from exc
        if status >= 400:
            raise PortalError("门户地址不可访问: HTTP {}".format(status), "/sysadmin/", status)

    def login(self) -> None:
        data = {
            "username": self.config.username,
            "password": encrypt_password(self.config.password),
            "desktop": "0",
            "from": "sysadmin",
            "local": "0",
            "locale": "zh_CN",
        }
        response = self._request(self.config.appform_url + "/ajaxlogin", "POST", data, "application/x-www-form-urlencoded")
        if not isinstance(response, dict) or response.get("result") != "success":
            raise PortalError(self._message(response), "/appform/ajaxlogin")
        info = self._request(self._sysadmin("login/info"))
        if not isinstance(info, dict) or info.get("code") not in (0, "0"):
            raise PortalError(self._message(info), "/sysadmin/login/info")

    def get_department_tree(self) -> Any:
        path = "/sysadmin/deparment/deparmentTree"
        response = self._object_response(self._request(self._sysadmin("deparment/deparmentTree") + "?selectedId=0"), path)
        if response.get("code") not in (0, "0"):
            raise PortalError(self._message(response), path)
        return response.get("data", [])

    def get_roles(self) -> Any:
        path = "/sysadmin/userMgt/getAllUserRoles"
        response = self._object_response(
            self._request(self._sysadmin("userMgt/getAllUserRoles"), "POST", {}, "application/x-www-form-urlencoded"),
            path,
        )
        if response.get("code") not in (0, "0"):
            raise PortalError(self._message(response), path)
        return response.get("data", [])

    def get_user_confs(self) -> Any:
        path = "/sysadmin/userConf/getAllUserConf"
        response = self._object_response(
            self._request(
                self._sysadmin("userConf/getAllUserConf"),
                "POST",
                {},
                "application/x-www-form-urlencoded",
            ),
            path,
        )
        if response.get("code") not in (0, "0"):
            raise PortalError(self._message(response), path)
        return response.get("data", [])

    def get_user_groups(self) -> Any:
        """Read scheduler user-group definitions used by department users."""
        path = "/sysadmin/config/usergroup/list"
        response = self._object_response(self._request(self._sysadmin("config/usergroup/list")), path)
        if response.get("code") not in (0, "0"):
            raise PortalError(self._message(response), path)
        data = response.get("data", [])
        if isinstance(data, dict):
            return data.get("items", [])
        return data

    def check_user_name(self, login_name: str) -> Tuple[bool, str]:
        path = "/sysadmin/userMgt/checkUserName"
        response = self._request(
            self._sysadmin("userMgt/checkUserName"),
            "POST",
            {"userName": login_name, "originalUserName": ""},
            "application/x-www-form-urlencoded",
        )
        response = self._object_response(response, path)
        return response.get("code") in (0, "0"), self._message(response)

    def check_user_card(self, card: str) -> Tuple[bool, str]:
        path = "/sysadmin/userMgt/checkUserCard"
        response = self._request(
            self._sysadmin("userMgt/checkUserCard"),
            "POST",
            {"userCard": card, "originalUserName": ""},
            "application/x-www-form-urlencoded",
        )
        response = self._object_response(response, path)
        return response.get("code") in (0, "0"), self._message(response)

    def check_user_password(self, password: str) -> Tuple[bool, str]:
        path = "/sysadmin/userMgt/checkUserPwd"
        response = self._request(
            self._sysadmin("userMgt/checkUserPwd"),
            "POST",
            {"userPwd": password},
            "application/x-www-form-urlencoded",
        )
        response = self._object_response(response, path)
        return response.get("code") in (0, "0"), self._message(response)

    def create_user(self, payload: Dict[str, Any]) -> Any:
        path = "/sysadmin/userMgt/addUser"
        response = self._object_response(self._request(self._sysadmin("userMgt/addUser"), "POST", payload, "application/json"), path)
        if response.get("code") not in (0, "0"):
            raise PortalError(self._message(response), path)
        return response
