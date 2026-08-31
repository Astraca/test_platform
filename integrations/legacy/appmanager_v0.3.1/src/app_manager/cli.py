"""命令行入口以及稳定的进程退出码处理。"""

from __future__ import annotations

import argparse
import os
from pathlib import Path
from typing import Sequence

from .client import PortalClient, PortalError
from .config import (
    DEFAULT_BASE_URL,
    DEFAULT_PORTAL_CONFIG_PATH,
    DEFAULT_USERNAME,
    ConfigError,
    PortalConfig,
    load_config,
    load_portal_settings,
    validate_base_url,
    validate_password,
    validate_username,
)
from .reporting import (
    configure_logging,
    read_successful_app_ids,
    render_summary,
    write_result_report,
)
from .workflow import BatchRunner


ACTIONS = (
    "validate", "preflight", "create", "online", "offline", "authorize", "delete", "all"
)


def _parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="app",
        description="从 CSV 批量创建、上线并授权内部平台应用",
    )
    parser.add_argument("action", choices=ACTIONS)
    parser.add_argument("--config", type=Path, default=Path("api.csv"))
    parser.add_argument(
        "--portal-config",
        type=Path,
        default=DEFAULT_PORTAL_CONFIG_PATH,
        help="门户连接配置文件，默认 config/portal.ini",
    )
    parser.add_argument("--app-id", action="append", default=[])
    parser.add_argument("--all", action="store_true", dest="select_all")
    parser.add_argument(
        "--base-url",
        default=None,
        help="临时覆盖 portal.ini 中的 base_url",
    )
    parser.add_argument(
        "--username",
        default=None,
        help="临时覆盖 portal.ini 中的 username",
    )
    parser.add_argument(
        "--ca-bundle",
        default=None,
        help="临时覆盖 portal.ini 中的 ca_bundle",
    )
    parser.add_argument("--timeout", type=int, default=None)
    parser.add_argument("--log-dir", type=Path, default=Path("logs"))
    parser.add_argument(
        "--report-dir",
        type=Path,
        default=Path("reports"),
        help="Markdown 结果报告目录，默认 reports",
    )
    parser.add_argument(
        "--report",
        type=Path,
        default=None,
        help="下线/删除的安全范围：只允许处理该报告中结果为成功的应用",
    )
    parser.add_argument(
        "--yes",
        action="store_true",
        help="确认 offline/delete 的远程变更；delete 会先下线再删除",
    )
    parser.add_argument("--fail-fast", action="store_true")
    tls_group = parser.add_mutually_exclusive_group()
    tls_group.add_argument(
        "--insecure",
        action="store_true",
        dest="insecure",
        default=None,
        help="仅测试时跳过 TLS 校验；正式运行应配置内部 CA",
    )
    tls_group.add_argument(
        "--secure",
        action="store_false",
        dest="insecure",
        help="临时覆盖 portal.ini，强制启用 TLS 证书校验",
    )
    return parser


def run(argv: Sequence[str] | None = None) -> int:
    """执行一个命令行动作，并返回文档约定的进程退出码。"""

    args = _parser().parse_args(argv)
    logger, log_path, console, run_id = configure_logging(args.log_dir)
    try:
        if args.select_all and args.app_id:
            raise ConfigError("--all 与 --app-id 不能同时使用")
        portal = load_portal_settings(args.portal_config, os.environ)
        config_set = load_config(args.config)
        apps = config_set.select(args.app_id, args.select_all)
        if args.action in {"offline", "delete"}:
            if args.select_all:
                raise ConfigError(f"{args.action} 不允许使用 --all，必须显式指定 --app-id")
            if args.report is None:
                raise ConfigError(f"{args.action} 必须使用 --report 指定成功结果报告")
            if not args.yes:
                raise ConfigError(f"{args.action} 是远程变更操作，请追加 --yes 明确确认")
            try:
                successful_ids = read_successful_app_ids(args.report)
            except ValueError as exc:
                raise ConfigError(str(exc)) from exc
            outside = [app.app_id for app in apps if app.app_id not in successful_ids]
            if outside:
                raise ConfigError(
                    f"以下 appId 不在报告的成功列表中，已阻止操作: {', '.join(outside)}"
                )
        configured_base_url = args.base_url or portal.base_url
        configured_username = args.username or portal.username
        configured_ca_bundle = (
            args.ca_bundle if args.ca_bundle is not None else portal.ca_bundle
        )
        configured_timeout = (
            args.timeout if args.timeout is not None else portal.timeout_seconds
        )
        if configured_timeout <= 0:
            raise ConfigError("timeout 必须是正整数")
        configured_insecure = (
            args.insecure if args.insecure is not None else portal.insecure
        )
        # 本地 validate 不访问门户，因此允许文档中的 xxx 占位地址；
        # 其他远程命令必须使用实际门户地址。
        base_url = validate_base_url(
            configured_base_url, allow_placeholder=args.action == "validate"
        )
        username = validate_username(
            configured_username, allow_placeholder=args.action == "validate"
        )
        password = validate_password(
            portal.password, allow_placeholder=args.action == "validate"
        )
        logger.info(
            "RUN runId=%s action=%s config=%s portalConfig=%s baseUrl=%s "
            "selected=%s insecure=%s",
            run_id,
            args.action,
            args.config,
            args.portal_config,
            base_url,
            ",".join(app.app_id for app in apps),
            configured_insecure,
        )

        client = None
        login = None
        if args.action != "validate":
            verify_tls = (
                False if configured_insecure else (configured_ca_bundle or True)
            )
            client = PortalClient(
                PortalConfig(
                    base_url=base_url,
                    timeout_seconds=configured_timeout,
                    verify_tls=verify_tls,
                ),
                logger=logger,
            )
            try:
                console.print(f"正在检查门户连通性: {base_url}")
                client.check_connectivity()
                console.print("[green]门户地址可访问[/green]")
                login = client.login(username, password)
            except PortalError as exc:
                logger.error("全局连通性或登录失败: %s", exc)
                console.print(f"[red]连通性或登录失败:[/red] {exc}")
                console.print(f"日志文件: {log_path}")
                return 3

        report = BatchRunner(
            client,
            logger,
            config_path=str(args.config),
            portal_config_path=str(args.portal_config),
            fail_fast=args.fail_fast,
            insecure=configured_insecure,
        ).run(args.action, apps, login)
        render_summary(console, report, log_path)
        report_path = write_result_report(
            args.report_dir,
            run_id,
            report,
            action=args.action,
            config_path=args.config,
            portal_config_path=args.portal_config,
            base_url=base_url,
        )
        logger.info("REPORT path=%s", report_path)
        console.print(f"结果报告: {report_path}")
        return 1 if report.failed else 0
    except ConfigError as exc:
        logger.error("配置错误: %s", exc)
        console.print(f"[red]配置错误:[/red] {exc}")
        console.print(f"日志文件: {log_path}")
        return 2


def main() -> None:
    raise SystemExit(run())


if __name__ == "__main__":
    main()
