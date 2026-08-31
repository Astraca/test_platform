import logging

import pytest
import requests

from app_manager.client import AppExistsError, PortalClient, ResolvedApp, encrypt_password
from app_manager.config import AppConfig, PortalConfig


TEST_BASE_URL = "https://192.0.2.10"


def terminal_app(**overrides):
    row = {
        "appId": "terminal_xfce",
        "appName": "terminal_xfce",
        "appPath": "/usr/bin/xfce4-terminal",
        "appOs": "linux",
        "resourceComboId": "2",
    }
    row.update(overrides)
    app = AppConfig.from_mapping(row, 2)
    app.validate()
    return app


def windows_app(**overrides):
    row = {
        "appId": "wordpad",
        "appName": "WordPad",
        "appPath": r"C:\Program Files\Windows NT\Accessories\wordpad.exe",
        "appOs": "windows",
        "resourceComboId": "2",
    }
    row.update(overrides)
    app = AppConfig.from_mapping(row, 2)
    app.validate()
    return app


class ResourceClient(PortalClient):
    def __init__(self):
        super().__init__(
            PortalConfig(base_url=TEST_BASE_URL), logger=logging.getLogger("test")
        )

    def available_hosts(self, app):
        return ["jhmaster"]

    def _resource_data(self):
        return {
            "resourceComboList": [
                {"id": 1, "name": "2核", "host": "all"},
                {"id": 2, "name": "4核", "host": "all"},
            ]
        }


def test_password_encryption_produces_random_rsa_ciphertext():
    first = encrypt_password("example")
    second = encrypt_password("example")
    assert len(first) == 344
    assert first != second


def test_client_sets_gateway_source_headers():
    client = ResourceClient()
    assert client.session.headers["Origin"] == TEST_BASE_URL
    assert client.session.headers["Referer"] == f"{TEST_BASE_URL}/sysadmin/"
    assert client.session.headers["X-Requested-With"] == "XMLHttpRequest"


def test_check_app_id_maps_portal_app_info_error_to_duplicate_id():
    class FakeResponse:
        status_code = 200
        headers = {"Content-Type": "application/json"}
        url = TEST_BASE_URL
        history = []
        text = ""

        def json(self):
            return {"code": 500, "result": "failed", "message": "app-info-error"}

    class FakeSession(requests.Session):
        def request(self, method, url, **kwargs):
            return FakeResponse()

    client = PortalClient(
        PortalConfig(base_url=TEST_BASE_URL), session=FakeSession()
    )
    with pytest.raises(AppExistsError, match="应用 ID 'wordpad_realname' 校验失败: app-info-error"):
        client.check_app_id("wordpad_realname")


def test_resolved_payload_uses_csv_id_and_form_defaults():
    resolved = ResourceClient().resolve(terminal_app())
    payload = resolved.payload
    assert payload["appPath"] == "/usr/bin/xfce4-terminal"
    assert payload["appMode"] == "app"
    assert payload["appHost"] == "jhmaster"
    assert payload["resourceComboId"] == 2
    assert payload["appCwd"] == "${HOME}"
    assert payload["cpuUsage"] == "95"
    assert payload["appStartOpt"] == ""
    assert payload["appMainProcs"] == []
    assert payload["dockerParams"] == "--shm-size 4G"
    assert payload["idleTime"] is None
    assert payload["idleCpuThreshold"] is None
    assert "desktopType" not in payload


def test_custom_session_recycling_values_are_added_to_create_payload():
    payload = ResourceClient().resolve(
        terminal_app(idleTime="30", idleCpuThreshold="15")
    ).payload
    assert payload["idleTime"] == 30
    assert payload["idleCpuThreshold"] == 15


def test_windows_payload_uses_executable_directory_as_working_directory():
    app = AppConfig.from_mapping(
        {
            "appId": "windows_editor",
            "appName": "Windows Editor",
            "appPath": r"C:\Program Files\Editor\editor.exe",
            "appOs": "windows",
            "resourceComboId": "2",
        },
        2,
    )
    app.validate()

    payload = ResourceClient().resolve(app).payload

    assert payload["appPath"] == r"C:\Program Files\Editor\editor.exe"
    assert payload["appCwd"] == r"C:\Program Files\Editor"


def test_multiapp_uses_the_only_windows_session_pool_when_csv_omits_it():
    class SinglePoolClient(ResourceClient):
        def _desktop_resource_list(self):
            return [
                {
                    "id": 1,
                    "name": "Windows复用会话资源池",
                    "os": "windows",
                    "host": ["all"],
                    "resourceComboId": 1,
                    "resourceComboName": "2核",
                    "enableSelectResourceCombo": False,
                    "cpuUsage": 95,
                    "idleTime": None,
                    "idleCpuThreshold": None,
                }
            ]

    resolved = SinglePoolClient().resolve(
        windows_app(appId="wordpad_multiapp", resourceComboId="")
    )

    assert resolved.host == "all"
    assert resolved.resource_label == "Windows复用会话资源池"
    assert resolved.payload["shareSession"] is True
    assert resolved.payload["desktopResourceId"] == 1
    assert resolved.payload["desktopResourceName"] == "Windows复用会话资源池"
    assert "appHost" not in resolved.payload
    assert "resourceComboId" not in resolved.payload
    assert "useRealAccountStart" not in resolved.payload
    assert "idleTime" not in resolved.payload
    assert "idleCpuThreshold" not in resolved.payload


def test_multiapp_requires_explicit_pool_when_portal_has_multiple_candidates():
    class MultiplePoolClient(ResourceClient):
        def _desktop_resource_list(self):
            return [
                {"id": 1, "name": "资源池 A", "os": "windows"},
                {"id": 2, "name": "资源池 B", "os": "windows"},
            ]

    with pytest.raises(
        Exception, match=r"可选资源池: 资源池 A \(ID 1\), 资源池 B \(ID 2\)"
    ):
        MultiplePoolClient().resolve(
            windows_app(appId="wordpad_multiapp", resourceComboId="")
        )


def test_realname_roaming_payload_is_derived_from_app_id():
    resolved = ResourceClient().resolve(
        windows_app(appId="wordpad_roaming_realname")
    )

    assert resolved.payload["shareSession"] is False
    assert resolved.payload["useRealAccountStart"] is True
    assert resolved.payload["startType"] == "SANDBOX"
    assert resolved.payload["sandboxConfig"]["appId"] == "wordpad_roaming_realname"


def test_resource_name_takes_precedence_over_id():
    resolved = ResourceClient().resolve(
        terminal_app(resourceComboId="1", resourceComboName="4核")
    )
    assert resolved.payload["resourceComboId"] == 2


class MultipleHostClient(ResourceClient):
    def available_hosts(self, app):
        return ["node-a", "node-b"]


def test_multiple_hosts_require_csv_selection():
    import pytest

    with pytest.raises(Exception, match="多个节点"):
        MultipleHostClient().resolve(terminal_app())


def test_available_hosts_ignores_node_groups():
    class FakeResponse:
        status_code = 200

        def raise_for_status(self):
            return None

        def json(self):
            return {
                "success": True,
                "data": [
                    {
                        "type": "all-host",
                        "items": [
                            {
                                "type": "group",
                                "en_name": "all-linux-server",
                                "items": [
                                    {
                                        "type": "host",
                                        "en_name": "rhel8103260",
                                    }
                                ],
                            }
                        ],
                    }
                ],
            }

    class FakeSession(requests.Session):
        def request(self, *args, **kwargs):
            return FakeResponse()

    client = PortalClient(
        PortalConfig(base_url=TEST_BASE_URL), session=FakeSession()
    )
    assert client.available_hosts(terminal_app()) == ["rhel8103260"]


def test_roaming_app_queries_regular_windows_hosts():
    class FakeResponse:
        status_code = 200

        def json(self):
            return {
                "success": True,
                "data": [
                    {
                        "type": "all-host",
                        "items": [
                            {"type": "host", "en_name": "winserver3262"}
                        ],
                    }
                ],
            }

    class FakeSession(requests.Session):
        def __init__(self):
            super().__init__()
            self.params = None

        def request(self, method, url, **kwargs):
            self.params = kwargs["params"]
            return FakeResponse()

    session = FakeSession()
    client = PortalClient(
        PortalConfig(base_url=TEST_BASE_URL), session=session
    )

    assert client.available_hosts(windows_app(appId="wordpad_roaming")) == ["winserver3262"]
    assert session.params["isSandbox"] == "false"


def test_connectivity_checks_sysadmin_entry_once():
    class FakeResponse:
        status_code = 200

    class FakeSession(requests.Session):
        def __init__(self):
            super().__init__()
            self.paths = []

        def request(self, method, url, **kwargs):
            self.paths.append((method, url))
            return FakeResponse()

    session = FakeSession()
    client = PortalClient(
        PortalConfig(base_url=TEST_BASE_URL), session=session
    )
    client.check_connectivity()

    assert session.paths == [("GET", f"{TEST_BASE_URL}/sysadmin/")]
    assert client._connectivity_checked is True


def test_offline_and_delete_use_confirmed_management_endpoints():
    class FakeResponse:
        status_code = 200
        headers = {"Content-Type": "application/json"}
        text = ""
        url = TEST_BASE_URL
        history = []

        def json(self):
            return {
                "code": 200,
                "result": "success",
                "data": [{"appId": "terminal_xfce", "appStatus": "offline"}],
            }

    class FakeSession(requests.Session):
        def __init__(self):
            super().__init__()
            self.calls = []

        def request(self, method, url, **kwargs):
            self.calls.append((method, url, kwargs))
            return FakeResponse()

    session = FakeSession()
    client = PortalClient(PortalConfig(base_url=TEST_BASE_URL), session=session)
    app = terminal_app()
    client.offline(app)
    client.delete(app)
    assert session.calls[0][0:2] == (
        "POST",
        f"{TEST_BASE_URL}/appform/appstore/app-info/v1/manager/updateBaseInfo",
    )
    assert session.calls[0][2]["data"] == {"appId": "terminal_xfce", "appStatus": "offline"}
    assert session.calls[1][0:2] == (
        "DELETE",
        f"{TEST_BASE_URL}/appform/appstore/app-info/v1/manager/deleteBaseInfo",
    )
    assert session.calls[1][2]["params"] == {"appId": "terminal_xfce"}


def test_apply_desktop_resource_recycling_posts_full_pool_object():
    class FakeResponse:
        status_code = 200
        headers = {"Content-Type": "application/json"}
        text = ""
        url = TEST_BASE_URL
        history = []

        def json(self):
            return {"code": 0, "errMsg": None, "warnMsg": None, "data": None}

    class FakeSession(requests.Session):
        def __init__(self):
            super().__init__()
            self.sent = None

        def request(self, method, url, **kwargs):
            self.sent = (method, url, kwargs.get("json"))
            return FakeResponse()

    class PoolClient(ResourceClient):
        def _desktop_resource_list(self):
            return [
                {
                    "id": 1,
                    "name": "Windows复用会话资源池",
                    "os": "windows",
                    "host": ["all"],
                    "resourceComboId": 1,
                    "resourceComboName": "2核",
                    "enableSelectResourceCombo": False,
                    "cpuUsage": 95,
                    "cpuUnbindProtected": False,
                    "enableLimitMemory": False,
                    "idleTime": None,
                    "idleCpuThreshold": None,
                    "useGpu": False,
                    "gpuNums": None,
                    "gpuTurbo": False,
                }
            ]

    session = FakeSession()
    client = PoolClient()
    client.session = session
    app = windows_app(
        appId="wordpad_multiapp",
        resourceComboId="",
        desktopResourceId="1",
        idleTime="7",
        idleCpuThreshold="23",
    )
    assert app.share_session is True

    result = client.apply_desktop_resource_recycling(app)

    method, url, body = session.sent
    assert method == "POST"
    assert url == f"{TEST_BASE_URL}/sysadmin/desktopResource/v1/modifyDesktopResource"
    assert body["id"] == 1
    assert body["name"] == "Windows复用会话资源池"
    assert body["idleTime"] == "7"
    assert body["idleCpuThreshold"] == "23"
    assert body["cpuUsage"] == 95
    assert body["host"] == ["all"]
    # 未在 CSV 中指定的完整对象字段保持原值。
    assert body["enableSelectResourceCombo"] is False
    assert body["useGpu"] is False
    assert result["resourceId"] == 1
    assert result["idleTime"] == "7"
    assert result["idleCpuThreshold"] == "23"


def test_apply_desktop_resource_recycling_preserves_unconfigured_field():
    class FakeResponse:
        status_code = 200
        headers = {"Content-Type": "application/json"}
        text = ""
        url = TEST_BASE_URL
        history = []

        def json(self):
            return {"code": 0, "errMsg": None, "warnMsg": None, "data": None}

    class FakeSession(requests.Session):
        def __init__(self):
            super().__init__()
            self.sent = None

        def request(self, method, url, **kwargs):
            self.sent = (method, url, kwargs.get("json"))
            return FakeResponse()

    class PoolClient(ResourceClient):
        def _desktop_resource_list(self):
            return [
                {
                    "id": 1,
                    "name": "Windows复用会话资源池",
                    "os": "windows",
                    "host": ["all"],
                    "resourceComboId": 1,
                    "enableSelectResourceCombo": False,
                    "cpuUsage": 95,
                    "idleTime": 30,
                    "idleCpuThreshold": 15,
                }
            ]

    session = FakeSession()
    client = PoolClient()
    client.session = session
    app = windows_app(
        appId="wordpad_multiapp",
        resourceComboId="",
        desktopResourceId="1",
        idleTime="7",
    )
    assert app.idle_time == 7
    assert app.idle_cpu_threshold is None

    result = client.apply_desktop_resource_recycling(app)

    _, _, body = session.sent
    # 仅覆盖 CSV 显式配置的 idleTime；idleCpuThreshold 保留资源池当前值。
    assert body["idleTime"] == "7"
    assert body["idleCpuThreshold"] == 15
    assert result["idleTime"] == "7"
    assert result["idleCpuThreshold"] == 15


def test_apply_desktop_resource_recycling_skips_when_csv_empty():
    class PoolClient(ResourceClient):
        def _desktop_resource_list(self):
            return []

    client = PoolClient()
    app = windows_app(appId="wordpad_multiapp", resourceComboId="", desktopResourceId="1")
    assert app.idle_time is None and app.idle_cpu_threshold is None
    assert client.apply_desktop_resource_recycling(app) == {}
