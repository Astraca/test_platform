from __future__ import annotations

import argparse
import logging
import sys
from pathlib import Path
from typing import Iterable, List

from .client import PortalClient
from .config import (
    DEFAULT_INPUT_PATH,
    DEFAULT_DEPARTMENT_CATALOG_PATH,
    DEFAULT_LOG_DIR,
    DEFAULT_METADATA_DIR,
    DEFAULT_PORTAL_CONFIG_PATH,
    DEFAULT_REPORT_DIR,
    DEFAULT_ROLE_CATALOG_PATH,
    DEFAULT_ROLE_CATALOG_HISTORY_PATH,
    load_config,
)
from .errors import ConfigurationError, InputValidationError, PortalError, UserManagerError
from .input_data import map_department_records, parse_input
from .departments import load_department_catalog
from .metadata import MetadataError, MetadataStore
from .reporting import configure_logging, render_banner, render_notice, render_summary, write_reports
from .roles import load_role_catalog, parse_roles, sync_role_catalog
from .validation import validate_records
from .workflow import ItemResult, build_portal_snapshot, create_users, preflight


ACTIONS = ("validate", "preflight", "all")


def _parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="通过门户手工添加用户接口批量创建用户")
    parser.add_argument("action", choices=ACTIONS, help="执行状态：validate、preflight 或 all")
    parser.add_argument(
        "--input",
        default=str(DEFAULT_INPUT_PATH),
        help="用户名单，默认 input/user.csv",
    )
    parser.add_argument("--object-id", action="append", default=[], help="指定登录账号，可重复；不指定则处理全部账号")
    parser.add_argument("--role", action="append", default=[], help="默认角色，可重复；支持中文名或内部编码")
    parser.add_argument(
        "--confirm-portal-drift",
        action="store_true",
        help="旧格式名单同时填写路径和部门ID时，确认审阅门户部门ID漂移",
    )
    parser.add_argument("--fail-fast", action="store_true", help="首个普通行级失败后停止")
    parser.add_argument("--yes", action="store_true", help="确认 all 执行真实创建")
    parser.add_argument(
        "--existing-user",
        choices=("abort", "skip", "replace"),
        default="skip",
        help="已存在用户策略：skip 跳过（默认），abort 终止整批，replace 当前因删除接口未确认而阻塞",
    )
    parser.add_argument(
        "--confirm-existing-delete",
        action="store_true",
        help="确认覆盖策略可以删除已存在用户；当前仍需门户删除接口确认",
    )
    return parser


def _select(records, object_ids: Iterable[str]):
    object_ids = list(object_ids)
    if not object_ids:
        return records
    requested = set(object_ids)
    selected = [record for record in records if record.object_id in requested]
    missing = requested - {record.object_id for record in selected}
    if missing:
        raise UserManagerError("输入文件不存在指定账号: {}".format(", ".join(sorted(missing))))
    return selected


def _print_issues(error: InputValidationError, console) -> None:
    for issue in error.issues:
        console.print("[red]{}[/red]".format(issue.format()))


def _parse_and_map_records(args, role_catalog, department_catalog=None):
    selected = _select(
        parse_input(args.input, parse_roles(args.role, role_catalog), role_catalog),
        args.object_id,
    )
    if not any(record.department_id is not None for record in selected):
        return selected, selected, []
    if department_catalog is None:
        department_catalog = load_department_catalog(DEFAULT_DEPARTMENT_CATALOG_PATH)
    mapped, unresolved = map_department_records(selected, department_catalog)
    return selected, mapped, unresolved


def _unknown_department_policy(records, console, action: str) -> str:
    if not records:
        return "skip"
    ids = sorted({str(record.department_id) for record in records if record.department_id is not None})
    console.print("[yellow]提醒：以下部门ID在当前门户部门目录中不存在：{}[/yellow]".format("、".join(ids)))
    for record in records:
        console.print("[yellow]第 {} 行 {} 使用部门ID {}[/yellow]".format(record.row_number, record.object_id, record.department_id))
    if action != "all":
        console.print("[yellow]当前为{}，跳过这些用户并继续检查其他记录。正式执行时需要重新确认。[/yellow]".format("本地校验" if action == "validate" else "预检"))
        return "skip"
    if not sys.stdin.isatty():
        console.print("[yellow]当前终端不可交互，按 0 终止整批处理。[/yellow]")
        return "abort"
    while True:
        choice = console.input("请输入 0 终止整批，1 继续并跳过这些用户：").strip()
        if choice == "1":
            return "skip"
        if choice == "0":
            return "abort"
        console.print("[yellow]输入无效，请输入 0 终止或 1 继续。[/yellow]")


def _unknown_department_results(records, status: str, message: str) -> list[ItemResult]:
    return [
        ItemResult(record, status, "department", message.format(record.department_id), record.department_id)
        for record in records
    ]


def _department_abort_results(records, unresolved, mapped_message="用户选择终止整批，未执行预检") -> list[ItemResult]:
    unresolved_rows = {record.row_number for record in unresolved}
    results = []
    for record in records:
        if record.row_number in unresolved_rows:
            message = "部门ID {} 不存在，用户选择终止整批".format(record.department_id)
        else:
            message = mapped_message
        results.append(ItemResult(record, "failed", "department", message, record.department_id))
    return results


def _ordered_results(records, results):
    by_row = {result.record.row_number: result for result in results}
    return [by_row[record.row_number] for record in records if record.row_number in by_row]


def _department_labels(snapshot) -> dict[int, str]:
    labels = {}
    for item in (snapshot or {}).get("departments", []):
        try:
            department_id = int(item["dep_id"])
        except (KeyError, TypeError, ValueError):
            continue
        label = str(item.get("name_cn") or "").strip()
        name_en = str(item.get("name_en") or "").strip()
        if name_en:
            label = "{}({})".format(label, name_en) if label else name_en
        if label:
            labels[department_id] = label
    return labels


def _write_report(
    results,
    action: str,
    input_path: str,
    config,
    run_id: str,
    metadata_sync,
    portal_snapshot=None,
    blockers=(),
    confirmed_drift=(),
    department_labels=None,
    role_catalog_status="",
):
    return write_reports(
        results,
        action,
        input_path,
        config.base_url,
        DEFAULT_REPORT_DIR,
        run_id,
        portal_snapshot=portal_snapshot,
        blockers=blockers,
        confirmed_drift=confirmed_drift,
        metadata_status=metadata_sync.reason if metadata_sync else "",
        metadata_files=(
            {
                "metadata": str(metadata_sync.metadata_path),
                "departments": str(metadata_sync.departments_path),
                "roles": str(metadata_sync.roles_path),
            }
            if metadata_sync
            else None
        ),
        department_labels=department_labels,
        role_catalog_status=role_catalog_status,
    )


def main(argv: List[str] | None = None) -> int:
    args = _parser().parse_args(argv)
    logger, log_path, console, run_id = configure_logging(DEFAULT_LOG_DIR)
    try:
        # 三个动作都先检查固定门户配置；远程动作随后再拉取门户角色目录。
        config = load_config(DEFAULT_PORTAL_CONFIG_PATH)

        if args.action == "validate":
            role_catalog = load_role_catalog(DEFAULT_ROLE_CATALOG_PATH)
            selected, records, unresolved = _parse_and_map_records(args, role_catalog)
            policy = _unknown_department_policy(unresolved, console, args.action)
            if unresolved and policy == "abort":
                results = _department_abort_results(selected, unresolved, "用户选择终止整批，未执行本地校验")
                render_summary(console, results, args.action, log_path)
                console.print("[red]阻塞:[/red] 存在门户部门目录中不存在的部门ID，用户选择终止整批")
                paths = write_reports(
                    results,
                    args.action,
                    args.input,
                    config.base_url,
                    DEFAULT_REPORT_DIR,
                    run_id,
                    blockers=["存在门户部门目录中不存在的部门ID，用户选择终止整批"],
                )
                console.print("结果报告: {}".format(", ".join(str(path) for path in paths)))
                return 4
            validate_records(records)
            logger.info("RUN runId=%s action=%s input=%s selected=%s", run_id, args.action, args.input, ",".join(record.object_id for record in selected))
            results = [ItemResult(record, "success", "validated", "本地校验通过") for record in records]
            results.extend(
                _unknown_department_results(
                    unresolved,
                    "skipped",
                    "预检提醒：部门ID {} 不存在，已跳过该用户",
                )
            )
            results = _ordered_results(selected, results)
            render_summary(console, results, args.action, log_path)
            paths = write_reports(results, args.action, args.input, config.base_url, DEFAULT_REPORT_DIR, run_id)
            console.print("结果报告: {}".format(", ".join(str(path) for path in paths)))
            return 0

        if args.action == "all" and not args.yes:
            raise UserManagerError("all 会执行真实创建，必须显式提供 --yes")

        client = PortalClient(config)
        render_notice(console, "正在检查门户连通性: {}".format(config.base_url))
        client.check_connectivity()
        render_banner(console, "门户地址可访问")
        render_notice(console, "正在登录门户: {}".format(config.username))
        client.login()
        render_banner(console, "门户登录成功")

        remote_departments = client.get_department_tree()
        remote_roles = client.get_roles()
        remote_user_confs = client.get_user_confs()
        remote_user_groups = client.get_user_groups()
        portal_snapshot = build_portal_snapshot(remote_departments, remote_roles, remote_user_groups)
        metadata_sync = MetadataStore(DEFAULT_METADATA_DIR).sync(
            portal_snapshot,
            config.base_url,
            config.username,
        )
        role_sync = sync_role_catalog(
            DEFAULT_ROLE_CATALOG_PATH,
            remote_roles,
            DEFAULT_ROLE_CATALOG_HISTORY_PATH,
        )
        logger.info(
            "METADATA changed=%s reason=%s role_catalog_changed=%s role_catalog_reason=%s",
            metadata_sync.changed,
            metadata_sync.reason,
            role_sync.changed,
            role_sync.reason,
        )
        sync_reasons = []
        if metadata_sync.changed:
            sync_reasons.append(metadata_sync.reason)
        if role_sync.changed:
            sync_reasons.append(role_sync.reason)
        if sync_reasons:
            render_banner(console, "门户部门和角色配置已同步：{}".format("；".join(sync_reasons)))
        else:
            render_banner(console, "门户部门和角色配置未变化", "cyan")

        # 角色目录已由本次门户响应更新，必须重新加载后再解析批量文件。
        role_catalog = load_role_catalog(DEFAULT_ROLE_CATALOG_PATH)
        selected, records, unresolved = _parse_and_map_records(
            args,
            role_catalog,
            portal_snapshot["departments"],
        )
        policy = _unknown_department_policy(unresolved, console, args.action)
        unknown_results = []
        if unresolved and policy == "abort":
            results = _department_abort_results(selected, unresolved)
            department_labels = _department_labels(portal_snapshot)
            render_summary(console, results, args.action, log_path, department_labels)
            blockers = ["存在门户部门目录中不存在的部门ID，用户选择终止整批"]
            console.print("[red]阻塞:[/red] {}".format(blockers[0]))
            paths = _write_report(
                results,
                args.action,
                args.input,
                config,
                run_id,
                metadata_sync,
                portal_snapshot=portal_snapshot,
                blockers=blockers,
                department_labels=department_labels,
                role_catalog_status=role_sync.reason,
            )
            render_banner(console, "部门ID无法映射，整批已终止", "red")
            console.print("结果报告: {}".format(", ".join(str(path) for path in paths)))
            return 4
        unknown_results = _unknown_department_results(
            unresolved,
            "skipped",
            (
                "部门ID {} 不存在，按选择跳过"
                if args.action == "all"
                else "预检提醒：部门ID {} 不存在，已跳过该用户"
            ),
        )
        validate_records(records)
        logger.info("RUN runId=%s action=%s input=%s selected=%s", run_id, args.action, args.input, ",".join(record.object_id for record in selected))
        if not records:
            results = _ordered_results(selected, unknown_results)
            department_labels = _department_labels(portal_snapshot)
            render_summary(console, results, args.action, log_path, department_labels)
            paths = _write_report(
                results,
                args.action,
                args.input,
                config,
                run_id,
                metadata_sync,
                portal_snapshot=portal_snapshot,
                department_labels=department_labels,
                role_catalog_status=role_sync.reason,
            )
            console.print("结果报告: {}".format(", ".join(str(path) for path in paths)))
            return 0
        preflight_report = preflight(
            client,
            records,
            allow_portal_drift=args.confirm_portal_drift,
            existing_user_policy=args.existing_user,
            confirm_existing_delete=args.confirm_existing_delete,
            remote_departments=remote_departments,
            remote_roles=remote_roles,
            remote_user_confs=remote_user_confs,
            remote_user_groups=remote_user_groups,
        )

        if preflight_report.blocked:
            department_labels = _department_labels(preflight_report.portal_snapshot)
            results = _ordered_results(selected, list(preflight_report.items) + unknown_results)
            render_summary(console, results, args.action, log_path, department_labels)
            blockers = preflight_report.blockers + preflight_report.portal_drift
            for blocker in blockers:
                console.print("[red]阻塞:[/red] {}".format(blocker))
            paths = _write_report(
                results,
                args.action,
                args.input,
                config,
                run_id,
                metadata_sync,
                portal_snapshot=preflight_report.portal_snapshot,
                blockers=blockers,
                confirmed_drift=preflight_report.confirmed_drift,
                department_labels=department_labels,
                role_catalog_status=role_sync.reason,
            )
            render_banner(console, "门户状态与本地批量信息不一致，整批已阻塞", "red")
            console.print("结果报告: {}".format(", ".join(str(path) for path in paths)))
            return 4

        if args.action == "preflight":
            processed_results = preflight_report.items
        else:
            processed_results = create_users(client, preflight_report, args.fail_fast)
        results = _ordered_results(selected, list(processed_results) + unknown_results)
        department_labels = _department_labels(preflight_report.portal_snapshot)
        render_summary(console, results, args.action, log_path, department_labels)
        paths = _write_report(
            results,
            args.action,
            args.input,
            config,
            run_id,
            metadata_sync,
            portal_snapshot=preflight_report.portal_snapshot,
            blockers=preflight_report.blockers,
            confirmed_drift=preflight_report.confirmed_drift,
            department_labels=department_labels,
            role_catalog_status=role_sync.reason,
        )
        console.print("结果报告: {}".format(", ".join(str(path) for path in paths)))
        return 0 if all(item.status != "failed" for item in results) else 1
    except InputValidationError as exc:
        _print_issues(exc, console)
        logger.error("VALIDATION failed count=%s", len(exc.issues))
        console.print("日志文件: {}".format(log_path))
        return 2
    except (ConfigurationError, MetadataError, UserManagerError, ValueError) as exc:
        logger.error("ERROR type=%s message=%s", type(exc).__name__, exc)
        console.print("[red]{}[/red]".format(exc))
        console.print("日志文件: {}".format(log_path))
        return 3 if isinstance(exc, PortalError) else 2


if __name__ == "__main__":
    raise SystemExit(main())
