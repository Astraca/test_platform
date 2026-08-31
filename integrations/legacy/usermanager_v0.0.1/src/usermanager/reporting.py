from __future__ import annotations

import json
import logging
import os
from datetime import datetime
from pathlib import Path
from typing import Iterable, List, Mapping

from rich.console import Console
from rich.align import Align
from rich.logging import RichHandler
from rich.markup import escape
from rich.table import Table
from rich.text import Text

from .workflow import ItemResult


ACTION_LABELS = {
    "validate": "本地校验",
    "preflight": "远程预检",
    "all": "完整流程",
}
STATUS_LABELS = {"success": "成功", "skipped": "跳过", "failed": "失败"}
STAGE_LABELS = {
    "validated": "本地校验",
    "preflighted": "远程预检",
    "preflight": "远程预检",
    "portal_state": "门户状态",
    "existing": "用户已存在",
    "created": "用户创建",
    "create": "用户创建",
}


def render_banner(console: Console, message: str, style: str = "green") -> None:
    """在终端突出显示远程流程的关键状态。"""
    console.print()
    console.rule(message, characters="=", style=style)
    console.print()


def render_notice(console: Console, message: str, style: str = "cyan") -> None:
    """居中显示正在进行中的流程节点。"""
    console.print()
    console.print(Align.center(Text(message, style=style)))
    console.print()


def _department_text(result: ItemResult, department_labels: Mapping[int, str] | None = None) -> str:
    department_id = result.department_id
    if department_id is None:
        department_id = result.record.department_id
    if department_id is None:
        return "-"
    label = (department_labels or {}).get(department_id)
    if not label:
        path = result.record.department_path.strip("/")
        label = path.rsplit("/", 1)[-1] if path else ""
    return "ID：{}{}".format(department_id, "（{}）".format(label) if label else "")


def new_run_id() -> str:
    return datetime.now().strftime("%Y%m%d-%H%M%S-%f")


def configure_logging(log_dir: str | Path) -> tuple[logging.Logger, Path, Console, str]:
    log_dir = Path(log_dir)
    log_dir.mkdir(parents=True, exist_ok=True)
    run_id = new_run_id()
    log_path = log_dir / "usermanager-{}.log".format(run_id)
    logger = logging.getLogger("usermanager")
    logger.setLevel(logging.INFO)
    logger.handlers.clear()
    logger.propagate = False
    file_handler = logging.FileHandler(log_path, encoding="utf-8")
    file_handler.setFormatter(logging.Formatter("%(asctime)s %(levelname)s %(message)s"))
    force_color = os.environ.get("USERMANAGER_FORCE_COLOR", "").lower() in {"1", "true", "yes", "on"}
    no_color = (
        not force_color
        and os.environ.get("NO_COLOR", "").lower() in {"1", "true", "yes", "on"}
    )
    console = Console(
        force_terminal=True if force_color or not no_color else None,
        color_system="standard" if not no_color else None,
        no_color=no_color,
    )
    rich_handler = RichHandler(console=console, show_time=True, show_path=False, markup=False)
    # INFO 事件完整保留在文件日志，控制台只显示显式的流程节点和异常。
    rich_handler.setLevel(logging.WARNING)
    rich_handler.setFormatter(logging.Formatter("%(message)s"))
    logger.addHandler(file_handler)
    logger.addHandler(rich_handler)
    return logger, log_path, console, run_id


def render_summary(
    console: Console,
    results: Iterable[ItemResult],
    action: str,
    log_path: Path,
    department_labels: Mapping[int, str] | None = None,
) -> None:
    results = list(results)
    status_colors = {"success": "green", "skipped": "yellow", "failed": "red"}
    table = Table(title="用户处理结果 - {}".format(ACTION_LABELS.get(action, action)), show_lines=False)
    table.add_column("登录账号", style="bold")
    table.add_column("结果")
    table.add_column("阶段")
    table.add_column("部门")
    table.add_column("说明")
    for result in results:
        color = status_colors.get(result.status, "yellow")
        table.add_row(
            result.record.object_id,
            "[{}]{}[/{}]".format(color, STATUS_LABELS.get(result.status, result.status), color),
            STAGE_LABELS.get(result.stage, result.stage),
            _department_text(result, department_labels),
            escape(result.message),
        )
    console.print(table)
    success = sum(item.status == "success" for item in results)
    skipped = sum(item.status == "skipped" for item in results)
    failed = sum(item.status == "failed" for item in results)
    summary_color = "green" if failed == 0 else "red"
    console.print("[{}]{} 完成：成功 {} 条，跳过 {} 条，失败 {} 条[/{}]".format(summary_color, ACTION_LABELS.get(action, action), success, skipped, failed, summary_color))
    console.print("日志文件: {}".format(log_path))


def write_reports(
    results: Iterable[ItemResult],
    action: str,
    input_path: str,
    base_url: str,
    report_dir: str | Path,
    run_id: str,
    portal_snapshot: dict | None = None,
    blockers: Iterable[str] = (),
    confirmed_drift: Iterable[str] = (),
    metadata_status: str = "",
    metadata_files: dict[str, str] | None = None,
    department_labels: Mapping[int, str] | None = None,
    role_catalog_status: str = "",
) -> List[Path]:
    results = list(results)
    destination = Path(report_dir)
    destination.mkdir(parents=True, exist_ok=True)
    success = sum(item.status == "success" for item in results)
    skipped = sum(item.status == "skipped" for item in results)
    failed = sum(item.status == "failed" for item in results)
    blockers = list(blockers)
    confirmed_drift = list(confirmed_drift)
    summary = {
        "run_id": run_id,
        "generated_at": datetime.now().isoformat(timespec="seconds"),
        "action": action,
        "input": str(input_path),
        "base_url": base_url,
        "success": success,
        "skipped": skipped,
        "failed": failed,
        "existing_users": [item.record.object_id for item in results if item.stage == "existing"],
        "items": [item.as_dict() for item in results],
        "portal_state_blockers": blockers,
        "confirmed_portal_drift": confirmed_drift,
        "metadata_status": metadata_status,
        "metadata_files": metadata_files or {},
        "role_catalog_status": role_catalog_status,
    }
    paths: List[Path] = []
    if portal_snapshot is not None:
        snapshot_path = destination / "portal-snapshot-{}.json".format(run_id)
        snapshot_path.write_text(json.dumps(portal_snapshot, ensure_ascii=False, indent=2), encoding="utf-8")
        summary["portal_snapshot_file"] = str(snapshot_path)
        paths.append(snapshot_path)
    json_path = destination / "users-{}-{}.json".format(action, run_id)
    md_path = destination / "users-{}-{}.md".format(action, run_id)
    json_path.write_text(json.dumps(summary, ensure_ascii=False, indent=2), encoding="utf-8")
    lines = [
        "# 用户处理结果 - {}".format(ACTION_LABELS.get(action, action)),
        "",
        "- 运行 ID: `{}`".format(run_id),
        "- 生成时间: `{}`".format(summary["generated_at"]),
        "- 输入文件: `{}`".format(input_path),
        "- Base URL: `{}`".format(base_url),
        "- 成功: `{}`，跳过: `{}`，失败: `{}`".format(success, skipped, failed),
    ]
    if summary["existing_users"]:
        lines.append("- 已存在用户: `{}`".format("、".join(summary["existing_users"])))
    if metadata_status:
        lines.append("- 门户元数据同步: `{}`".format(metadata_status))
    if role_catalog_status:
        lines.append("- 本地角色目录同步: `{}`".format(role_catalog_status))
    if metadata_files:
        lines.extend([
            "- 门户元数据索引: `{}`".format(metadata_files.get("metadata", "")),
            "- 门户部门缓存: `{}`".format(metadata_files.get("departments", "")),
            "- 门户角色缓存: `{}`".format(metadata_files.get("roles", "")),
        ])
    if portal_snapshot is not None:
        lines.extend([
            "- 门户快照: `{}`".format(summary["portal_snapshot_file"]),
            "- 门户状态阻塞: `{}`".format("；".join(blockers) if blockers else "无"),
        ])
        if confirmed_drift:
            lines.append("- 已确认的门户漂移: `{}`".format("；".join(confirmed_drift)))
    lines.extend([
        "",
        "| 行号 | 登录账号 | 结果 | 阶段 | 部门 | 说明 |",
        "|---:|---|---|---|---:|---|",
    ])
    for item in results:
        message = item.message.replace("|", "\\|").replace("\n", " ")
        department_id = _department_text(item, department_labels)
        status = STATUS_LABELS.get(item.status, item.status)
        stage = STAGE_LABELS.get(item.stage, item.stage)
        lines.append("| {} | `{}` | {} | {} | {} | {} |".format(item.record.row_number, item.record.object_id, status, stage, department_id, message))
    lines.extend([
        "",
        "> 报告不包含密码、Cookie、Token、Session ID 或完整认证响应。",
    ])
    md_path.write_text("\n".join(lines) + "\n", encoding="utf-8")
    paths.extend([json_path, md_path])
    return paths
