import argparse
import json
import os
import sys
import time
import unicodedata
from concurrent.futures import Future, ThreadPoolExecutor
from dataclasses import dataclass, field, replace
from datetime import UTC, datetime
from pathlib import Path

from requests import RequestException
from selenium.common.exceptions import TimeoutException
from selenium.webdriver.common.by import By
from selenium.webdriver.support.ui import WebDriverWait

from .api_client import PortalApiClient
from .browser.selenium_driver import BrowserController
from .config import Config, ConfigError
from .network.probe import NetworkProbe
from .remote import (
    LinuxSessionSnapshot,
    RemoteNodeProbe,
    WindowsSessionCpuSnapshot,
    WindowsSessionManagerEvent,
    WindowsSnapshot,
    matching_windows_processes,
    new_windows_processes,
    new_windows_session_manager_events,
    new_windows_sessions,
    windows_logoff_confirmed,
    windows_processes_present,
    windows_session_ids,
    windows_session_ids_for_job,
    windows_session_ids_present,
    windows_session_processes,
    windows_sessions_present,
)
from .scenario import Scenario, load_scenarios
from .timeline.event import Event
from .timeline.recorder import TimelineRecorder

SESSION_ID_FIELDS = ("desktopId", "id", "jobId")
RELEASE_CONFIRMATION_POLLS = 3
REMOTE_RELEASE_GRACE_SECONDS = 15
MAX_SESSION_LIST_FAILURES = 3
REMOTE_PROCESS_ASSOCIATION_ATTEMPTS = 3
REMOTE_PROCESS_ASSOCIATION_DELAY_SECONDS = 1
REMOTE_LOG_ASSOCIATION_ATTEMPTS = 5
REMOTE_LOG_ASSOCIATION_DELAY_SECONDS = 1
# Keep the in-place LIVE counter and Linux process-tree CPU evidence current.
LIVE_UPDATE_INTERVAL_SECONDS = 1
CLI_APP_WIDTH = 30
CLI_STAGE_WIDTH = 10
CLI_SUMMARY_DETAIL_WIDTH = 40
CLI_SUMMARY_REMOTE_WIDTH = 42
_live_line_active = False


@dataclass(frozen=True)
class ValidationResult:
    scenario: Scenario
    outcome: str
    detail: str
    duration_seconds: float | None = None
    desktop_id: object | None = None
    remote_evidence: str = "未启用"
    reason: str = "-"


@dataclass(frozen=True)
class WindowsReleaseConfirmation:
    released: bool | None
    detail: str
    log_confirmed: bool | None
    resource_released: bool | None = None


@dataclass(frozen=True)
class LinuxReleaseConfirmation:
    released: bool | None
    detail: str


@dataclass
class _CpuMonitorState:
    executor: ThreadPoolExecutor
    future: Future | None = None
    sampled_at: float | None = None
    errors: list[str] = field(default_factory=list)
    windows_snapshots: list[WindowsSessionCpuSnapshot] = field(default_factory=list)
    last_text: str = ""


def _log(message: str, *, replace: bool = False) -> None:
    global _live_line_active
    text = f"[session-test] {message}"
    if replace and sys.stdout.isatty():
        print(f"\r\033[2K{text}", end="", flush=True)
        _live_line_active = True
    else:
        if _live_line_active and sys.stdout.isatty():
            print()
        print(text, flush=True)
        _live_line_active = False


def _dicts(value: object):
    if isinstance(value, dict):
        yield value
        for child in value.values():
            yield from _dicts(child)
    elif isinstance(value, list):
        for child in value:
            yield from _dicts(child)


def _number(value: object) -> int | float | None:
    if value is None or value == "":
        return None
    try:
        number = float(value)
    except (TypeError, ValueError):
        return None
    return int(number) if number.is_integer() else number


def _session_rows(payload: object, appid: str, desktop_id: object = None) -> list[dict]:
    rows = [row for row in _dicts(payload) if isinstance(row, dict) and row.get("appId") == appid]
    if desktop_id not in (None, ""):
        expected = str(desktop_id)
        return [row for row in rows if any(str(row.get(field, "")) == expected
                                           for field in SESSION_ID_FIELDS)]
    return rows


def _monitor_values(row: dict) -> dict[str, object]:
    runtime = _number(row.get("runTimeSecond"))
    idle = _number(row.get("idleTimeSecond"))
    remaining = _number(row.get("idleRemainingTimeSecond"))
    # graphicList can expose a running row before the idle timer is initialized.
    # Treat the all-zero pair as unavailable instead of as an expired timer.
    if idle == 0 and remaining == 0:
        idle = None
        remaining = None
    return {"status": row.get("status"), "runTimeSecond": runtime,
            "idleTimeSecond": idle, "idleRemainingTimeSecond": remaining}


def _status_text(status: object, runtime: object = None) -> str:
    if status in (None, "") and runtime in (None, 0, "0"):
        return "启动中"
    return {"running": "运行中", "stopped": "已停止", "starting": "启动中",
            "error": "错误"}.get(str(status).lower(), str(status or "未知"))


def _friendly_monitor_line(appid: str, values: dict[str, object]) -> str:
    return _app_line(appid, "LIVE", _monitor_detail(values))


def _monitor_detail(values: dict[str, object]) -> str:
    runtime = values["runTimeSecond"]
    status = _status_text(values["status"], runtime)
    idle = values["idleTimeSecond"]
    remaining = values["idleRemainingTimeSecond"]
    if idle is None and remaining is None:
        timer = "空闲计时器初始化中"
    else:
        timer = f"空闲 {idle}s，剩余 {remaining}s"
    return f"{status} | 运行 {runtime}s | {timer}"


def _live_update_due(last_update_at: float | None, now: float | None = None) -> bool:
    """Keep durable logs readable while retaining regular progress information."""
    current = time.monotonic() if now is None else now
    return last_update_at is None or current - last_update_at >= LIVE_UPDATE_INTERVAL_SECONDS


def _duration_text(seconds: float | None) -> str:
    if seconds is None:
        return "-"
    return f"{seconds:.1f}s ({seconds / 60:.2f}m)"


def _brief_detail(result: ValidationResult) -> str:
    """Keep result rows scannable; detailed diagnostics are logged when observed."""
    detail = result.detail
    if "CPU 空闲策略符合预期" in detail:
        return "CPU 策略通过"
    if result.outcome == "PASS" and "回收" in detail:
        return "门户已回收"
    if "监控窗口内未看到目标会话" in detail:
        return "未发现目标会话"
    if "监控窗口结束时会话仍存在" in detail:
        return "会话未回收"
    if "启动响应未返回 desktopId" in detail:
        return "未返回 desktopId"
    if "启动请求返回 HTTP" in detail:
        return detail
    if "会话列表" in detail and "失败" in detail:
        return "会话列表失败"
    return _display_truncate(detail, CLI_SUMMARY_DETAIL_WIDTH)


def _result_line(result: ValidationResult) -> str:
    desktop = f" | desktopId={result.desktop_id}" if result.desktop_id else ""
    return _app_line(result.scenario.appid, result.outcome,
                     f"说明 {_brief_detail(result)} | 耗时 {_duration_text(result.duration_seconds)}"
                     f" | 远程 {result.remote_evidence}{desktop}")


def _format_seconds(seconds: float | None) -> str:
    if seconds is None:
        return "-"
    minutes, remaining = divmod(round(seconds), 60)
    return f"{minutes}m{remaining:02d}s"


def _style_outcome(outcome: str) -> str:
    if not sys.stdout.isatty() or os.environ.get("NO_COLOR"):
        return outcome
    color = {"PASS": "32", "FAIL": "31", "WARN": "33", "SKIP": "36"}.get(outcome)
    return f"\033[{color}m{outcome}\033[0m" if color else outcome


def _display_width(value: str) -> int:
    return sum(0 if unicodedata.combining(char) else 2
               if unicodedata.east_asian_width(char) in {"F", "W"} else 1 for char in value)


def _display_pad(value: str, width: int) -> str:
    return value + " " * max(0, width - _display_width(value))


def _display_truncate(value: str, width: int) -> str:
    if _display_width(value) <= width:
        return value
    suffix = "..."
    values = []
    used = 0
    for char in value:
        char_width = _display_width(char)
        if used + char_width + _display_width(suffix) > width:
            break
        values.append(char)
        used += char_width
    return "".join(values) + suffix


def _app_line(appid: str, stage: str, detail: str) -> str:
    return (f"{_display_pad(_display_truncate(appid, CLI_APP_WIDTH), CLI_APP_WIDTH)} | "
            f"{_display_pad(_display_truncate(stage, CLI_STAGE_WIDTH), CLI_STAGE_WIDTH)} | {detail}")


def _summary_table(results: list[ValidationResult]) -> list[str]:
    headers = ("结果", "应用", "设定空闲", "实际至确认", "偏差", "说明", "原因", "远程确认")
    rows = []
    for result in results:
        configured = result.scenario.idle_timeout_sec
        actual = result.duration_seconds
        delta = f"{actual - configured:+.1f}s" if configured is not None and actual is not None else "-"
        rows.append((result.outcome, result.scenario.appid, _format_seconds(configured),
                     _format_seconds(actual), delta,
                     _brief_detail(result), result.reason,
                     _display_truncate(result.remote_evidence, CLI_SUMMARY_REMOTE_WIDTH)))
    widths = [max(_display_width(header), *(_display_width(row[index]) for row in rows))
              for index, header in enumerate(headers)]
    border = "+" + "+".join("-" * (width + 2) for width in widths) + "+"
    lines = [border, "| " + " | ".join(_display_pad(header, widths[index])
                                           for index, header in enumerate(headers)) + " |", border]
    lines.extend("| " + " | ".join(_display_pad(value, widths[index])
                                     for index, value in enumerate(row)) + " |" for row in rows)
    lines.append(border)
    return lines


def _print_summary(results: list[ValidationResult]) -> None:
    counts = {outcome: sum(result.outcome == outcome for result in results)
              for outcome in ("PASS", "FAIL", "WARN", "SKIP")}
    _log("=" * 72)
    _log("验证汇总")
    for line in _summary_table(results):
        for outcome in ("PASS", "FAIL", "WARN", "SKIP"):
            line = line.replace(f" {outcome} ", f" {_style_outcome(outcome)} ")
        _log(line)
    _log(f"总计 {len(results)} | PASS {counts['PASS']} | FAIL {counts['FAIL']}"
         f" | WARN {counts['WARN']} | SKIP {counts['SKIP']}")
    _log("=" * 72)


def _windows_session_ids_text(session_ids: dict[str, frozenset[int]]) -> str:
    return ", ".join(f"{node_name}:SessionId={session_id}"
                     for node_name, ids in sorted(session_ids.items()) for session_id in sorted(ids))


def _linux_snapshot_text(snapshots: list[LinuxSessionSnapshot]) -> str:
    return "；".join(
        f"{snapshot.node_name}:日志已找到，进程 {len(snapshot.processes)} 个"
        + (f"，CPU {snapshot.session_cpu_percent:.1f}%"
           f"（进程和 {snapshot.process_cpu_percent:.1f}%/{snapshot.logical_cpus}核）"
           if snapshot.session_cpu_percent is not None
           and snapshot.process_cpu_percent is not None
           and snapshot.logical_cpus else "")
        for snapshot in snapshots
    )


def _linux_cpu_text(snapshots: list[LinuxSessionSnapshot]) -> str:
    """Format node-normalized CPU evidence without dumping process lists."""
    values = []
    for snapshot in snapshots:
        if (snapshot.session_cpu_percent is None or snapshot.process_cpu_percent is None
                or not snapshot.logical_cpus):
            continue
        value = (f"{snapshot.session_cpu_percent:.1f}%"
                 f"（进程和 {snapshot.process_cpu_percent:.1f}%/{snapshot.logical_cpus}核）")
        values.append(f"{snapshot.node_name} {value}")
    return "；".join(values) if values else "Linux CPU 未采集"


def _linux_cpu_above_threshold(snapshots: list[LinuxSessionSnapshot], threshold: float | None) -> bool:
    return threshold is not None and any(
        snapshot.session_cpu_percent is not None and snapshot.session_cpu_percent >= threshold
        for snapshot in snapshots
    )


def _windows_cpu_text(snapshots: list[WindowsSessionCpuSnapshot]) -> str:
    values = []
    for snapshot in snapshots:
        value = (f"{snapshot.session_cpu_percent:.1f}%"
                 f"（进程和 {snapshot.process_cpu_percent:.1f}%/{snapshot.logical_cpus}核，"
                 f"{snapshot.process_count}进程）")
        values.append(f"{snapshot.node_name} {value}")
    return "；".join(values) if values else "Windows CPU 未采集"


def _windows_cpu_above_threshold(snapshots: list[WindowsSessionCpuSnapshot],
                                 threshold: float | None) -> bool:
    return threshold is not None and any(
        snapshot.session_cpu_percent >= threshold for snapshot in snapshots
    )


def _refresh_session_cpu_monitor(
    state: _CpuMonitorState,
    probe: RemoteNodeProbe,
    app_os: str | None,
    desktop_id: object,
    windows_session_ids: dict[str, frozenset[int]],
    windows_process_name: str | None,
    threshold: float | None,
    linux_snapshots: list[LinuxSessionSnapshot],
    now: float,
) -> tuple[str | None, str | None, bool, bool, list[LinuxSessionSnapshot]]:
    """Advance at most one background CPU sample without blocking LIVE output."""
    platform = None
    if app_os == "linux" and probe.linux_enabled():
        platform = "linux"
    elif app_os == "windows" and probe.windows_enabled() and windows_session_ids and windows_process_name:
        platform = "windows"
    if state.future is not None and state.future.done():
        try:
            snapshots, state.errors = state.future.result()
        except (OSError, RuntimeError, ValueError) as exc:
            snapshots, state.errors = [], [type(exc).__name__]
        state.future = None
        state.sampled_at = now
        if platform == "linux":
            linux_snapshots = snapshots
        elif platform == "windows":
            state.windows_snapshots = snapshots
    if platform is None:
        return None, None, False, False, linux_snapshots
    if state.future is None:
        if platform == "linux":
            state.future = state.executor.submit(probe.linux_session_snapshots, desktop_id)
        else:
            state.future = state.executor.submit(
                probe.windows_session_cpu_snapshots, windows_session_ids, windows_process_name
            )
    label = "Linux" if platform == "linux" else "Windows"
    if state.errors:
        return platform, f"{label} CPU 查询失败", False, False, linux_snapshots
    if platform == "linux":
        if not any(snapshot.log_path for snapshot in linux_snapshots):
            return platform, "Linux CPU 采集中", False, False, linux_snapshots
        cpu_text = _linux_cpu_text(linux_snapshots)
        active = (_linux_cpu_above_threshold(linux_snapshots, threshold)
                  and state.sampled_at is not None and now - state.sampled_at <= 5)
    else:
        if not state.windows_snapshots:
            return platform, "Windows CPU 采集中", False, False, linux_snapshots
        cpu_text = _windows_cpu_text(state.windows_snapshots)
        active = (_windows_cpu_above_threshold(state.windows_snapshots, threshold)
                  and state.sampled_at is not None and now - state.sampled_at <= 5)
    state.last_text = cpu_text
    return platform, cpu_text, active, True, linux_snapshots


def _merge_windows_session_ids(*mappings: dict[str, frozenset[int]]) -> dict[str, frozenset[int]]:
    values: dict[str, set[int]] = {}
    for mapping in mappings:
        for node_name, session_ids in mapping.items():
            values.setdefault(node_name, set()).update(session_ids)
    return {node_name: frozenset(session_ids) for node_name, session_ids in values.items()}


def _windows_release_subject(expected_sessions: list[WindowsSnapshot],
                             expected_processes: list[WindowsSnapshot]) -> str:
    if expected_processes:
        return "Windows 当前用户目标进程 PID"
    if expected_sessions:
        return "Windows 临时用户/SessionId"
    return "Windows 日志关联 SessionId"


def _is_realname_application(scenario: Scenario) -> bool:
    return "realname" in scenario.appid.lower()


def _is_shared_session_application(scenario: Scenario) -> bool:
    value = (scenario.source or {}).get("shareSession")
    if value not in (None, ""):
        return str(value).strip().casefold() in {"1", "true", "yes", "y"}
    return "multiapp" in scenario.appid.casefold()


def _windows_process_name(scenario: Scenario) -> str | None:
    app_path = (scenario.source or {}).get("appPath")
    if not app_path:
        return None
    return str(app_path).replace("/", "\\").rsplit("\\", 1)[-1] or None


def _windows_temporary_user_pattern(config: Config) -> str | None:
    for node in config.ssh_nodes:
        if node.get("enabled") and str(node.get("os", "")).lower() == "windows":
            value = node.get("temporary_user_pattern")
            return str(value) if value else None
    return None


def _session_list_failure_detail(exc: Exception, response: object | None) -> str:
    if response is None:
        return type(exc).__name__
    status = getattr(response, "status_code", "?")
    headers = getattr(response, "headers", {})
    content = getattr(response, "content", b"")
    content_type = headers.get("content-type", "-") if hasattr(headers, "get") else "-"
    return f"{type(exc).__name__} (HTTP {status}, {content_type}, {len(content)}B)"


def _resolve_portal_scenario(client: PortalApiClient, scenario: Scenario) -> tuple[Scenario | None, str | None]:
    """Fill policy and runtime fields from the portal's authoritative app metadata."""
    if not scenario.appid.strip():
        return None, "未填写 appId"
    try:
        response = client.get_app_info(scenario.appid)
        response.raise_for_status()
        payload = response.json()
    except (RequestException, ValueError) as exc:
        return None, f"应用查询失败：{type(exc).__name__}"
    data = payload.get("data") if isinstance(payload, dict) else None
    if not isinstance(data, dict) or not data.get("appId"):
        return None, "应用不存在或无权访问"
    merged = dict(scenario.source or {})
    merged.update(data)
    idle_value = data.get("idleTime")
    cpu_value = data.get("idleCpuThreshold")
    try:
        idle_seconds = int(float(idle_value) * 60) if idle_value not in (None, "") else None
    except (TypeError, ValueError):
        idle_seconds = None
    try:
        cpu_percent = float(cpu_value) if cpu_value not in (None, "") else None
    except (TypeError, ValueError):
        cpu_percent = None
    return replace(
        scenario,
        appid=str(data.get("appId", scenario.appid)),
        appname=str(data.get("appName") or scenario.appname),
        idle_timeout_sec=idle_seconds,
        cpu_percent=cpu_percent,
        source=merged,
        app_os=str(data.get("appOs") or scenario.app_os or "").lower() or None,
    ), None


def _portal_logout_accepted(response: object) -> bool:
    """Treat an explicit portal isSuccess=false as a failed logout request."""
    if not getattr(response, "ok", False):
        return False
    try:
        payload = response.json()
    except ValueError:
        return True
    if not isinstance(payload, dict) or "isSuccess" not in payload:
        return True
    return str(payload["isSuccess"]).strip().casefold() in {"1", "true", "yes"}


def _confirm_windows_release(probe: RemoteNodeProbe, appid: str,
                             expected_sessions: list[WindowsSnapshot],
                             expected_processes: list[WindowsSnapshot], process_username: str | None,
                             process_name: str | None,
                             log_baseline: list[WindowsSessionManagerEvent] | None,
                             log_session_ids: dict[str, frozenset[int]],
                             initial_resource_process_count: int | None,
                             shared_session: bool) -> WindowsReleaseConfirmation:
    deadline = time.monotonic() + REMOTE_RELEASE_GRACE_SECONDS
    expected_session_ids = _merge_windows_session_ids(
        windows_session_ids(expected_sessions, expected_processes), log_session_ids)
    release_subject = _windows_release_subject(expected_sessions, expected_processes)
    reported_events: set[WindowsSessionManagerEvent] = set()
    log_errors: list[str] = []
    while True:
        snapshots, errors = probe.windows_snapshots(process_username, process_name, expected_session_ids)
        if errors:
            return WindowsReleaseConfirmation(None, f"Windows 节点查询失败：{'；'.join(errors)}", None)
        sessions_present = windows_sessions_present(expected_sessions, snapshots)
        processes_present = windows_processes_present(expected_processes, snapshots)
        session_ids_present = windows_session_ids_present(expected_session_ids, snapshots)
        resource_process_count = len(windows_session_processes(snapshots, expected_session_ids))
        log_confirmed: bool | None = None
        if log_baseline is not None and expected_session_ids:
            events, log_errors = probe.windows_session_manager_events()
            if not log_errors:
                new_events = new_windows_session_manager_events(log_baseline, events)
                target_events = [event for event in new_events
                                 if event.session_id in expected_session_ids.get(event.node_name, frozenset())]
                for event in target_events:
                    if event not in reported_events:
                        _log(_app_line(appid, "远程",
                                      f"Windows 日志：{event.event_type} SessionId={event.session_id}"))
                        reported_events.add(event)
                log_confirmed = windows_logoff_confirmed(target_events, expected_session_ids)
        remote_released = not sessions_present and not processes_present and not session_ids_present
        process_detail = (f"；资源会话进程 {initial_resource_process_count} -> {resource_process_count}"
                          if initial_resource_process_count is not None else "")
        if remote_released and (log_baseline is None or not expected_session_ids):
            return WindowsReleaseConfirmation(True, f"{release_subject} 已消失{process_detail}", None, True)
        if remote_released and log_confirmed:
            return WindowsReleaseConfirmation(True,
                                              f"{release_subject} 已消失{process_detail}；"
                                              "Windows 日志 LOGOFF/WTSLogoffSession 已确认", True, True)
        if time.monotonic() >= deadline:
            if not remote_released:
                if shared_session:
                    return WindowsReleaseConfirmation(
                        True, f"门户应用已释放；共享资源会话仍在（进程数 {resource_process_count}）",
                        log_confirmed, False)
                return WindowsReleaseConfirmation(False, f"{release_subject} 在 15s 宽限期后仍存在",
                                                  log_confirmed)
            detail = f"{release_subject} 已消失"
            if log_errors:
                return WindowsReleaseConfirmation(None, f"{detail}；Windows 日志查询失败：{'；'.join(log_errors)}",
                                                  None)
            return WindowsReleaseConfirmation(True, f"{detail}{process_detail}；Windows 日志未在 15s 内确认",
                                              False, True)
        time.sleep(1)


def _associate_linux_session(probe: RemoteNodeProbe,
                             desktop_id: object) -> tuple[list[LinuxSessionSnapshot], list[str], int]:
    """Wait briefly for the per-desktop session directory to be created on Linux."""
    last_errors: list[str] = []
    snapshots: list[LinuxSessionSnapshot] = []
    attempts = 0
    for attempts in range(1, REMOTE_LOG_ASSOCIATION_ATTEMPTS + 1):
        snapshots, errors = probe.linux_session_snapshots(desktop_id)
        if errors:
            last_errors = errors
        else:
            last_errors = []
            if any(snapshot.log_path for snapshot in snapshots):
                return snapshots, [], attempts
        if attempts < REMOTE_LOG_ASSOCIATION_ATTEMPTS:
            time.sleep(REMOTE_LOG_ASSOCIATION_DELAY_SECONDS)
    return snapshots, last_errors, attempts


def _confirm_linux_release(probe: RemoteNodeProbe,
                           desktop_id: object) -> LinuxReleaseConfirmation:
    """Confirm a desktop-specific Linux teardown without relying on global processes."""
    deadline = time.monotonic() + REMOTE_RELEASE_GRACE_SECONDS
    last_snapshots: list[LinuxSessionSnapshot] = []
    last_errors: list[str] = []
    while True:
        snapshots, errors = probe.linux_session_snapshots(desktop_id)
        if errors:
            last_errors = errors
        else:
            last_errors = []
            last_snapshots = snapshots
            matching = [snapshot for snapshot in snapshots if snapshot.log_path]
            processes = [process for snapshot in matching for process in snapshot.processes]
            completed = matching and all(snapshot.stop_completed for snapshot in matching)
            if completed and not processes:
                return LinuxReleaseConfirmation(
                    True,
                    "Linux 停止日志 done: 已确认；JHAppSession -sid 进程已退出",
                )
        if time.monotonic() >= deadline:
            matching = [snapshot for snapshot in last_snapshots if snapshot.log_path]
            processes = [process for snapshot in matching for process in snapshot.processes]
            if last_errors:
                return LinuxReleaseConfirmation(None, f"Linux 节点查询失败：{'；'.join(last_errors)}")
            if processes:
                pids = ", ".join(str(process.pid) for process in processes)
                return LinuxReleaseConfirmation(False,
                                                f"Linux JHAppSession -sid 进程在 15s 宽限期后仍存在：PID {pids}")
            if not matching:
                return LinuxReleaseConfirmation(None, "Linux 会话日志目录未找到，无法确认远程释放")
            return LinuxReleaseConfirmation(None,
                                            "Linux JHAppSession 进程已退出，但停止日志未出现 done: 确认")
        time.sleep(1)


def _associate_windows_realname_process(
    probe: RemoteNodeProbe,
    before: list[WindowsSnapshot],
    username: str,
    process_name: str,
) -> tuple[list[WindowsSnapshot], bool, list[str], int]:
    """Allow the remote process a short startup window after portal confirmation."""
    last_errors: list[str] = []
    attempts = 0
    for attempts in range(1, REMOTE_PROCESS_ASSOCIATION_ATTEMPTS + 1):
        snapshots, errors = probe.windows_snapshots(username, process_name)
        if errors:
            last_errors = errors
        else:
            last_errors = []
            expected = new_windows_processes(before, snapshots, username, process_name)
            if expected:
                return expected, False, [], attempts
            # A realname application can reuse an already-running process. It is
            # still useful evidence, but must be distinguished from a new PID.
            expected = matching_windows_processes(snapshots, username, process_name)
            if expected:
                return expected, True, [], attempts
        if attempts < REMOTE_PROCESS_ASSOCIATION_ATTEMPTS:
            time.sleep(REMOTE_PROCESS_ASSOCIATION_DELAY_SECONDS)
    return [], False, last_errors, attempts


def _associate_windows_log_session(
    probe: RemoteNodeProbe,
    baseline: list[WindowsSessionManagerEvent],
    desktop_id: object,
) -> tuple[dict[str, frozenset[int]], list[str], int]:
    """Wait for JHSessionManager to write the getSession job-to-session mapping."""
    last_errors: list[str] = []
    attempts = 0
    for attempts in range(1, REMOTE_LOG_ASSOCIATION_ATTEMPTS + 1):
        events, errors = probe.windows_session_manager_events()
        if errors:
            last_errors = errors
        else:
            last_errors = []
            new_events = new_windows_session_manager_events(baseline, events)
            session_ids = windows_session_ids_for_job(new_events, desktop_id)
            if session_ids:
                return session_ids, [], attempts
        if attempts < REMOTE_LOG_ASSOCIATION_ATTEMPTS:
            time.sleep(REMOTE_LOG_ASSOCIATION_DELAY_SECONDS)
    return {}, last_errors, attempts


def discover(scenario: Scenario | None = None) -> int:
    config = Config.from_env()
    if scenario:
        config = config.__class__(**{**config.__dict__, "target_app": scenario.appid})
    run_dir = Path("artifacts") / datetime.now(UTC).strftime("%Y%m%dT%H%M%SZ")
    run_dir.mkdir(parents=True, exist_ok=True)
    timeline = TimelineRecorder(run_dir / "timeline.jsonl")
    browser = BrowserController(config.width, config.height)
    probe = NetworkProbe(browser.driver, run_dir)
    records: list[dict] = []
    try:
        _log(f"验证开始：启动 Chrome，显示尺寸 {config.width}x{config.height}")
        timeline.record(Event("BROWSER_STARTED", "runner"))
        _log("预检完成：访问登录页")
        browser.driver.get(config.login_url)
        timeline.record(Event("LOGIN_PAGE_LOADED", "browser", url=browser.driver.current_url))
        inputs = browser.driver.find_elements(By.CSS_SELECTOR, "input")
        username = next((e for e in inputs if e.is_displayed() and e.is_enabled() and (e.get_attribute("type") or "").lower() in ("email", "text") and any(v in (e.get_attribute(a) or "").lower() for a in ("name", "id", "placeholder") for v in ("user", "email", "login"))), None)
        password = next((e for e in inputs if e.is_displayed() and e.is_enabled() and (e.get_attribute("type") or "").lower() == "password"), None)
        if username is None or password is None:
            raise RuntimeError("Could not discover stable username/password inputs; inspect failure.html.")
        username.send_keys(config.username)
        password.send_keys(config.password)
        controls = browser.driver.find_elements(By.CSS_SELECTOR, "button, input[type='submit'], input[type='button'], [role='button']")
        submit = next((e for e in controls if e.is_displayed() and e.is_enabled() and any(v in (e.text or e.get_attribute("value") or "").lower() for v in ("sign in", "log in", "login", "submit", "登"))), None)
        if submit is None:
            raise RuntimeError("Could not discover a stable login submit control; inspect failure.html.")
        timeline.record(Event("LOGIN_SUBMITTED", "runner"))
        _log("进入登录：已提交凭据，等待门户")
        submit.click()
        portal_path = config.portal_url.rstrip("/").split("/", 3)[-1]
        WebDriverWait(browser.driver, 20).until(lambda d: portal_path in d.current_url)
        timeline.record(Event("LOGIN_SUCCEEDED", "browser", url=browser.driver.current_url))
        timeline.record(Event("PORTAL_READY", "browser", url=browser.driver.current_url))
        _log(f"登录成功：门户已就绪 ({browser.driver.current_url})")
        timeline.record(Event("BEFORE_APP_LAUNCH", "runner"))
        _log(f"准备启动应用：{config.target_app}")
        target = next((e for e in browser.driver.find_elements(By.CSS_SELECTOR, "[aria-label], [data-testid], [data-app], a, button") if e.is_displayed() and config.target_app.lower() in ((e.text or "") + " " + (e.get_attribute("aria-label") or "") + " " + (e.get_attribute("data-testid") or "")).lower()), None)
        if target is not None:
            target.click()
        elif config.target_app_x is not None and config.target_app_y is not None:
            browser.driver.execute_script("window.scrollTo(0, 0)")
            from selenium.webdriver.common.action_chains import ActionChains
            ActionChains(browser.driver).move_by_offset(config.target_app_x, config.target_app_y).double_click().perform()
        else:
            raise RuntimeError("Portal is Canvas-based; set TARGET_APP_X and TARGET_APP_Y from an inspected screenshot.")
        try:
            launch_button = WebDriverWait(browser.driver, 5).until(
                lambda d: next((e for e in d.find_elements(By.XPATH, "//*[contains(normalize-space(.), '启动新会话') or contains(translate(normalize-space(.), 'ABCDEFGHIJKLMNOPQRSTUVWXYZ', 'abcdefghijklmnopqrstuvwxyz'), 'start new session')]")
                                if e.is_displayed() and e.is_enabled()
                                and any(word in (e.text or e.get_attribute("value") or "").lower()
                                        for word in ("启动新会话", "start new session", "start session"))), None)
            )
            launch_button.click()
            _log("启动参数已确认：已提交新会话")
        except TimeoutException:
            _log("未发现启动参数确认按钮：继续采集当前会话事件")
        timeline.record(Event("APP_LAUNCH_TRIGGERED", "browser"))
        _log("应用启动已触发：采集 WebSocket 和 HTTP 事件")
        if scenario:
            _log(f"监控开始：空闲等待 {scenario.wait_seconds} 秒，间隔由 config.toml 控制")
            deadline = time.monotonic() + scenario.wait_seconds
            while time.monotonic() < deadline:
                records.extend(probe.drain())
                remaining = max(0, int(deadline - time.monotonic()))
                _log(f"监控状态：WebSocket 状态待采集，剩余 {remaining} 秒")
                time.sleep(min(config.monitor_interval_ms / 1000, max(0.1, deadline - time.monotonic())))
        records.extend(probe.drain())
        probe.write(records)
        (run_dir / "summary.json").write_text(json.dumps({"status": "success", "records": len(records)}, indent=2), encoding="utf-8")
        _log(f"验证完成：{len(records)} 条事件，证据目录 {run_dir}")
        return 0
    except Exception as exc:
        (run_dir / "failure.html").write_text(browser.driver.page_source, encoding="utf-8")
        browser.driver.save_screenshot(str(run_dir / "failure.png"))
        records.extend(probe.drain())
        probe.write(records)
        (run_dir / "summary.json").write_text(json.dumps({"status": "failed", "error": str(exc), "records": len(records)}, indent=2), encoding="utf-8")
        raise
    finally:
        browser.close()


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("command", choices=["discover-network", "validate", "preflight", "all", "api-login", "api-apps", "api-sessions", "api-start", "api-monitor", "api-logout"])
    parser.add_argument("--config", type=Path)
    parser.add_argument("--app")
    parser.add_argument("--desktop-id")
    parser.add_argument("--duration", type=int, default=30)
    parser.add_argument("--all", action="store_true")
    parser.add_argument("--manual-portal", action="store_true",
                        help="after session association, monitor remotely without further portal API polling")
    parser.add_argument("--manual-observe-sec", type=int, default=900,
                        help="remote-only monitoring duration used with --manual-portal")
    parser.add_argument("--no-color", action="store_true")
    args = parser.parse_args()
    if args.no_color:
        os.environ["NO_COLOR"] = "1"
    try:
        if args.command == "discover-network":
            return discover()
        if args.command in {"preflight", "validate", "all"}:
            if args.config is None:
                parser.error(f"{args.command} requires --config")
            scenarios = load_scenarios(args.config)
            selected = [scenario for scenario in scenarios
                        if args.all or not args.app
                        or scenario.appid == args.app or scenario.appname == args.app]
            if not selected:
                parser.error("No matching application in config")
            if args.manual_portal and args.manual_observe_sec <= 0:
                parser.error("--manual-observe-sec must be greater than zero")
            config = Config.from_env()
            client = PortalApiClient(config)
            remote_probe = RemoteNodeProbe(config)
            _log(f"{args.command}：API 登录预检，监控间隔 {config.monitor_interval_ms}ms")
            client.login()
            results: list[ValidationResult] = []
            resolved: list[Scenario] = []
            for source_scenario in selected:
                scenario, error = _resolve_portal_scenario(client, source_scenario)
                if error:
                    detail = error
                    _log(_app_line(source_scenario.appid or source_scenario.appname, "SKIP", detail))
                    results.append(ValidationResult(source_scenario, "SKIP", detail))
                    continue
                assert scenario is not None
                if scenario.idle_timeout_sec is None or scenario.cpu_percent is None:
                    idle_text = _format_seconds(scenario.idle_timeout_sec)
                    cpu_text = f"{scenario.cpu_percent:g}%" if scenario.cpu_percent is not None else "-"
                    detail = f"未配置策略 | 空闲 {idle_text} | CPU {cpu_text}"
                    _log(_app_line(scenario.appid, "SKIP", detail))
                    results.append(ValidationResult(scenario, "SKIP", detail))
                    continue
                resolved.append(scenario)
            selected = resolved
            if not selected:
                _print_summary(results)
                return 0
            if args.command in {"preflight", "all"}:
                for scenario in selected:
                    idle = _format_seconds(scenario.idle_timeout_sec)
                    _log(_app_line(scenario.appid, "预检", f"门户应用已找到 | 空闲 {idle} | CPU {scenario.cpu_percent:g}%"))
                if args.command == "preflight":
                    _log("预检完成")
                    return 0
            for scenario in selected:
                _log("=" * 72)
                started_at = datetime.now().astimezone()
                started_monotonic = time.monotonic()
                idle_minutes = (scenario.idle_timeout_sec / 60) if scenario.idle_timeout_sec is not None else None
                idle_text = f"{idle_minutes:g}m" if idle_minutes is not None else "-"
                cpu_text = f"{scenario.cpu_percent:g}%" if scenario.cpu_percent is not None else "-"
                _log(_app_line(scenario.appid, "策略",
                              f"空闲 {idle_text} | CPU {cpu_text} | 请求 {started_at:%H:%M:%S}"))
                windows_before: list[WindowsSnapshot] = []
                expected_windows_sessions: list[WindowsSnapshot] = []
                expected_windows_processes: list[WindowsSnapshot] = []
                windows_log_baseline: list[WindowsSessionManagerEvent] | None = None
                windows_log_session_ids: dict[str, frozenset[int]] = {}
                windows_target_session_ids: dict[str, frozenset[int]] = {}
                initial_resource_process_count: int | None = None
                windows_log_warning = ""
                remote_note = ""
                linux_session_snapshots: list[LinuxSessionSnapshot] = []
                remote_evidence = ("Linux 未启用" if scenario.app_os == "linux"
                                   else "Windows 未启用" if scenario.app_os == "windows" else "不适用")
                temporary_user_pattern = _windows_temporary_user_pattern(config)
                shared_session = _is_shared_session_application(scenario)
                windows_target_process_name = _windows_process_name(scenario)
                realname_process_name = (windows_target_process_name
                                         if _is_realname_application(scenario) else None)
                realname_process_user = config.username if realname_process_name else None
                if scenario.app_os == "windows" and remote_probe.windows_enabled():
                    remote_evidence = "Windows 基线采集中"
                    windows_before, errors = remote_probe.windows_snapshots(realname_process_user,
                                                                              realname_process_name)
                    if errors:
                        remote_note = f"Windows 启动前查询失败：{'；'.join(errors)}"
                        remote_evidence = "Windows 查询失败"
                        _log(_app_line(scenario.appid, "WARN", remote_note))
                    else:
                        _log(_app_line(scenario.appid, "远程", "Windows 节点基线已采集"))
                    if remote_probe.windows_session_manager_log_enabled():
                        events, log_errors = remote_probe.windows_session_manager_events()
                        if log_errors:
                            windows_log_warning = f"Windows 日志基线查询失败：{'；'.join(log_errors)}"
                            _log(_app_line(scenario.appid, "WARN", windows_log_warning))
                        else:
                            windows_log_baseline = events
                            _log(_app_line(scenario.appid, "远程",
                                          f"Windows 日志基线：{len(events)} 条事件"))
                response = client.start_app(scenario.appid)
                if not response.ok:
                    detail = f"启动请求返回 HTTP {response.status_code}"
                    _log(_app_line(scenario.appid, "FAIL", detail))
                    results.append(ValidationResult(scenario, "FAIL", detail))
                    continue
                try:
                    start_payload = response.json()
                    start_data = start_payload.get("data", {}) if isinstance(start_payload, dict) else {}
                    desktop_id = start_data.get("desktopId") if isinstance(start_data, dict) else None
                except ValueError:
                    desktop_id = None
                if not desktop_id:
                    detail = "启动响应未返回 desktopId，无法严格关联目标会话"
                    _log(_app_line(scenario.appid, "FAIL", detail))
                    results.append(ValidationResult(scenario, "FAIL", detail))
                    continue
                _log(_app_line(scenario.appid, "启动", f"desktopId={desktop_id}；等待门户会话"))
                # A CPU-active policy needs two full idle periods to prove that
                # the session remains alive because its CPU stays above the threshold.
                cpu_policy_window = 2 * (scenario.idle_timeout_sec or 0) + 15
                monitor_window = (args.manual_observe_sec if args.manual_portal
                                  else max(scenario.wait_seconds, cpu_policy_window))
                deadline = time.monotonic() + monitor_window
                session_seen = False
                missing_polls = 0
                session_list_failures = 0
                session_list_reauthenticated = False
                last_status = None
                last_live_update_at: float | None = None
                cpu_monitor = _CpuMonitorState(
                    ThreadPoolExecutor(max_workers=1, thread_name_prefix="session-cpu")
                )
                active_cpu_since: float | None = None
                cpu_policy_verified = False
                cpu_logout_attempted = False
                cpu_logout_requested = False
                result: ValidationResult | None = None
                while time.monotonic() < deadline:
                    if args.manual_portal and session_seen:
                        now = time.monotonic()
                        if _live_update_due(last_live_update_at, now):
                            monitor_line = _app_line(
                                scenario.appid, "LIVE",
                                f"人工操作 | 运行 {int(now - started_monotonic)}s",
                            )
                            (cpu_platform, cpu_text, _, cpu_available,
                             linux_session_snapshots) = _refresh_session_cpu_monitor(
                                 cpu_monitor, remote_probe, scenario.app_os, desktop_id,
                                 windows_target_session_ids, windows_target_process_name,
                                 scenario.cpu_percent, linux_session_snapshots, now
                             )
                            if cpu_text:
                                monitor_line += " | " + cpu_text
                            if cpu_available and cpu_platform:
                                remote_evidence = ("Linux " if cpu_platform == "linux" else "Windows ") + cpu_text
                            _log(monitor_line, replace=True)
                            last_live_update_at = now
                        time.sleep(min(config.monitor_interval_ms / 1000,
                                       max(0.1, deadline - time.monotonic())))
                        continue
                    session_response = None
                    try:
                        session_response = client.get_graphic_list()
                        session_response.raise_for_status()
                        rows = session_response.json()
                    except (RequestException, ValueError) as exc:
                        session_list_failures += 1
                        diagnostic = _session_list_failure_detail(exc, session_response)
                        _log(_app_line(scenario.appid, "WARN",
                                      f"会话列表失败 {session_list_failures}/{MAX_SESSION_LIST_FAILURES}：{diagnostic}"))
                        if session_list_failures >= MAX_SESSION_LIST_FAILURES:
                            if session_list_reauthenticated:
                                duration = time.monotonic() - started_monotonic
                                detail = f"会话列表连续查询失败：{diagnostic}"
                                result = ValidationResult(scenario, "FAIL", detail, duration, desktop_id,
                                                          remote_evidence)
                                _log(_result_line(result))
                                break
                            _log(_app_line(scenario.appid, "恢复", "会话列表连续失败，正在重新登录"))
                            try:
                                client.login()
                            except (RequestException, ValueError, RuntimeError) as login_exc:
                                duration = time.monotonic() - started_monotonic
                                detail = f"会话列表恢复登录失败：{type(login_exc).__name__}"
                                result = ValidationResult(scenario, "FAIL", detail, duration, desktop_id,
                                                          remote_evidence)
                                _log(_result_line(result))
                                break
                            session_list_reauthenticated = True
                            session_list_failures = 0
                        retry_delay = min(5.0, max(config.monitor_interval_ms / 1000,
                                                   session_list_failures or 1))
                        time.sleep(min(retry_delay, max(0.1, deadline - time.monotonic())))
                        continue
                    session_list_failures = 0
                    matches = _session_rows(rows, scenario.appid, desktop_id)
                    if matches:
                        if not session_seen:
                            _log(_app_line(scenario.appid, "启动", f"desktopId={desktop_id} 已出现"))
                            if scenario.app_os == "windows" and remote_probe.windows_enabled() and not remote_note:
                                if _is_realname_application(scenario) and realname_process_name:
                                    (expected_windows_processes, reused_processes, errors,
                                     association_attempts) = _associate_windows_realname_process(
                                         remote_probe, windows_before, config.username,
                                         realname_process_name)
                                    if errors:
                                        remote_note = (f"Windows 启动后查询失败（{association_attempts} 次）："
                                                       f"{'；'.join(errors)}")
                                        remote_evidence = "Windows 查询失败"
                                        _log(_app_line(scenario.appid, "WARN", remote_note))
                                    elif expected_windows_processes:
                                        remote_evidence = ("Windows 真实用户进程存在（复用）"
                                                           if reused_processes else "Windows 真实用户进程存在")
                                        _log(_app_line(scenario.appid, "远程",
                                                      "Windows 真实用户进程已关联："
                                                      f"{sum(len(snapshot.processes) for snapshot in expected_windows_processes)} 个（查询 "
                                                      f"{association_attempts} 次）"))
                                    else:
                                        remote_note = ("Windows 查询完成但未匹配当前用户目标进程"
                                                       f"（{config.username}/{realname_process_name}，"
                                                       f"已查询 {association_attempts} 次）")
                                        remote_evidence = "Windows 真实用户未关联"
                                        _log(_app_line(scenario.appid, "WARN", remote_note))
                                else:
                                    windows_after, errors = remote_probe.windows_snapshots(
                                        realname_process_user, realname_process_name)
                                    if errors:
                                        remote_note = f"Windows 启动后查询失败：{'；'.join(errors)}"
                                        remote_evidence = "Windows 查询失败"
                                        _log(_app_line(scenario.appid, "WARN", remote_note))
                                    else:
                                        expected_windows_sessions = new_windows_sessions(
                                            windows_before, windows_after, temporary_user_pattern
                                        )
                                        if expected_windows_sessions:
                                            remote_evidence = "Windows 临时会话存在"
                                            _log(_app_line(scenario.appid, "远程",
                                                          f"Windows 临时会话已关联："
                                                          f"{sum(len(snapshot.sessions) for snapshot in expected_windows_sessions)} 个"))
                                        elif not shared_session:
                                            remote_note = "Windows 节点未发现本次新增临时用户/SessionId"
                                            remote_evidence = "Windows 未关联"
                                            _log(_app_line(scenario.appid, "WARN", remote_note))
                                if windows_log_baseline is not None:
                                    (windows_log_session_ids, log_errors,
                                     log_association_attempts) = _associate_windows_log_session(
                                         remote_probe, windows_log_baseline, desktop_id)
                                    if log_errors:
                                        windows_log_warning = ("Windows 启动后日志查询失败"
                                                               f"（{log_association_attempts} 次）："
                                                               f"{'；'.join(log_errors)}")
                                        _log(_app_line(scenario.appid, "WARN", windows_log_warning))
                                    elif windows_log_session_ids:
                                        _log(_app_line(scenario.appid, "远程",
                                                      "Windows 日志已关联："
                                                      f"{_windows_session_ids_text(windows_log_session_ids)}"
                                                      f"（查询 {log_association_attempts} 次）"))
                                        if not (expected_windows_sessions or expected_windows_processes):
                                            remote_note = ""
                                            remote_evidence = "Windows 日志 SessionId 已关联"
                                        resource_snapshots, resource_errors = remote_probe.windows_snapshots(
                                            process_session_ids=windows_log_session_ids)
                                        if resource_errors:
                                            windows_log_warning = ("Windows 资源会话进程查询失败："
                                                                   f"{'；'.join(resource_errors)}")
                                            _log(_app_line(scenario.appid, "WARN", windows_log_warning))
                                        else:
                                            initial_resource_process_count = len(
                                                windows_session_processes(resource_snapshots,
                                                                          windows_log_session_ids))
                                            if shared_session:
                                                _log(_app_line(scenario.appid, "远程",
                                                              "Windows 共享资源会话："
                                                              f"{_windows_session_ids_text(windows_log_session_ids)}"
                                                              f" | 进程 {initial_resource_process_count} 个"))
                                    elif shared_session:
                                        remote_note = ("Windows 日志未关联本次共享资源会话"
                                                       f"（jobId={desktop_id}，已查询 "
                                                       f"{log_association_attempts} 次）")
                                        remote_evidence = "Windows 共享资源未关联"
                                        _log(_app_line(scenario.appid, "WARN", remote_note))
                                windows_target_session_ids = _merge_windows_session_ids(
                                    windows_session_ids(expected_windows_sessions,
                                                        expected_windows_processes),
                                    windows_log_session_ids)
                                if windows_target_session_ids:
                                        _log(_app_line(scenario.appid, "远程",
                                                      "Windows 回收关联："
                                                      f"{_windows_session_ids_text(windows_target_session_ids)}"))
                            elif scenario.app_os == "linux" and remote_probe.linux_enabled():
                                (linux_session_snapshots, linux_errors,
                                 linux_association_attempts) = _associate_linux_session(
                                     remote_probe, desktop_id
                                 )
                                if linux_errors:
                                    remote_note = (f"Linux 会话关联查询失败（{linux_association_attempts} 次）："
                                                   f"{'；'.join(linux_errors)}")
                                    remote_evidence = "Linux 查询失败"
                                    _log(_app_line(scenario.appid, "WARN", remote_note))
                                elif any(snapshot.log_path for snapshot in linux_session_snapshots):
                                    remote_evidence = "Linux 会话日志已关联；" + _linux_cpu_text(
                                        linux_session_snapshots)
                                    _log(_app_line(scenario.appid, "远程",
                                                  f"Linux 会话已关联：{_linux_snapshot_text(linux_session_snapshots)}"
                                                  f"（查询 {linux_association_attempts} 次）"))
                                else:
                                    remote_note = (f"Linux 未找到 desktopId={desktop_id} 的 JHAppSession.log"
                                                   f"（已查询 {linux_association_attempts} 次）")
                                    remote_evidence = "Linux 未关联"
                                    _log(_app_line(scenario.appid, "WARN", remote_note))
                        session_seen = True
                        if args.manual_portal:
                            _log(_app_line(scenario.appid, "人工门户",
                                          f"关联完成；可登录门户操作，远程监控 {monitor_window}s"))
                        missing_polls = 0
                        row = matches[0]
                        values = _monitor_values(row)
                        status = _status_text(values["status"], values["runTimeSecond"])
                        if status != last_status:
                            _log(_app_line(scenario.appid, "状态", status))
                            last_status = status
                        now = time.monotonic()
                        if _live_update_due(last_live_update_at, now):
                            monitor_line = _friendly_monitor_line(scenario.appid, values)
                            (cpu_platform, cpu_text, session_cpu_active, cpu_available,
                             linux_session_snapshots) = _refresh_session_cpu_monitor(
                                 cpu_monitor, remote_probe, scenario.app_os, desktop_id,
                                 windows_target_session_ids, windows_target_process_name,
                                 scenario.cpu_percent, linux_session_snapshots, now
                             )
                            if cpu_text:
                                monitor_line += " | " + cpu_text
                            if cpu_available and cpu_platform:
                                remote_evidence = ("Linux " if cpu_platform == "linux" else "Windows ") + cpu_text
                            _log(monitor_line, replace=True)
                            last_live_update_at = now
                            idle_elapsed = (scenario.idle_timeout_sec is not None
                                            and values["runTimeSecond"] >= scenario.idle_timeout_sec)
                            if idle_elapsed and session_cpu_active:
                                if active_cpu_since is None:
                                    active_cpu_since = now
                                elif (values["runTimeSecond"] >= 2 * scenario.idle_timeout_sec
                                      and now - active_cpu_since >= scenario.idle_timeout_sec
                                      and not cpu_logout_attempted):
                                    cpu_policy_verified = True
                                    cpu_logout_attempted = True
                                    logout_response = client.destroy_session(desktop_id)
                                    if _portal_logout_accepted(logout_response):
                                        cpu_logout_requested = True
                                        remote_evidence = "门户已请求注销" + (
                                            "；" + cpu_monitor.last_text if cpu_monitor.last_text else ""
                                        )
                                        _log(_app_line(scenario.appid, "注销",
                                                      f"CPU 策略通过；门户已请求注销 desktopId={desktop_id}"))
                                    else:
                                        _log(_app_line(scenario.appid, "WARN",
                                                      f"门户注销请求失败：HTTP {logout_response.status_code}"))
                            else:
                                active_cpu_since = None
                    elif not session_seen:
                        target = f"desktopId={desktop_id}" if desktop_id else f"appId={scenario.appid}"
                        now = time.monotonic()
                        if _live_update_due(last_live_update_at, now):
                            _log(_app_line(scenario.appid, "等待", f"门户会话 {target}"), replace=True)
                            last_live_update_at = now
                    else:
                        missing_polls += 1
                        if missing_polls < RELEASE_CONFIRMATION_POLLS:
                            _log(_app_line(scenario.appid, "释放确认",
                                          f"{missing_polls}/{RELEASE_CONFIRMATION_POLLS}"), replace=True)
                            time.sleep(min(config.monitor_interval_ms / 1000,
                                           max(0.1, deadline - time.monotonic())))
                            continue
                        closed_at = datetime.now().astimezone()
                        duration = time.monotonic() - started_monotonic
                        detail = f"连续 {missing_polls} 次缺失，确认已回收（{closed_at:%H:%M:%S}）"
                        outcome = "PASS"
                        result_reason = ("CPU 策略通过；已主动注销" if cpu_logout_requested
                                         else "CPU 策略通过；会话已回收" if cpu_policy_verified else "-")
                        if cpu_logout_requested:
                            detail = "主动注销后，" + detail
                        if expected_windows_sessions or expected_windows_processes or windows_log_session_ids:
                            confirmation = _confirm_windows_release(
                                remote_probe, scenario.appid, expected_windows_sessions, expected_windows_processes,
                                realname_process_user, realname_process_name, windows_log_baseline,
                                windows_log_session_ids, initial_resource_process_count, shared_session
                            )
                            detail = f"{detail}；{confirmation.detail}"
                            if confirmation.released is False:
                                outcome = "FAIL"
                                remote_evidence = ("Windows 真实用户进程仍在" if expected_windows_processes
                                                   else "Windows 临时会话仍在" if expected_windows_sessions
                                                   else "Windows 日志关联 SessionId 仍在")
                            elif confirmation.released is None:
                                outcome = "WARN"
                                remote_evidence = "Windows 查询失败"
                            else:
                                if confirmation.resource_released is False:
                                    outcome = "WARN"
                                    remote_evidence = "Windows 应用已释放；共享资源仍占用"
                                else:
                                    remote_evidence = ("共享资源会话已释放" if shared_session
                                                       else "进程已释放"
                                                       if expected_windows_processes else "Windows 临时会话已释放"
                                                       if expected_windows_sessions
                                                       else "Windows 日志关联 SessionId 已释放")
                                if confirmation.log_confirmed and confirmation.resource_released is not False:
                                    remote_evidence += " + 日志"
                                elif confirmation.log_confirmed is False and confirmation.resource_released is not False:
                                    outcome = "WARN"
                                    remote_evidence += "；日志未确认"
                            if windows_log_warning:
                                outcome = "WARN"
                                detail = f"{detail}；{windows_log_warning}"
                                remote_evidence += "；日志基线失败"
                        elif linux_session_snapshots:
                            confirmation = _confirm_linux_release(remote_probe, desktop_id)
                            detail = f"{detail}；{confirmation.detail}"
                            if confirmation.released is False:
                                outcome = "FAIL"
                                remote_evidence = "Linux JHAppSession 仍在"
                            elif confirmation.released is None:
                                outcome = "WARN"
                                remote_evidence = "Linux 远程确认不完整"
                            else:
                                remote_evidence = "Linux 日志 + 进程已确认释放"
                                if linux_session_snapshots:
                                    remote_evidence += "；" + _linux_cpu_text(
                                        linux_session_snapshots)
                        elif remote_note:
                            outcome = "WARN"
                            detail = f"{detail}；{remote_note}"
                        result = ValidationResult(scenario, outcome, detail, duration, desktop_id,
                                                  remote_evidence, result_reason)
                        _log(_result_line(result))
                        break
                    time.sleep(min(config.monitor_interval_ms / 1000, max(0.1, deadline - time.monotonic())))
                cpu_monitor.executor.shutdown(wait=True)
                if result is None:
                    duration = time.monotonic() - started_monotonic
                    if args.manual_portal and session_seen:
                        detail = "人工门户远程监控结束；未查询门户释放状态"
                        outcome = "WARN"
                        reason = "人工操作模式"
                    else:
                        detail = ("在监控窗口内未看到目标会话" if not session_seen
                                  else "监控窗口结束时会话仍存在，未确认回收")
                        outcome = "FAIL"
                        reason = "主动注销未确认" if cpu_logout_attempted else "-"
                    result = ValidationResult(
                        scenario, outcome, detail, duration, desktop_id, remote_evidence, reason
                    )
                    _log(_result_line(result))
                results.append(result)
                _log("=" * 72)
            _print_summary(results)
            return 1 if any(result.outcome == "FAIL" for result in results) else 0
        if args.command == "api-login":
            config = Config.from_env()
            _log("API 预检：读取登录页公钥")
            client = PortalApiClient(config)
            context = client.login()
            _log(f"API 登录成功：门户 HTTP {context.portal_status}，cookie 名称 {context.cookie_names}")
            if args.app:
                response = client.get_app_info(args.app)
                try:
                    payload = response.json()
                    keys = sorted(payload.keys()) if isinstance(payload, dict) else [type(payload).__name__]
                except ValueError:
                    keys = ["non_json"]
                _log(f"API 应用查询：{args.app} HTTP {response.status_code}，顶层字段 {keys}")
                starting = client.get_starting_state(args.app)
                _log(f"API 启动状态查询：{args.app} HTTP {starting.status_code}")
            return 0
        if args.command == "api-apps":
            client = PortalApiClient(Config.from_env())
            client.login()
            response = client.get_app_list()
            _log(f"API 应用列表响应：HTTP {response.status_code}，Content-Type {response.headers.get('content-type', '')}，长度 {len(response.content)}")
            try:
                payload = response.json()
            except ValueError:
                _log("API 应用列表不是 JSON，暂不解析")
                return 0
            _log("API 应用列表：门户可见应用映射")
            for row in _dicts(payload):
                visible = {key: value for key, value in row.items()
                           if key.lower() in {"appid", "appname", "name", "app_id", "app_name", "displayname", "display_name"}}
                if visible:
                    _log(json.dumps(visible, ensure_ascii=False, sort_keys=True))
            choose = client.get_choose_app_list()
            _log(f"API 应用目录响应：HTTP {choose.status_code}，Content-Type {choose.headers.get('content-type', '')}，长度 {len(choose.content)}")
            try:
                choose_payload = choose.json()
                for row in _dicts(choose_payload):
                    visible = {key: value for key, value in row.items()
                               if key.lower() in {"appid", "appname", "name", "app_id", "app_name", "displayname", "display_name"}}
                    if visible:
                        _log(json.dumps(visible, ensure_ascii=False, sort_keys=True))
            except ValueError:
                _log("API 应用目录不是 JSON，暂不解析")
            return 0
        if args.command == "api-sessions":
            client = PortalApiClient(Config.from_env())
            client.login()
            response = client.get_graphic_list()
            try:
                response_type = type(response.json()).__name__
            except ValueError:
                response_type = "empty_or_non_json"
            _log(f"API 会话列表：HTTP {response.status_code}，Content-Type {response.headers.get('content-type', '')}，响应类型 {response_type}")
            if response_type != "empty_or_non_json":
                try:
                    payload = response.json()
                    for row in _dicts(payload):
                        visible = {key: value for key, value in row.items()
                                   if any(word in key.lower() for word in ("app", "name", "status", "state", "start", "create", "time", "duration", "node", "desktop", "host", "cpu"))
                                   and key.lower() not in {"id", "desktopid", "sessionid", "ticket", "token", "password", "cookie"}}
                        if visible:
                            _log(json.dumps(visible, ensure_ascii=False, sort_keys=True))
                except ValueError:
                    pass
            _log("API 会话列表已获取；敏感 session/ticket 值不输出")
            return 0
        if args.command == "api-monitor":
            if not args.app:
                parser.error("api-monitor requires --app")
            client = PortalApiClient(Config.from_env())
            client.login()
            interval = Config.from_env().monitor_interval_ms / 1000
            deadline = time.monotonic() + args.duration
            _log(f"API 监控开始：{args.app}，持续 {args.duration} 秒，间隔 {interval:g} 秒")
            while time.monotonic() < deadline:
                rows = client.get_graphic_list().json()
                matches = [row for row in _dicts(rows) if isinstance(row, dict) and row.get("appId") == args.app]
                if matches:
                    row = matches[0]
                    values = _monitor_values(row)
                    _log(_friendly_monitor_line(args.app, values), replace=True)
                else:
                    _log(f"API 监控｜{args.app}｜未找到会话，可能尚未启动或已回收")
                time.sleep(min(interval, max(0.1, deadline - time.monotonic())))
            _log("API 监控结束")
            return 0
        if args.command == "api-logout":
            if not args.desktop_id:
                parser.error("api-logout requires --desktop-id")
            client = PortalApiClient(Config.from_env())
            client.login()
            state = client.check_has_run_job_by_desktop_id(args.desktop_id)
            _log(f"门户会话状态：desktopId={args.desktop_id} HTTP {state.status_code}")
            response = client.destroy_session(args.desktop_id)
            # The UI endpoint returns a small status body. Keep output bounded and
            # never print cookies or a full portal response.
            body = response.text.strip().replace("\n", " ")
            accepted = _portal_logout_accepted(response)
            _log(f"门户注销{'已受理' if accepted else '未受理'}：desktopId={args.desktop_id} HTTP {response.status_code}"
                 + (f" | {body[:120]}" if body else ""))
            return 0 if accepted else 1
        if args.command == "api-start":
            if not args.app:
                parser.error("api-start requires --app")
            client = PortalApiClient(Config.from_env())
            client.login()
            _log(f"API 启动：准备启动 {args.app}")
            response = client.start_app(args.app)
            try:
                payload = response.json()
                data = payload.get("data", {}) if isinstance(payload, dict) else {}
                if not isinstance(data, dict):
                    message = payload.get("message", "启动响应未返回会话数据") if isinstance(payload, dict) else ""
                    _log(f"API 启动响应：HTTP {response.status_code}，{message or '启动响应未返回会话数据'}")
                    return 1
                safe = {key: ("[PRESENT]" if key.lower() in {"jhclientstartparams", "sessionid", "ticket", "token"} else value)
                        for key, value in data.items() if key in {"appName", "desktopId", "protocol", "startNew", "jhClientStartParams"}}
                _log(f"API 启动响应：HTTP {response.status_code} {json.dumps(safe, ensure_ascii=False, sort_keys=True)}")
            except ValueError:
                _log(f"API 启动响应：HTTP {response.status_code}，非 JSON")
            return 0 if response.ok else 1
        if args.config is None:
            parser.error("validate requires --config")
        scenarios = load_scenarios(args.config)
        selected = [s for s in scenarios if not args.app or s.appid == args.app]
        if not selected:
            parser.error("No matching app in scenario file")
        return max(discover(s) for s in selected)
    except ConfigError as exc:
        parser.error(str(exc))
        return 2


if __name__ == "__main__":
    main()
