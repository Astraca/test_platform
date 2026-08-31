import base64
import hashlib
import json
import os
import re
import stat
import subprocess
import tempfile
from dataclasses import dataclass, field
from pathlib import Path

from .config import Config


class RemoteProbeError(RuntimeError):
    """Raised when a configured remote node cannot be queried."""


@dataclass(frozen=True)
class WindowsSession:
    username: str
    session_id: int


@dataclass(frozen=True)
class WindowsProcess:
    username: str
    pid: int
    session_id: int
    name: str


@dataclass(frozen=True)
class WindowsSnapshot:
    node_name: str
    sessions: frozenset[WindowsSession]
    processes: frozenset[WindowsProcess] = field(default_factory=frozenset)


@dataclass(frozen=True)
class WindowsSessionCpuSnapshot:
    """CPU sampled across target-application processes in one Windows session."""
    node_name: str
    session_ids: frozenset[int]
    logical_cpus: int
    process_cpu_percent: float
    session_cpu_percent: float
    process_count: int


@dataclass(frozen=True)
class WindowsSessionManagerEvent:
    node_name: str
    session_id: int
    event_type: str
    line: str
    job_id: str | None = None


@dataclass(frozen=True)
class LinuxProcess:
    pid: int
    command: str
    cpu_percent: float = 0.0
    ppid: int | None = None


@dataclass(frozen=True)
class LinuxSessionSnapshot:
    node_name: str
    desktop_id: str
    log_path: str | None
    stop_log_paths: tuple[str, ...]
    stop_completed: bool
    processes: tuple[LinuxProcess, ...]
    logical_cpus: int | None = None
    process_cpu_percent: float | None = None
    session_cpu_percent: float | None = None
    displays: tuple[str, ...] = ()


@dataclass(frozen=True)
class LinuxSessionTermination:
    node_name: str
    matched_pids: tuple[int, ...]
    signalled_pids: tuple[int, ...]


WINDOWS_SESSION_COMMAND = r"""$rows = @(); quser | Select-Object -Skip 1 | ForEach-Object {
    $line = $_.Trim().TrimStart('>');
    if ($line -match '^(?<username>\S+)\s+(?:(?<session_name>\S+)\s+)?(?<session_id>\d+)\s+') {
        $rows += [PSCustomObject]@{username=$Matches.username; sessionId=[int]$Matches.session_id}
    }
}; $processes = @(); $targetUser = '__TARGET_USER__'; $targetProcess = '__TARGET_PROCESS__';
$targetSessionIds = @(__TARGET_SESSION_IDS__);
if ($targetSessionIds.Count -gt 0) { foreach ($targetSessionId in $targetSessionIds) {
    Get-CimInstance Win32_Process -Filter ("SessionId = {0}" -f $targetSessionId) | ForEach-Object {
    $owner = $_ | Invoke-CimMethod -MethodName GetOwner;
    $ownerName = if ($owner.ReturnValue -eq 0) { $owner.User } else { '<unknown>' };
    $processes += [PSCustomObject]@{username=$ownerName; pid=[int]$_.ProcessId;
        sessionId=[int]$_.SessionId; name=$_.Name}
} } } elseif ($targetUser -and $targetProcess) { Get-CimInstance Win32_Process -Filter "Name = '$targetProcess'" | ForEach-Object {
    $owner = $_ | Invoke-CimMethod -MethodName GetOwner;
    if ($owner.ReturnValue -eq 0) {
        $processes += [PSCustomObject]@{username=$owner.User; pid=[int]$_.ProcessId;
            sessionId=[int]$_.SessionId; name=$_.Name}
    }
} }; [PSCustomObject]@{sessions=@($rows); processes=@($processes)} | ConvertTo-Json -Compress"""

WINDOWS_SESSION_MANAGER_LOG_COMMAND = r"""$path = '__LOG_PATH__';
if (-not (Test-Path -LiteralPath $path -PathType Leaf)) { throw "session manager log not found: $path" }
[PSCustomObject]@{lines=@(Get-Content -LiteralPath $path -Tail __TAIL_LINES__ -ErrorAction Stop)} |
    ConvertTo-Json -Compress"""

WINDOWS_SESSION_CPU_COMMAND = r"""$targetSessionIds = @(__TARGET_SESSION_IDS__);
$targetProcessName = '__TARGET_PROCESS__';
function Get-SessionCpuTotals([int[]] $sessionIds) {
    $totals = @{};
    $pids = @();
    foreach ($sessionId in $sessionIds) {
        $pids += @(Get-CimInstance Win32_Process -Filter ("SessionId = {0}" -f $sessionId) |
                   Where-Object { $_.Name -ieq $targetProcessName } |
                   ForEach-Object { [int]$_.ProcessId });
    }
    foreach ($processId in ($pids | Sort-Object -Unique)) {
        try {
            $process = Get-Process -Id $processId -ErrorAction Stop;
            if ($null -ne $process.CPU) { $totals[[string]$processId] = [double]$process.CPU }
        } catch { }
    }
    return $totals;
}
$before = Get-SessionCpuTotals $targetSessionIds;
$watch = [System.Diagnostics.Stopwatch]::StartNew();
# Match the Windows Task Manager refresh window more closely than a short burst sample.
Start-Sleep -Milliseconds 1000;
$after = Get-SessionCpuTotals $targetSessionIds;
$elapsedSeconds = [Math]::Max($watch.Elapsed.TotalSeconds, 0.001);
$processCpuPercent = 0.0;
foreach ($entry in $after.GetEnumerator()) {
    if ($before.ContainsKey($entry.Key)) {
        $delta = [double]$entry.Value - [double]$before[$entry.Key];
        if ($delta -ge 0) { $processCpuPercent += $delta * 100.0 / $elapsedSeconds }
    }
}
$logicalCpus = [Math]::Max([Environment]::ProcessorCount, 1);
[PSCustomObject]@{logicalCpus=$logicalCpus; processCpuPercent=$processCpuPercent;
    sessionCpuPercent=($processCpuPercent / $logicalCpus); processCount=$after.Count} |
    ConvertTo-Json -Compress"""

LOGOFF_PATTERN = re.compile(
    r"\bLOGOFF\b.*?\bsessionid\b\s*[\"']?\s*[=:]\s*[\"']?\s*(\d+)", re.IGNORECASE
)
WTS_LOGOFF_OK_PATTERN = re.compile(r"\bWTSLogoffSession\s+ok\s*:\s*(\d+)", re.IGNORECASE)
SESSION_ID_FIELD_PATTERN = re.compile(r"[\"']?sessionid[\"']?\s*:\s*[\"']?(\d+)", re.IGNORECASE)
JOB_ID_FIELD_PATTERN = re.compile(r"[\"']?jobid[\"']?\s*:\s*[\"']?([^\"',}\s]+)", re.IGNORECASE)


def _linux_session_script(session_log_root: str, desktop_id: object) -> str:
    root = json.dumps(session_log_root)
    session_id = json.dumps(str(desktop_id))
    return f'''import glob
import json
import os
import re
import subprocess
import time

root = {root}
session_id = {session_id}
logs = glob.glob(os.path.join(root, "*", session_id, "JHAppSession.log"))
log_path = max(logs, key=os.path.getmtime) if logs else None
session_dir = os.path.dirname(log_path) if log_path else ""
stop_paths = sorted(glob.glob(os.path.join(session_dir, "jhdisplay_*_stop.log")))
stop_completed = False
for path in stop_paths:
    try:
        with open(path, "rb") as stream:
            text = stream.read()[-8192:].decode("utf-8", "replace")
        stop_completed = stop_completed or "done:" in text
    except OSError:
        pass
processes = []
pattern = re.compile(r"(?:^|\\s)-sid\\s+" + re.escape(session_id) + r"(?:\\s|$)")
# A session's terminal/application processes are associated with the display
# assigned by JHAppSession, rather than necessarily being child processes of it.
ps = subprocess.Popen(["ps", "-eo", "pid=,ppid=,pcpu=,args="], stdout=subprocess.PIPE, stderr=subprocess.PIPE)
ps_output = ps.communicate()[0].decode("utf-8", "replace")
rows = {{}}
for line in ps_output.splitlines():
    fields = line.strip().split(None, 3)
    if len(fields) != 4:
        continue
    try:
        pid, ppid, cpu = int(fields[0]), int(fields[1]), float(fields[2])
    except (TypeError, ValueError):
        continue
    rows[pid] = {{"pid": pid, "ppid": ppid, "cpuPercent": cpu, "command": fields[3]}}
roots = {{pid for pid, row in rows.items()
          if "JHAppSession" in row["command"] and pattern.search(row["command"])}}
display_pattern = re.compile(r"(?:^|\\s)-display\\s+(\\S+)(?:\\s|$)")
displays = set()
for pid in roots:
    match = display_pattern.search(rows[pid]["command"])
    if match:
        displays.add(match.group(1))
session_pids = set(roots)
changed = True
while changed:
    changed = False
    for pid, row in rows.items():
        if row["ppid"] in session_pids and pid not in session_pids:
            session_pids.add(pid)
            changed = True
# Application processes launched into the desktop inherit DISPLAY.  Reading
# /proc/<pid>/environ avoids relying on a parent-child relationship that is
# not preserved by some terminal launchers.
for pid in rows:
    try:
        environment = open("/proc/{{}}/environ".format(pid), "rb").read()
    except (IOError, OSError):
        continue
    display_value = next((entry[8:] for entry in environment.split(b"\\x00")
                          if entry.startswith(b"DISPLAY=")), b"")
    for display in displays:
        display_bytes = display.encode("utf-8")
        if display_value in (display_bytes, b":" + display_bytes,
                             b":" + display_bytes + b".0"):
            session_pids.add(pid)
            break

# ps %CPU is lifetime averaged.  Use a short /proc tick delta so the CLI
# follows the near-instantaneous value shown by htop.
def cpu_ticks(pid):
    try:
        value = open("/proc/{{}}/stat".format(pid), "rb").read().decode("utf-8", "replace")
        fields = value[value.rfind(")") + 2:].split()
        return int(fields[11]) + int(fields[12])
    except (IOError, OSError, IndexError, ValueError):
        return None

ticks_per_second = os.sysconf("SC_CLK_TCK")
before = {{pid: cpu_ticks(pid) for pid in session_pids}}
sample_start = time.time()
time.sleep(0.25)
elapsed = max(time.time() - sample_start, 0.001)
for pid in session_pids:
    start_ticks = before.get(pid)
    end_ticks = cpu_ticks(pid)
    if start_ticks is not None and end_ticks is not None:
        rows[pid]["cpuPercent"] = max(0.0, (end_ticks - start_ticks) * 100.0 / ticks_per_second / elapsed)
for pid in sorted(session_pids):
    row = rows[pid]
    processes.append({{"pid": pid, "ppid": row["ppid"], "cpuPercent": row["cpuPercent"],
                      "command": row["command"]}})
logical_cpus = os.cpu_count() or 1
process_cpu_percent = sum(row["cpuPercent"] for row in (rows[pid] for pid in session_pids))
session_cpu_percent = process_cpu_percent / logical_cpus
print(json.dumps({{"logPath": log_path, "stopLogPaths": stop_paths,
                  "stopCompleted": stop_completed, "processes": processes,
                  "logicalCpus": logical_cpus, "processCpuPercent": process_cpu_percent,
                  "sessionCpuPercent": session_cpu_percent,
                  "displays": sorted(displays)}}, separators=(",", ":")))
'''


def _linux_session_terminate_script(desktop_id: object) -> str:
    session_id = json.dumps(str(desktop_id))
    return f'''import json
import os
import re
import signal
import subprocess

session_id = {session_id}
pattern = re.compile(r"(?:^|\\s)-sid\\s+" + re.escape(session_id) + r"(?:\\s|$)")
output = subprocess.check_output(["ps", "-eo", "pid=,args="]).decode("utf-8", "replace")
matched = []
for line in output.splitlines():
    fields = line.strip().split(None, 1)
    if len(fields) == 2 and "JHAppSession" in fields[1] and pattern.search(fields[1]):
        try:
            matched.append(int(fields[0]))
        except ValueError:
            pass
signalled = []
for pid in matched:
    try:
        os.kill(pid, signal.SIGTERM)
        signalled.append(pid)
    except OSError:
        pass
print(json.dumps({{"matchedPids": sorted(matched), "signalledPids": sorted(signalled)}}, separators=(",", ":")))
'''


def _windows_session_command(process_username: str | None, process_name: str | None,
                             process_session_ids: frozenset[int] = frozenset()) -> str:
    def quote(value: str | None) -> str:
        return (value or "").replace("'", "''")

    session_ids = ",".join(str(session_id) for session_id in sorted(process_session_ids))
    return (WINDOWS_SESSION_COMMAND.replace("__TARGET_USER__", quote(process_username))
            .replace("__TARGET_PROCESS__", quote(process_name))
            .replace("__TARGET_SESSION_IDS__", session_ids))


def _windows_session_cpu_command(session_ids: frozenset[int], process_name: str) -> str:
    values = ",".join(str(session_id) for session_id in sorted(session_ids))
    return (WINDOWS_SESSION_CPU_COMMAND.replace("__TARGET_SESSION_IDS__", values)
            .replace("__TARGET_PROCESS__", _powershell_quote(process_name)))


def _parse_windows_snapshot(output: str, node_name: str) -> WindowsSnapshot:
    text = re.sub(r"\x1b\[[0-9;?]*[ -/]*[@-~]", "", output).strip()
    if not text:
        return WindowsSnapshot(node_name, frozenset())
    try:
        value = json.loads(text)
    except ValueError as exc:
        raise RemoteProbeError("Windows quser output was not JSON") from exc
    if isinstance(value, list):
        session_rows, process_rows = value, []
    elif isinstance(value, dict):
        session_rows = value.get("sessions", [])
        process_rows = value.get("processes", [])
    else:
        session_rows, process_rows = [], []
    session_rows = session_rows if isinstance(session_rows, list) else [session_rows]
    process_rows = process_rows if isinstance(process_rows, list) else [process_rows]
    sessions = []
    for row in session_rows:
        if not isinstance(row, dict) or not row.get("username") or row.get("sessionId") is None:
            continue
        sessions.append(WindowsSession(str(row["username"]), int(row["sessionId"])))
    processes = []
    for row in process_rows:
        if not isinstance(row, dict) or not all(row.get(key) is not None
                                                for key in ("username", "pid", "sessionId", "name")):
            continue
        processes.append(WindowsProcess(str(row["username"]), int(row["pid"]),
                                        int(row["sessionId"]), str(row["name"])))
    return WindowsSnapshot(node_name, frozenset(sessions), frozenset(processes))


def _parse_windows_sessions(output: str) -> frozenset[WindowsSession]:
    return _parse_windows_snapshot(output, "windows-node").sessions


def _parse_windows_session_cpu_snapshot(output: str, node_name: str,
                                        session_ids: frozenset[int]) -> WindowsSessionCpuSnapshot:
    text = re.sub(r"\x1b\[[0-9;?]*[ -/]*[@-~]", "", output).strip()
    try:
        value = json.loads(text)
    except ValueError as exc:
        raise RemoteProbeError("Windows session CPU output was not JSON") from exc
    if not isinstance(value, dict):
        raise RemoteProbeError("Windows session CPU output has unexpected shape")
    try:
        logical_cpus = max(1, int(value["logicalCpus"]))
        process_cpu_percent = max(0.0, float(value["processCpuPercent"]))
        session_cpu_percent = max(0.0, float(value["sessionCpuPercent"]))
        process_count = max(0, int(value["processCount"]))
    except (KeyError, TypeError, ValueError) as exc:
        raise RemoteProbeError("Windows session CPU output has invalid values") from exc
    return WindowsSessionCpuSnapshot(node_name, session_ids, logical_cpus,
                                     process_cpu_percent, session_cpu_percent, process_count)


def _parse_linux_session_snapshot(output: str, node_name: str,
                                  desktop_id: object) -> LinuxSessionSnapshot:
    text = re.sub(r"\x1b\[[0-9;?]*[ -/]*[@-~]", "", output).strip()
    try:
        value = json.loads(text)
    except ValueError as exc:
        raise RemoteProbeError("Linux session probe output was not JSON") from exc
    if not isinstance(value, dict):
        raise RemoteProbeError("Linux session probe output has unexpected shape")
    log_path = value.get("logPath")
    stop_paths = value.get("stopLogPaths", [])
    process_rows = value.get("processes", [])
    if log_path is not None and not isinstance(log_path, str):
        raise RemoteProbeError("Linux session probe log path has unexpected type")
    stop_paths = stop_paths if isinstance(stop_paths, list) else [stop_paths]
    process_rows = process_rows if isinstance(process_rows, list) else [process_rows]
    displays = value.get("displays", [])
    displays = displays if isinstance(displays, list) else [displays]
    processes = []
    for row in process_rows:
        if not isinstance(row, dict) or row.get("pid") is None or not isinstance(row.get("command"), str):
            continue
        try:
            processes.append(LinuxProcess(int(row["pid"]), row["command"],
                                           float(row.get("cpuPercent", 0.0) or 0.0),
                                           int(row["ppid"]) if row.get("ppid") is not None else None))
        except (TypeError, ValueError):
            continue
    return LinuxSessionSnapshot(
        node_name=node_name,
        desktop_id=str(desktop_id),
        log_path=log_path,
        stop_log_paths=tuple(str(path) for path in stop_paths if isinstance(path, str)),
        stop_completed=bool(value.get("stopCompleted")),
        processes=tuple(sorted(processes, key=lambda process: process.pid)),
        logical_cpus=(int(value["logicalCpus"]) if value.get("logicalCpus") is not None else None),
        process_cpu_percent=(float(value["processCpuPercent"])
                            if value.get("processCpuPercent") is not None else None),
        session_cpu_percent=(float(value["sessionCpuPercent"])
                             if value.get("sessionCpuPercent") is not None else None),
        displays=tuple(sorted(str(display) for display in displays
                              if isinstance(display, str))),
    )


def _parse_linux_session_termination(output: str, node_name: str) -> LinuxSessionTermination:
    try:
        value = json.loads(re.sub(r"\x1b\[[0-9;?]*[ -/]*[@-~]", "", output).strip())
    except ValueError as exc:
        raise RemoteProbeError("Linux session termination output was not JSON") from exc
    if not isinstance(value, dict):
        raise RemoteProbeError("Linux session termination output has unexpected shape")

    def pids(key: str) -> tuple[int, ...]:
        values = value.get(key, [])
        values = values if isinstance(values, list) else [values]
        parsed = []
        for item in values:
            try:
                parsed.append(int(item))
            except (TypeError, ValueError):
                continue
        return tuple(sorted(set(parsed)))

    return LinuxSessionTermination(node_name, pids("matchedPids"), pids("signalledPids"))


def _parse_windows_session_manager_events(output: str,
                                          node_name: str) -> frozenset[WindowsSessionManagerEvent]:
    text = re.sub(r"\x1b\[[0-9;?]*[ -/]*[@-~]", "", output).strip()
    if not text:
        return frozenset()
    try:
        value = json.loads(text)
    except ValueError as exc:
        raise RemoteProbeError("Windows session manager log output was not JSON") from exc
    if not isinstance(value, dict):
        raise RemoteProbeError("Windows session manager log output has unexpected shape")
    lines = value.get("lines", [])
    lines = lines if isinstance(lines, list) else [lines]
    events = []
    reading_get_session = False
    pending_session_id: int | None = None
    for line in lines:
        if isinstance(line, dict):
            line = line.get("value")
        if not isinstance(line, str):
            continue
        if "getSession output" in line:
            reading_get_session = True
            pending_session_id = None
        if reading_get_session:
            if match := SESSION_ID_FIELD_PATTERN.search(line):
                pending_session_id = int(match.group(1))
            if pending_session_id is not None and (match := JOB_ID_FIELD_PATTERN.search(line)):
                events.append(WindowsSessionManagerEvent(node_name, pending_session_id, "SESSION_JOB_BOUND",
                                                         line, match.group(1)))
                reading_get_session = False
                pending_session_id = None
        if match := LOGOFF_PATTERN.search(line):
            events.append(WindowsSessionManagerEvent(node_name, int(match.group(1)), "LOGOFF", line))
        if match := WTS_LOGOFF_OK_PATTERN.search(line):
            events.append(WindowsSessionManagerEvent(node_name, int(match.group(1)), "WTS_LOGOFF_OK", line))
    return frozenset(events)


class RemoteNodeProbe:
    def __init__(self, config: Config) -> None:
        self.config = config

    def windows_snapshots(self, process_username: str | None = None,
                          process_name: str | None = None,
                          process_session_ids: dict[str, frozenset[int]] | None = None) -> tuple[
                              list[WindowsSnapshot], list[str]]:
        snapshots: list[WindowsSnapshot] = []
        errors: list[str] = []
        for node in self.config.ssh_nodes:
            if not node.get("enabled") or str(node.get("os", "")).lower() != "windows":
                continue
            name = str(node.get("name", node.get("host", "windows-node")))
            try:
                session_ids = (process_session_ids or {}).get(name, frozenset())
                snapshots.append(self._windows_snapshot(node, name, process_username, process_name,
                                                        session_ids))
            except RemoteProbeError as exc:
                errors.append(f"{name}: {exc}")
        return snapshots, errors

    def windows_enabled(self) -> bool:
        return any(node.get("enabled") and str(node.get("os", "")).lower() == "windows"
                   for node in self.config.ssh_nodes)

    def windows_session_cpu_snapshots(self, process_session_ids: dict[str, frozenset[int]],
                                      process_name: str) -> tuple[
            list[WindowsSessionCpuSnapshot], list[str]]:
        """Sample only target-application processes in portal-associated SessionId values."""
        snapshots: list[WindowsSessionCpuSnapshot] = []
        errors: list[str] = []
        for node in self.config.ssh_nodes:
            if not node.get("enabled") or str(node.get("os", "")).lower() != "windows":
                continue
            name = str(node.get("name", node.get("host", "windows-node")))
            session_ids = process_session_ids.get(name, frozenset())
            if not session_ids:
                continue
            try:
                command = _windows_session_cpu_command(session_ids, process_name)
                output = self._windows_powershell(node, command)
                snapshots.append(_parse_windows_session_cpu_snapshot(output, name, session_ids))
            except RemoteProbeError as exc:
                errors.append(f"{name}: {exc}")
        return snapshots, errors

    def linux_enabled(self) -> bool:
        return any(node.get("enabled") and str(node.get("os", "")).lower() == "linux"
                   and node.get("session_log_root") for node in self.config.ssh_nodes)

    def linux_session_snapshots(self, desktop_id: object) -> tuple[list[LinuxSessionSnapshot], list[str]]:
        snapshots: list[LinuxSessionSnapshot] = []
        errors: list[str] = []
        for node in self.config.ssh_nodes:
            if not node.get("enabled") or str(node.get("os", "")).lower() != "linux":
                continue
            session_log_root = node.get("session_log_root")
            if not session_log_root:
                continue
            name = str(node.get("name", node.get("host", "linux-node")))
            try:
                output = self._linux_command(node, _linux_session_script(str(session_log_root), desktop_id))
                snapshots.append(_parse_linux_session_snapshot(output, name, desktop_id))
            except RemoteProbeError as exc:
                errors.append(f"{name}: {exc}")
        return snapshots, errors

    def terminate_linux_session(self, desktop_id: object) -> tuple[list[LinuxSessionTermination], list[str]]:
        """Request graceful termination of only the exact Linux desktop session roots."""
        terminations: list[LinuxSessionTermination] = []
        errors: list[str] = []
        for node in self.config.ssh_nodes:
            if not node.get("enabled") or str(node.get("os", "")).lower() != "linux":
                continue
            name = str(node.get("name", node.get("host", "linux-node")))
            try:
                output = self._linux_command(node, _linux_session_terminate_script(desktop_id))
                terminations.append(_parse_linux_session_termination(output, name))
            except RemoteProbeError as exc:
                errors.append(f"{name}: {exc}")
        return terminations, errors

    def upload_linux_files(self, files: list[Path], remote_directory: str) -> list[str]:
        """Copy known local test helpers to enabled Linux nodes with owner-only permissions."""
        errors: list[str] = []
        for node in self.config.ssh_nodes:
            if not node.get("enabled") or str(node.get("os", "")).lower() != "linux":
                continue
            name = str(node.get("name", node.get("host", "linux-node")))
            try:
                directory_script = (
                    "import os\n"
                    f"path = {json.dumps(remote_directory)}\n"
                    "os.makedirs(path, mode=0o700, exist_ok=True)\n"
                    "os.chmod(path, 0o700)\n"
                )
                self._linux_command(node, directory_script)
                for path in files:
                    self._scp_to_remote(node, path, f"{remote_directory.rstrip('/')}/{path.name}")
                mode_script = (
                    "import os\n"
                    f"paths = {json.dumps([f'{remote_directory.rstrip('/')}/{path.name}' for path in files])}\n"
                    "for path in paths:\n"
                    "    os.chmod(path, 0o700)\n"
                )
                self._linux_command(node, mode_script)
            except RemoteProbeError as exc:
                errors.append(f"{name}: {exc}")
        return errors

    def windows_session_manager_log_enabled(self) -> bool:
        return any(node.get("enabled") and str(node.get("os", "")).lower() == "windows"
                   and node.get("session_manager_log_path") for node in self.config.ssh_nodes)

    def windows_session_manager_events(self, tail_lines: int = 400) -> tuple[
            list[WindowsSessionManagerEvent], list[str]]:
        events: list[WindowsSessionManagerEvent] = []
        errors: list[str] = []
        for node in self.config.ssh_nodes:
            if not node.get("enabled") or str(node.get("os", "")).lower() != "windows":
                continue
            path = node.get("session_manager_log_path")
            if not path:
                continue
            name = str(node.get("name", node.get("host", "windows-node")))
            try:
                command = WINDOWS_SESSION_MANAGER_LOG_COMMAND.replace(
                    "__LOG_PATH__", _powershell_quote(str(path))
                ).replace("__TAIL_LINES__", str(max(1, tail_lines)))
                output = self._windows_powershell(node, command)
                events.extend(_parse_windows_session_manager_events(output, name))
            except RemoteProbeError as exc:
                errors.append(f"{name}: {exc}")
        return events, errors

    def _windows_snapshot(self, node: dict[str, object], node_name: str,
                          process_username: str | None, process_name: str | None,
                          process_session_ids: frozenset[int]) -> WindowsSnapshot:
        return _parse_windows_snapshot(self._windows_powershell(
            node, _windows_session_command(process_username, process_name, process_session_ids)), node_name)

    def _windows_powershell(self, node: dict[str, object], remote_command: str) -> str:
        encoded_command = base64.b64encode(remote_command.encode("utf-16le")).decode()
        return self._ssh_command(node, [
            "cmd", "/c", "powershell.exe", "-NoProfile", "-NonInteractive",
            "-EncodedCommand", encoded_command,
        ])

    def _linux_command(self, node: dict[str, object], remote_script: str) -> str:
        encoded_script = base64.b64encode(remote_script.encode("utf-8")).decode("ascii")
        return self._ssh_command(node, f"printf %s {encoded_script} | base64 -d | python3")

    def _ssh_command(self, node: dict[str, object], remote_command: list[str] | str) -> str:
        password, host, user = self._node_credentials(node)
        askpass = _askpass_script()
        try:
            environment = _ssh_environment(password, askpass)
            command = [
                "ssh", "-T", "-p", str(node.get("port", 22)),
                "-o", "PreferredAuthentications=password,keyboard-interactive",
                "-o", "PubkeyAuthentication=no",
                "-o", "StrictHostKeyChecking=accept-new",
                "-o", f"ConnectTimeout={self.config.ssh_connect_timeout_sec}",
                "-o", "ControlMaster=auto",
                "-o", "ControlPersist=60",
                "-o", f"ControlPath={self._control_path(node)}",
                f"{user}@{host}",
                *([remote_command] if isinstance(remote_command, str) else remote_command),
            ]
            result = subprocess.run(command, stdin=subprocess.DEVNULL, capture_output=True, text=True,
                                    encoding="utf-8", errors="replace",
                                    env=environment, timeout=self.config.ssh_connect_timeout_sec + 10,
                                    check=False)
        except (OSError, subprocess.TimeoutExpired) as exc:
            raise RemoteProbeError(type(exc).__name__) from exc
        finally:
            askpass.unlink(missing_ok=True)
        if result.returncode:
            detail = result.stderr.strip().splitlines()[-1] if result.stderr.strip() else "ssh failed"
            raise RemoteProbeError(detail)
        return result.stdout

    def _scp_to_remote(self, node: dict[str, object], local_path: Path, remote_path: str) -> None:
        if not local_path.is_file():
            raise RemoteProbeError(f"local file not found: {local_path}")
        password, host, user = self._node_credentials(node)
        askpass = _askpass_script()
        try:
            command = [
                "scp", "-p", "-P", str(node.get("port", 22)),
                "-o", "PreferredAuthentications=password,keyboard-interactive",
                "-o", "PubkeyAuthentication=no",
                "-o", "StrictHostKeyChecking=accept-new",
                "-o", f"ConnectTimeout={self.config.ssh_connect_timeout_sec}",
                "-o", "ControlMaster=auto",
                "-o", "ControlPersist=60",
                "-o", f"ControlPath={self._control_path(node)}",
                str(local_path), f"{user}@{host}:{remote_path}",
            ]
            result = subprocess.run(command, stdin=subprocess.DEVNULL, capture_output=True, text=True,
                                    encoding="utf-8", errors="replace", env=_ssh_environment(password, askpass),
                                    timeout=self.config.ssh_connect_timeout_sec + 10, check=False)
        except (OSError, subprocess.TimeoutExpired) as exc:
            raise RemoteProbeError(type(exc).__name__) from exc
        finally:
            askpass.unlink(missing_ok=True)
        if result.returncode:
            detail = result.stderr.strip().splitlines()[-1] if result.stderr.strip() else "scp failed"
            raise RemoteProbeError(detail)

    @staticmethod
    def _control_path(node: dict[str, object]) -> str:
        """Return a short, per-node ControlMaster socket path under the local temp dir."""
        identity = f"{node.get('user', '')}@{node.get('host', '')}:{node.get('port', 22)}"
        digest = hashlib.sha256(identity.encode("utf-8")).hexdigest()[:16]
        return str(Path(tempfile.gettempdir()) / f"session-scripts-ssh-{digest}")

    @staticmethod
    def _node_credentials(node: dict[str, object]) -> tuple[str, str, str]:
        password_name = str(node.get("password_env", ""))
        password = str(node.get("password", "")) or (os.environ.get(password_name) if password_name else None)
        if not password:
            raise RemoteProbeError(f"missing password or environment variable {password_name or '[unset]'}")
        host = str(node.get("host", ""))
        user = str(node.get("user", ""))
        if not host or not user:
            raise RemoteProbeError("host or user is missing")
        return password, host, user


def _askpass_script() -> Path:
    with tempfile.NamedTemporaryFile("w", prefix="session-scripts-askpass-", delete=False) as stream:
        stream.write('#!/bin/sh\nprintf "%s\\n" "$SESSION_SCRIPTS_REMOTE_PASSWORD"\n')
        path = Path(stream.name)
    path.chmod(stat.S_IRUSR | stat.S_IWUSR | stat.S_IXUSR)
    return path


def _ssh_environment(password: str, askpass: Path) -> dict[str, str]:
    return os.environ | {
        "DISPLAY": "session-scripts",
        "SESSION_SCRIPTS_REMOTE_PASSWORD": password,
        "SSH_ASKPASS": str(askpass),
        "SSH_ASKPASS_REQUIRE": "force",
    }


def _powershell_quote(value: str) -> str:
    return value.replace("'", "''")


def new_windows_sessions(before: list[WindowsSnapshot], after: list[WindowsSnapshot],
                         username_pattern: str | None = None) -> list[WindowsSnapshot]:
    pattern = re.compile(username_pattern) if username_pattern else None
    previous = {snapshot.node_name: snapshot.sessions for snapshot in before}
    snapshots = []
    for snapshot in after:
        sessions = snapshot.sessions - previous.get(snapshot.node_name, frozenset())
        if pattern:
            sessions = frozenset(session for session in sessions if pattern.fullmatch(session.username))
        if sessions:
            snapshots.append(WindowsSnapshot(snapshot.node_name, sessions))
    return snapshots


def windows_sessions_present(expected: list[WindowsSnapshot], current: list[WindowsSnapshot]) -> bool:
    actual = {snapshot.node_name: snapshot.sessions for snapshot in current}
    return any(sessions & actual.get(node_name, frozenset())
               for node_name, sessions in ((snapshot.node_name, snapshot.sessions) for snapshot in expected))


def new_windows_processes(before: list[WindowsSnapshot], after: list[WindowsSnapshot], username: str,
                          process_name: str) -> list[WindowsSnapshot]:
    previous = {snapshot.node_name: snapshot.processes for snapshot in before}
    snapshots = []
    for snapshot in after:
        processes = snapshot.processes - previous.get(snapshot.node_name, frozenset())
        processes = frozenset(process for process in processes
                              if _windows_username_matches(process.username, username)
                              and process.name.casefold() == process_name.casefold())
        if processes:
            snapshots.append(WindowsSnapshot(snapshot.node_name, frozenset(), processes))
    return snapshots


def matching_windows_processes(snapshots: list[WindowsSnapshot], username: str,
                               process_name: str) -> list[WindowsSnapshot]:
    matches = []
    for snapshot in snapshots:
        processes = frozenset(process for process in snapshot.processes
                              if _windows_username_matches(process.username, username)
                              and process.name.casefold() == process_name.casefold())
        if processes:
            matches.append(WindowsSnapshot(snapshot.node_name, frozenset(), processes))
    return matches


def _windows_username_matches(actual: str, expected: str) -> bool:
    """Match Windows owner values with or without DOMAIN\\ prefix or @domain suffix."""
    actual_folded = actual.strip().casefold()
    expected_folded = expected.strip().casefold()
    if actual_folded == expected_folded:
        return True
    actual_short = actual_folded.rsplit("\\", 1)[-1].rsplit("/", 1)[-1]
    expected_short = expected_folded.rsplit("\\", 1)[-1].rsplit("/", 1)[-1]
    actual_short = actual_short.split("@", 1)[0]
    expected_short = expected_short.split("@", 1)[0]
    return actual_short == expected_short


def windows_processes_present(expected: list[WindowsSnapshot], current: list[WindowsSnapshot]) -> bool:
    actual = {snapshot.node_name: snapshot.processes for snapshot in current}
    return any(processes & actual.get(node_name, frozenset())
               for node_name, processes in ((snapshot.node_name, snapshot.processes)
                                            for snapshot in expected))


def windows_session_ids(expected_sessions: list[WindowsSnapshot],
                        expected_processes: list[WindowsSnapshot]) -> dict[str, frozenset[int]]:
    values: dict[str, set[int]] = {}
    for snapshot in expected_sessions:
        values.setdefault(snapshot.node_name, set()).update(session.session_id for session in snapshot.sessions)
    for snapshot in expected_processes:
        values.setdefault(snapshot.node_name, set()).update(process.session_id for process in snapshot.processes)
    return {node_name: frozenset(session_ids) for node_name, session_ids in values.items() if session_ids}


def new_windows_session_manager_events(before: list[WindowsSessionManagerEvent],
                                       after: list[WindowsSessionManagerEvent]) -> list[WindowsSessionManagerEvent]:
    return [event for event in after if event not in set(before)]


def windows_logoff_confirmed(events: list[WindowsSessionManagerEvent],
                             expected_session_ids: dict[str, frozenset[int]]) -> bool:
    if not expected_session_ids:
        return False
    event_types = {(event.node_name, event.session_id, event.event_type) for event in events}
    return all((node_name, session_id, "LOGOFF") in event_types
               and (node_name, session_id, "WTS_LOGOFF_OK") in event_types
               for node_name, session_ids in expected_session_ids.items() for session_id in session_ids)


def windows_session_ids_for_job(events: list[WindowsSessionManagerEvent],
                                job_id: object) -> dict[str, frozenset[int]]:
    expected = str(job_id)
    values: dict[str, set[int]] = {}
    for event in events:
        if event.event_type == "SESSION_JOB_BOUND" and event.job_id == expected:
            values.setdefault(event.node_name, set()).add(event.session_id)
    return {node_name: frozenset(session_ids) for node_name, session_ids in values.items()}


def windows_session_ids_present(expected_session_ids: dict[str, frozenset[int]],
                                current: list[WindowsSnapshot]) -> bool:
    for snapshot in current:
        actual = {session.session_id for session in snapshot.sessions}
        actual.update(process.session_id for process in snapshot.processes)
        if actual & expected_session_ids.get(snapshot.node_name, frozenset()):
            return True
    return False


def windows_session_processes(snapshots: list[WindowsSnapshot],
                              expected_session_ids: dict[str, frozenset[int]]) -> list[WindowsProcess]:
    processes = [process for snapshot in snapshots for process in snapshot.processes
                 if process.session_id in expected_session_ids.get(snapshot.node_name, frozenset())]
    return sorted(processes, key=lambda process: (process.session_id, process.name, process.pid))
