"""提供易读的终端输出和不泄露凭据的持久化日志。"""

from __future__ import annotations

import logging
import os
from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path
from typing import Optional

from rich.console import Console
from rich.logging import RichHandler
from rich.table import Table


@dataclass
class AppResult:
    app_id: str
    status: str
    stage: str
    message: str
    host: str = ""
    resource: str = ""
    recovery: str = ""
    duration_seconds: float = 0.0


@dataclass
class RunReport:
    results: list[AppResult] = field(default_factory=list)

    @property
    def succeeded(self) -> list[AppResult]:
        return [result for result in self.results if result.status == "success"]

    @property
    def failed(self) -> list[AppResult]:
        return [result for result in self.results if result.status == "failed"]

    @property
    def skipped(self) -> list[AppResult]:
        return [result for result in self.results if result.status == "skipped"]


def read_successful_app_ids(report_path: Path) -> set[str]:
    """读取生成的 Markdown 报告中结果为成功的应用 ID。"""

    if not report_path.exists() or not report_path.is_file():
        raise ValueError(f"结果报告不存在: {report_path}")
    successful: set[str] = set()
    for line in report_path.read_text(encoding="utf-8").splitlines():
        if not line.startswith("|"):
            continue
        fields = [
            field.strip().replace("\\|", "|")
            for field in line.strip().strip("|").split("|")
        ]
        if len(fields) >= 2 and fields[1] == "成功":
            successful.add(fields[0])
    if not successful:
        raise ValueError(f"结果报告中没有成功应用: {report_path}")
    return successful


def configure_logging(log_dir: Path) -> tuple[logging.Logger, Path, Console, str]:
    """创建独立运行日志和 Rich 终端日志记录器。"""

    log_dir.mkdir(parents=True, exist_ok=True)
    run_id = datetime.now().strftime("%Y%m%d-%H%M%S-%f")
    log_path = log_dir / f"app-manager-{run_id}.log"
    logger = logging.getLogger("app_manager")
    logger.setLevel(logging.INFO)
    logger.handlers.clear()
    logger.propagate = False

    file_handler = logging.FileHandler(log_path, encoding="utf-8")
    file_handler.setFormatter(
        logging.Formatter("%(asctime)s %(levelname)s %(message)s")
    )
    # run-minimal.sh 需要先捕获输出、解析报告路径，再把输出原样显示给用户。
    # 捕获时 stdout 不是 TTY，Rich 默认会关闭颜色；通过环境变量显式保留颜色。
    force_terminal = os.environ.get("APP_FORCE_COLOR", "").lower() in {
        "1",
        "true",
        "yes",
        "on",
    }
    console = Console(
        force_terminal=True if force_terminal else None,
        color_system="standard" if force_terminal else None,
    )
    rich_handler = RichHandler(
        console=console,
        show_time=True,
        show_path=False,
        rich_tracebacks=False,
        markup=False,
    )
    rich_handler.setFormatter(logging.Formatter("%(message)s"))
    logger.addHandler(file_handler)
    logger.addHandler(rich_handler)
    return logger, log_path, console, run_id


def render_summary(console: Console, report: RunReport, log_path: Path) -> None:
    """显示每行处理结果以及安全的恢复命令。"""

    table = Table(title="应用处理结果", show_lines=False)
    table.add_column("应用 ID", style="bold")
    table.add_column("结果")
    table.add_column("阶段")
    table.add_column("节点")
    table.add_column("资源")
    table.add_column("说明")
    for result in report.results:
        color = {"success": "green", "skipped": "yellow", "failed": "red"}.get(
            result.status, "white"
        )
        table.add_row(
            result.app_id,
            f"[{color}]{result.status}[/{color}]",
            result.stage,
            result.host or "-",
            result.resource or "-",
            result.message,
        )
    console.print(table)
    console.print(f"日志文件: {log_path}")
    recoveries = [result.recovery for result in report.results if result.recovery]
    if recoveries:
        console.print("可恢复命令:")
        for command in recoveries:
            console.print(f"  {command}")


def write_result_report(
    report_dir: Path,
    run_id: str,
    report: RunReport,
    *,
    action: str,
    config_path: Path,
    portal_config_path: Path,
    base_url: str,
) -> Path:
    """保存按执行阶段区分的 Markdown《应用处理结果》报告。"""

    report_dir.mkdir(parents=True, exist_ok=True)
    report_path = report_dir / f"app-manager-{action}-{run_id}.md"
    generated_at = datetime.now().astimezone().strftime("%Y-%m-%d %H:%M:%S %z")
    action_labels = {
        "validate": "本地校验",
        "preflight": "远程预检",
        "create": "创建应用",
        "online": "上线应用",
        "authorize": "授权应用",
        "offline": "下线应用",
        "delete": "删除应用",
        "all": "完整流程",
    }
    action_label = action_labels.get(action, action)

    lines = [
        f"# 应用处理结果 - {action_label}",
        "",
        f"- 运行 ID：`{run_id}`",
        f"- 生成时间：`{generated_at}`",
        f"- 执行命令：`{action}`",
        f"- 应用配置：`{config_path}`",
        f"- 门户配置：`{portal_config_path}`",
        f"- Base URL：`{base_url}`",
        f"- 成功：**{len(report.succeeded)}**",
        f"- 跳过：**{len(report.skipped)}**",
        f"- 失败：**{len(report.failed)}**",
        "",
        "| 应用 ID | 结果 | 阶段 | 节点 | 资源 | 耗时（秒） | 说明 |",
        "| --- | --- | --- | --- | --- | ---: | --- |",
    ]
    status_labels = {"success": "成功", "skipped": "跳过", "failed": "失败"}
    stage_labels = action_labels
    for result in report.results:
        values = (
            result.app_id,
            status_labels.get(result.status, result.status),
            stage_labels.get(result.stage, result.stage),
            result.host or "-",
            result.resource or "-",
            f"{result.duration_seconds:.2f}",
            result.message,
        )
        escaped = [
            str(value).replace("|", "\\|").replace("\n", " ") for value in values
        ]
        lines.append(f"| {' | '.join(escaped)} |")

    recoveries = [result.recovery for result in report.results if result.recovery]
    if recoveries:
        lines.extend(["", "## 可恢复命令", ""])
        lines.extend(f"```bash\n{command}\n```" for command in recoveries)

    lines.extend(
        [
            "",
            "> [!NOTE]",
            "> 报告不包含密码、Cookie、Token、Session ID 或完整认证响应。",
            "",
        ]
    )
    report_path.write_text("\n".join(lines), encoding="utf-8")
    return report_path
