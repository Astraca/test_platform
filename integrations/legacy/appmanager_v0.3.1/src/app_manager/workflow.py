"""单应用阶段、批量继续执行和故障恢复说明。"""

from __future__ import annotations

import logging
import time
from typing import Optional

from .client import AppExistsError, LoginContext, PortalClient, PortalError
from .config import AppConfig, ConfigError
from .reporting import AppResult, RunReport


class BatchRunner:
    """使用一个已认证客户端，对每个应用执行指定动作。"""

    def __init__(
        self,
        client: Optional[PortalClient],
        logger: logging.Logger,
        *,
        config_path: str,
        portal_config_path: str = "config/portal.ini",
        fail_fast: bool = False,
        insecure: bool = False,
    ) -> None:
        self.client = client
        self.logger = logger
        self.config_path = config_path
        self.portal_config_path = portal_config_path
        self.fail_fast = fail_fast
        self.insecure = insecure

    def _recovery(self, action: str, app_id: str) -> str:
        """生成失败阶段可重复执行的恢复命令。"""

        command = (
            f"uv run app {action} --config {self.config_path} "
            f"--portal-config {self.portal_config_path} --app-id {app_id}"
        )
        if self.insecure:
            command += " --insecure"
        return command

    def run(
        self,
        action: str,
        apps: list[AppConfig],
        login: Optional[LoginContext] = None,
    ) -> RunReport:
        report = RunReport()
        for app in apps:
            started = time.monotonic()
            self.logger.info(
                "APP appId=%s stage=%s status=started variants=%s",
                app.app_id,
                action,
                app.variant_summary or "normal",
            )
            for warning in app.warnings:
                self.logger.warning("APP appId=%s warning=%s", app.app_id, warning)
            try:
                app.validate()
                result = self._run_one(action, app, login)
            except AppExistsError as exc:
                result = AppResult(
                    app.app_id,
                    "failed",
                    action,
                    str(exc),
                )
            except (ConfigError, PortalError) as exc:
                result = AppResult(app.app_id, "failed", action, str(exc))
            elapsed = time.monotonic() - started
            result.duration_seconds = elapsed
            self.logger.info(
                "APP appId=%s stage=%s status=%s host=%s resource=%s "
                "duration=%.2fs message=%s",
                app.app_id,
                result.stage,
                result.status,
                result.host or "-",
                result.resource or "-",
                elapsed,
                result.message,
            )
            if result.recovery:
                self.logger.info(
                    "RECOVERY appId=%s command=%s", app.app_id, result.recovery
                )
            report.results.append(result)
            if self.fail_fast and result.status == "failed":
                break
        self.logger.info(
            "SUMMARY success=%d skipped=%d failed=%d total=%d",
            len(report.succeeded),
            len(report.skipped),
            len(report.failed),
            len(report.results),
        )
        return report

    def _run_one(
        self,
        action: str,
        app: AppConfig,
        login: Optional[LoginContext],
    ) -> AppResult:
        if action == "validate":
            return AppResult(app.app_id, "success", "validate", "CSV 参数有效")
        assert self.client is not None and login is not None

        if action == "preflight":
            resolved = self.client.preflight(app)
            return AppResult(
                app.app_id,
                "success",
                "preflight",
                "应用 ID、节点和资源规格检查通过",
                resolved.host,
                resolved.resource_label,
            )
        if action == "create":
            resolved = self.client.preflight(app)
            if app.share_session:
                self.client.apply_desktop_resource_recycling(app)
            self.client.create_resolved(resolved)
            return AppResult(
                app.app_id,
                "success",
                "create",
                "应用已创建，状态 offline",
                resolved.host,
                resolved.resource_label,
            )
        if action == "online":
            data = self.client.online(app, login)
            return AppResult(
                app.app_id,
                "success",
                "online",
                f"应用已上线，部门 {data['appDep']}",
            )
        if action == "offline":
            self.client.offline(app)
            return AppResult(app.app_id, "success", "offline", "应用已下线，状态 offline")
        if action == "delete":
            self.client.offline(app)
            self.client.delete(app)
            return AppResult(app.app_id, "success", "delete", "应用已下线并删除")
        if action == "authorize":
            data = self.client.authorize(app, login)
            return AppResult(
                app.app_id,
                "success",
                "authorize",
                f"已授权给 {data['useType']}:{data['useId']}",
            )

        resolved = self.client.preflight(app)
        if app.share_session:
            self.client.apply_desktop_resource_recycling(app)
        self.client.create_resolved(resolved)
        try:
            self.client.online(app, login)
        except PortalError as exc:
            return AppResult(
                app.app_id,
                "failed",
                "online",
                f"创建成功但上线失败: {exc}",
                resolved.host,
                resolved.resource_label,
                self._recovery("online", app.app_id),
            )
        try:
            self.client.authorize(app, login)
        except PortalError as exc:
            return AppResult(
                app.app_id,
                "failed",
                "authorize",
                f"创建并上线成功，但授权失败: {exc}",
                resolved.host,
                resolved.resource_label,
                self._recovery("authorize", app.app_id),
            )
        return AppResult(
            app.app_id,
            "success",
            "all",
            "创建、上线和授权全部完成",
            resolved.host,
            resolved.resource_label,
        )
