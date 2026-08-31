# Session Test CLI

`api.csv` is the shared application configuration. The important columns are:

- `appId`, `appName`: application identity

The validator logs in and calls the portal's `queryBaseInfoByPk` endpoint for every selected
application. The returned `idleTime` (minutes), `idleCpuThreshold`, `appOs`, `appPath`, and session
settings are authoritative. Therefore a minimal input file is enough:

```csv
appId,appName
glx,GLX
cpustres,CPU Stress
```

Existing files that also contain `idleTime` or `idleCpuThreshold` remain compatible; those local
values are replaced by the current portal values before testing.

Use the API path by default; it logs in, starts sessions, and monitors them without opening Chrome.

```bash
# Check credentials, application visibility, and configuration only
uv run session preflight --config api.csv --all

# Run validation for every row with idleTime and idleCpuThreshold
uv run session validate --config api.csv --all

# Preflight, then run validation
uv run session all --config api.csv --all
```

For one application:

```bash
uv run session validate --config api.csv --app wordpad_multiapp
```

For an application that needs manual interaction in the portal before it begins using CPU, use
manual-portal mode. Wait for the `人工门户` line before logging into the portal and opening the
already-created session. The CLI then performs remote CPU monitoring only, so it does not re-login
to the portal or contend with the browser's account session:

```bash
uv run session validate --config api.csv --app cpustres --manual-portal --manual-observe-sec 900
```

`--manual-observe-sec` defaults to 900 seconds. Manual-portal mode does not poll portal release
state and does not auto-logout at `2 × idleTime`; it ends as `WARN` because release must be checked
separately after the manual operation.

Non-sensitive runtime settings are loaded from `config.toml`; `.env` contains only credentials.
The current monitor interval is `[monitor].interval_ms = 1000` (1 second). For 500ms, set it to `500`.
Proxy settings are in `[proxy]`; SSH nodes are configured with repeated `[[ssh.nodes]]` blocks.

For optional Windows confirmation, set the Windows node's `enabled = true`. The internal-node
configuration stores its SSH password in `config.toml`; `password_env` remains available as a fallback.
For each Windows
application, the validator compares `quser` snapshots before launch and after portal confirmation,
then verifies that the newly observed `username + SessionId` disappears after portal release. A node
query failure or an ambiguous mapping is reported as `WARN`; a mapped session that remains after the
15-second grace period is `FAIL`.

For application IDs containing `realname`, Windows confirmation instead compares `Win32_Process`
owner, executable name, and PID. It tracks the newly created process owned by the portal user, for
example `hfeng + wordpad.exe + PID`, and confirms that PID disappears after release. When the process
already existed before the launch snapshot, it is reported as a reused-process association and its PID
is still checked after release. Other Windows
applications continue to use the configured `temporary_user_pattern` and `quser` SessionId.

When the Windows node config includes `session_manager_log_path`, the validator also records a log
baseline before launch. It uses the `getSession output` block to directly bind the portal
`desktopId`/job ID to a Windows `SessionId`, with the process or `quser` association retained as a
cross-check. The binding is retried briefly after the portal first reports the session, because the
node log can be written after the portal row appears. After the portal removes the target `desktopId`, it waits for the associated Windows
`SessionId` to produce both `LOGOFF` and `WTSLogoffSession ok` in
`JHSessionManager.log`, then confirms the session/process is gone. Log lines from before the baseline
or for another SessionId do not count. A missing log confirmation is `WARN`; a mapped session or PID
still present after the 15-second grace period is `FAIL`.

Applications configured with `shareSession=true`, or whose ID contains `multiapp`, are treated as a
shared Windows resource session. The validator records every process currently in the mapped
SessionId and reports its count as the session is released. A full resource release requires the
portal record to disappear, `LOGOFF` plus `WTSLogoffSession ok`, no remaining Windows SessionId, and
zero processes in that SessionId. If only the target portal application disappears while another
shared application still occupies the resource session, the result is `WARN` rather than `FAIL`.

Rows without `idleTime` or `idleCpuThreshold` are printed once at the beginning as `SKIP` and do
not start a session. An empty `appId` is reported as `SKIP | 未填写 appId`; an unknown or
inaccessible appId is reported as `SKIP | 应用不存在或无权访问`. For Linux sessions, the remote
cross-check samples the
`JHAppSession -sid <desktopId>` process tree and reports the sum of `%CPU` divided by the
node's logical CPU count. For example, a process-tree sum of `190%` on a 16-core node is
reported as `11.9%` and can be compared directly with `idleCpuThreshold`. This is diagnostic
evidence; the portal's own idle/release decision remains authoritative.

For Windows sessions, the same normalized CPU calculation is available after the validator binds
the portal job to a `SessionId`: it samples the cumulative `Get-Process.CPU` time twice over 1 second,
sums only processes whose executable name matches the application's `appPath` within that SessionId,
then divides by the node's logical CPU count. The CLI shows
the normalized value, process sum, core count, and process count every second. A missing
`SessionId` association is reported as remote evidence unavailable; the validator never uses the
whole-node CPU or unrelated PowerShell/desktop-process CPU as a substitute.

To generate CPU load in a Windows session for a manual policy test, run
`scripts/remote/windows/manual_cpu_load.ps1` **inside the target session**. For example, on a
16-core node, four workers at 90% produce roughly `4 * 90 / 16 = 22.5%` normalized session CPU:

```powershell
.\manual_cpu_load.ps1 -TargetPercentPerWorker 90 -Workers 4 -DurationSec 150
```

The script is bounded to 30 minutes and eight workers, stops child processes on normal completion
or interruption, and gives every child the caller's Windows `SessionId`. It is suitable only when
the platform policy uses a whole-session/process-tree CPU scope. Do not use it to test an application
such as `wordpad.exe` when the platform tracks that executable alone. Do not launch it over SSH or
in an administrator session when validating another user's application session.

`validate` and `all` print a final aligned `PASS`/`FAIL`/`WARN`/`SKIP` summary, including the
configured idle time, actual time to confirmation, and deviation. A terminal emits colored result
states unless `--no-color` or `NO_COLOR` is used. Progress is printed on startup, on state changes,
and every second; Linux and Windows session CPU evidence is also sampled every second over a reused SSH connection.
For a Linux or Windows session whose normalized CPU remains above `idleCpuThreshold` after its first configured
idle period, the validator waits until `2 × idleTime`. If the session is still present and CPU has
remained above the threshold, it is a `PASS`: the summary's `原因` column states that the CPU idle
policy was verified. It then calls the same native logout endpoint used by **My Sessions**,
`GET /appform/application/destroySession?desktopIds=<desktopId>`, and waits for the normal portal and
remote release confirmations. A HTTP success with an explicit `isSuccess: false` is treated as a
failed logout request.
The command returns a nonzero exit code when any configured application fails.
`SKIP` does not make the command fail. A normal `PASS` requires the
target `desktopId` to appear in `graphicList`, then disappear in three consecutive successful polls.

Monitor using the interval from `config.toml`:

```bash
uv run app api-monitor --app wordpad_multiapp_roaming --duration 30

# Manually invoke the same logout action as My Sessions for one known desktopId
uv run app api-logout --desktop-id 327
```

`idleTimeSecond` is accumulated user/session idle time. `idleRemainingTimeSecond` is the platform's remaining idle-time countdown. They are not wall-clock runtime. `runTimeSecond` is session runtime. API status/timers are the primary session signal; SSH is reserved for a later independent cross-check of the remote process/session.

For Linux confirmation, configure the node with `os = "linux"` and the per-user
`session_log_root`, for example `/jhinno/6.7/appserver/jhapp/logs/hfeng`. After the portal creates a
`desktopId`, the validator reads `<session_log_root>/<date>/<desktopId>/JHAppSession.log`, locates any
`jhdisplay_*_stop.log`, and lists the `JHAppSession -sid <desktopId>` process tree, including
per-process CPU and normalized session CPU. After
portal release, a strong Linux confirmation requires both `done:` in a matching stop log and zero
matching processes. A process still present after 15 seconds is `FAIL`; missing log evidence or a
remote-query failure is `WARN`. The configured non-root account is sufficient when it can read that
log root and run `ps`; root is not otherwise required.
