from dataclasses import dataclass
from pathlib import Path
from typing import Any


@dataclass(frozen=True)
class Scenario:
    appid: str
    appname: str
    idle_timeout_sec: int | None = None
    idle_wait_sec: int | None = None
    cpu_percent: float | None = None
    source: dict[str, Any] | None = None
    app_os: str | None = None

    @property
    def wait_seconds(self) -> int:
        return self.idle_wait_sec or ((self.idle_timeout_sec + 30) if self.idle_timeout_sec is not None else 60)

def load_scenarios(path: Path) -> list[Scenario]:
    if path.suffix.lower() == ".xlsx":
        from openpyxl import load_workbook
        sheet = load_workbook(path, read_only=True, data_only=True).active
        rows = sheet.iter_rows(values_only=True)
        headers = [str(value).strip() if value is not None else "" for value in next(rows)]
        data = [dict(zip(headers, row, strict=False)) for row in rows]
    else:
        import csv
        with path.open(newline="", encoding="utf-8-sig") as stream:
            data = list(csv.DictReader(stream))
    scenarios = []
    for row in data:
        appid = row.get("appid") or row.get("appId")
        appname = row.get("appname") or row.get("appName") or appid
        # Keep rows with a name but no ID so the CLI can report the missing
        # appId explicitly instead of silently dropping the requested app.
        if not appname:
            continue
        if row.get("idle_timeout_sec"):
            idle_seconds = int(float(row["idle_timeout_sec"]))
        elif row.get("idleTime"):
            idle_seconds = int(float(row["idleTime"]) * 60)
        else:
            idle_seconds = None
        cpu_value = row.get("idleCpuThreshold") or row.get("cpuPercent") or row.get("cpu_percent")
        cpu_percent = float(cpu_value) if cpu_value not in (None, "") else None
        scenarios.append(Scenario(str(appid or ""), str(appname), idle_seconds,
                                  int(row["idle_wait_sec"]) if row.get("idle_wait_sec") else None,
                                  cpu_percent, row, str(row.get("appOs", "")).lower() or None))
    if not scenarios:
        raise ValueError("Scenario file contains no rows with appid and appname")
    return scenarios
