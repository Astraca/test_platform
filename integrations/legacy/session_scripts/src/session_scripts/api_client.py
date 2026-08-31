import base64
import os
import re
from dataclasses import dataclass
from datetime import UTC, datetime
from urllib.parse import urljoin

import requests
import urllib3
from Crypto.Cipher import PKCS1_v1_5
from Crypto.PublicKey import RSA

from .config import Config


class ApiAuthError(RuntimeError):
    """Raised when API login does not establish an authenticated session."""


@dataclass(frozen=True)
class ApiContext:
    portal_url: str
    cookie_names: tuple[str, ...]
    login_status: int
    portal_status: int


class PortalApiClient:
    def __init__(self, config: Config) -> None:
        self.config = config
        self.session = requests.Session()
        # The project proxy setting is authoritative; do not inherit a
        # machine-wide HTTP(S)_PROXY when the project proxy is disabled.
        self.session.trust_env = False
        proxy = os.environ.get("CHROME_PROXY_SERVER")
        if proxy:
            self.session.proxies.update({"http": proxy, "https": proxy})
        self.session.verify = os.environ.get("CHROME_IGNORE_CERT_ERRORS", "").lower() not in {"1", "true", "yes"}
        if not self.session.verify:
            urllib3.disable_warnings(urllib3.exceptions.InsecureRequestWarning)

    @property
    def portal_referer(self) -> str:
        return urljoin(self.config.base_url, "/jhworkspace/desktop/index.html")

    def login(self) -> ApiContext:
        login_page = self.session.get(self.config.login_url, timeout=30)
        login_page.raise_for_status()
        match = re.search(r'var publicKey\s*=\s*"([^"]+)"', self.session.get(
            urljoin(self.config.login_url, "/appform/js/login/login.js"), timeout=30
        ).text)
        if not match:
            raise ApiAuthError("Login public key was not found")
        key = RSA.import_key(f"-----BEGIN PUBLIC KEY-----\n{match.group(1)}\n-----END PUBLIC KEY-----")
        encrypted = base64.b64encode(PKCS1_v1_5.new(key).encrypt(self.config.password.encode())).decode()
        response = self.session.post(urljoin(self.config.login_url, "/appform/j_spring_security_check"),
                                     data={"j_username": self.config.username, "j_password": encrypted},
                                     headers={"Origin": self.config.base_url, "Referer": self.config.login_url,
                                              "User-Agent": "Mozilla/5.0", "Upgrade-Insecure-Requests": "1"},
                                     allow_redirects=False, timeout=30)
        if response.status_code not in {200, 302, 303}:
            raise ApiAuthError(f"API login returned HTTP {response.status_code}")
        portal = self.session.get(self.config.portal_url, timeout=30)
        if portal.status_code >= 400 or "/login" in portal.url:
            raise ApiAuthError(f"API login did not establish portal context (HTTP {portal.status_code})")
        return ApiContext(portal.url, tuple(sorted(cookie.name for cookie in self.session.cookies)),
                          response.status_code, portal.status_code)

    def get_app_info(self, appid: str) -> requests.Response:
        url = urljoin(self.config.base_url, "/appform/appstore/app-info/v1/user/queryBaseInfoByPk")
        return self.session.get(url, params={"key": appid, "start": "true"}, timeout=30)

    def get_starting_state(self, appid: str) -> requests.Response:
        url = urljoin(self.config.base_url, "/appform/existstarting")
        return self.session.get(url, params={"app_id": appid}, timeout=30)

    def get_app_list(self) -> requests.Response:
        url = urljoin(self.config.base_url, "/appform/workspace/getAppList")
        return self.session.get(url, timeout=30)

    def get_choose_app_list(self) -> requests.Response:
        url = urljoin(self.config.base_url, "/appform/appstore/app-info/v1/user/findChooseBaseList")
        return self.session.post(url, params={"appStatus": "online", "appStorePage": "true", "used": "", "useStatus": "1", "deploy": "", "keyWord": "", "appDep": "1"}, headers={"Origin": self.config.base_url, "Referer": self.portal_referer, "X-Requested-With": "XMLHttpRequest"}, timeout=30)

    def get_graphic_list(self) -> requests.Response:
        url = urljoin(self.config.base_url, "/appform/mydesktop/graphicList")
        return self.session.post(url, headers={"Origin": self.config.base_url, "Referer": self.portal_referer, "X-Requested-With": "XMLHttpRequest"}, timeout=30)

    def check_has_run_job_by_desktop_id(self, desktop_id: object) -> requests.Response:
        """Return the portal's current running-state view for one desktop."""
        url = urljoin(self.config.base_url, "/appform/mydesktop/checkHasRunJobByDesktopIds")
        return self.session.get(url, params={"desktopIds": str(desktop_id)},
                                headers={"Referer": self.portal_referer,
                                         "X-Requested-With": "XMLHttpRequest"}, timeout=30)

    def destroy_session(self, desktop_id: object) -> requests.Response:
        """Request the same desktop logout action used by the My Sessions UI."""
        url = urljoin(self.config.base_url, "/appform/application/destroySession")
        return self.session.get(url, params={"desktopIds": str(desktop_id)},
                                headers={"Referer": self.portal_referer,
                                         "X-Requested-With": "XMLHttpRequest"}, timeout=30)

    def start_app(self, appid: str) -> requests.Response:
        url = urljoin(self.config.base_url, "/appform/startApp")
        payload = {
            "appId": appid,
            "appName": appid,
            "startNew": "true",
            "jhClientInstalled": "true",
            "currentTimestamp": datetime.now(UTC).strftime("%Y%m%d%H%M%S"),
            "cwd": "",
            "metrics": "",
            "sessionOwner": "",
            "sessionType": "",
            "workFile": "",
            "sessionConf": "",
            "fileConfLvl": "",
            "openType": "local",
            "isOpenDir": False,
        }
        return self.session.post(url, json=payload,
                                 headers={"Origin": self.config.base_url, "Referer": self.portal_referer,
                                          "X-Requested-With": "XMLHttpRequest"}, timeout=30)
