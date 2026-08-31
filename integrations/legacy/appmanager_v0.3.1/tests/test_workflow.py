import logging
from io import StringIO

from app_manager.client import LoginContext, PortalError, ResolvedApp
from app_manager.config import AppConfig
from app_manager.workflow import BatchRunner


def app(app_id):
    value = AppConfig.from_mapping(
        {
            "appId": app_id,
            "appName": app_id,
            "appPath": f"/usr/bin/{app_id}",
            "appOs": "linux",
            "resourceComboId": "1",
        },
        2,
    )
    return value


class FakeClient:
    def preflight(self, value):
        if value.app_id == "bad":
            raise PortalError("模拟失败")
        return ResolvedApp(value, {}, "node", "2核 (ID 1)")

    def create_resolved(self, resolved):
        return {"appStatus": "offline"}

    def online(self, value, login):
        return {"appDep": login.user_dep}

    def authorize(self, value, login):
        return {"useType": "dep", "useId": login.department_name}

    def offline(self, value):
        return {"appStatus": "offline"}

    def delete(self, value):
        return {"deleted": True}


def test_batch_continues_after_row_failure():
    runner = BatchRunner(
        FakeClient(), logging.getLogger("test"), config_path="api.csv"
    )
    report = runner.run(
        "all", [app("bad"), app("good")], LoginContext("1", "defaultDep")
    )
    assert [result.status for result in report.results] == ["failed", "success"]


class OnlineFailureClient(FakeClient):
    def online(self, value, login):
        raise PortalError("上线失败")


def test_all_reports_recovery_after_partial_success():
    runner = BatchRunner(
        OnlineFailureClient(),
        logging.getLogger("test"),
        config_path="api.csv",
        insecure=True,
    )
    report = runner.run(
        "all", [app("terminal")], LoginContext("1", "defaultDep")
    )
    result = report.results[0]
    assert result.stage == "online"
    assert "uv run app online" in result.recovery
    assert "--portal-config config/portal.ini" in result.recovery
    assert "--insecure" in result.recovery


def test_batch_logs_resolved_details_summary_and_recovery():
    stream = StringIO()
    logger = logging.getLogger("test.batch.summary")
    logger.handlers = [logging.StreamHandler(stream)]
    logger.setLevel(logging.INFO)
    logger.propagate = False
    runner = BatchRunner(
        OnlineFailureClient(),
        logger,
        config_path="api.csv",
        insecure=True,
    )

    runner.run("all", [app("terminal")], LoginContext("1", "defaultDep"))

    content = stream.getvalue()
    assert "host=node" in content
    assert "resource=2核 (ID 1)" in content
    assert "RECOVERY appId=terminal" in content
    assert "SUMMARY success=0 skipped=0 failed=1 total=1" in content


def test_existing_remote_app_id_is_a_blocking_failure():
    class ExistingClient(FakeClient):
        def preflight(self, value):
            from app_manager.client import AppExistsError

            raise AppExistsError("应用已存在")

    report = BatchRunner(
        ExistingClient(), logging.getLogger("test"), config_path="api.csv"
    ).run("preflight", [app("terminal")], LoginContext("1", "defaultDep"))
    assert report.failed[0].status == "failed"
    assert report.failed[0].message == "应用已存在"


def test_delete_offlines_before_deleting():
    report = BatchRunner(
        FakeClient(), logging.getLogger("test"), config_path="api.csv"
    ).run("delete", [app("terminal")], LoginContext("1", "defaultDep"))
    assert report.succeeded[0].stage == "delete"


def multiapp_app(app_id, **overrides):
    row = {
        "appId": app_id,
        "appName": app_id,
        "appPath": r"C:\Program Files\Windows NT\Accessories\wordpad.exe",
        "appOs": "windows",
        "desktopResourceId": "1",
        "idleTime": "7",
        "idleCpuThreshold": "23",
    }
    row.update(overrides)
    value = AppConfig.from_mapping(row, 2)
    return value


class RecyclingClient(FakeClient):
    def __init__(self):
        self.recycling_apps = []

    def apply_desktop_resource_recycling(self, value):
        self.recycling_apps.append(value.app_id)
        return {"resourceId": 1, "resourceName": "Windows复用会话资源池"}


def test_create_applies_pool_recycling_for_multiapp():
    client = RecyclingClient()
    runner = BatchRunner(client, logging.getLogger("test"), config_path="api.csv")
    report = runner.run(
        "create", [multiapp_app("wordpad_multiapp")], LoginContext("1", "defaultDep")
    )
    assert report.succeeded[0].stage == "create"
    assert client.recycling_apps == ["wordpad_multiapp"]


def test_all_applies_pool_recycling_for_multiapp():
    client = RecyclingClient()
    runner = BatchRunner(client, logging.getLogger("test"), config_path="api.csv")
    report = runner.run(
        "all", [multiapp_app("wordpad_multiapp")], LoginContext("1", "defaultDep")
    )
    assert report.succeeded[0].stage == "all"
    assert client.recycling_apps == ["wordpad_multiapp"]


def test_non_multiapp_skips_pool_recycling():
    client = RecyclingClient()
    runner = BatchRunner(client, logging.getLogger("test"), config_path="api.csv")
    runner.run("create", [app("terminal")], LoginContext("1", "defaultDep"))
    assert client.recycling_apps == []
