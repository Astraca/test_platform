from __future__ import annotations

import re
import csv
import json
import os
import tempfile
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Dict, Iterable, List, Mapping, Tuple

from .errors import UserManagerError


ROLE_LABELS: Dict[str, str] = {
    "系统管理员": "Admin",
    "安全审计员": "Auditor",
    "普通用户": "CommonUser",
    "部门管理员": "DepAdmin",
    "授权管控员": "Security",
}

ROLE_NAMES: Dict[str, str] = {value: key for key, value in ROLE_LABELS.items()}
USER_CREATION_EXCLUDED_ROLES = {"UserGroupManager"}
DEFAULT_ROLE_NUMBERS: Dict[str, str] = {
    "1": "Admin",
    "2": "Auditor",
    "3": "CommonUser",
    "4": "DepAdmin",
    "5": "Security",
}
ROLE_CODE_RE = re.compile(r"^[A-Za-z][A-Za-z0-9_-]{0,23}$")
ROLE_SPLIT_RE = re.compile(r"[,，、;；\s]+")


@dataclass(frozen=True)
class RoleCatalogSyncResult:
    """门户角色与本地数字别名目录的同步结果。"""

    changed: bool
    added: Tuple[str, ...] = ()
    removed: Tuple[str, ...] = ()
    renamed: Tuple[str, ...] = ()
    excluded: Tuple[str, ...] = ()

    @property
    def reason(self) -> str:
        details = []
        if self.added:
            details.append("新增角色：{}".format("、".join(self.added)))
        if self.removed:
            details.append("移除角色：{}".format("、".join(self.removed)))
        if self.renamed:
            details.append("更新角色名称：{}".format("、".join(self.renamed)))
        if self.excluded:
            details.append("排除门户特殊角色：{}".format("、".join(self.excluded)))
        return "；".join(details) if details else "roles.csv 与门户角色未变化"


def _read_role_rows(path: Path) -> List[Dict[str, str]]:
    if not path.is_file():
        raise ValueError("角色目录不存在: {}".format(path))
    rows: List[Dict[str, str]] = []
    seen_numbers = set()
    seen_codes = set()
    with path.open("r", encoding="utf-8-sig", newline="") as stream:
        reader = csv.DictReader(stream)
        required = {"number", "code"}
        if not reader.fieldnames or not required.issubset(set(reader.fieldnames)):
            raise ValueError("角色目录必须包含 number 和 code 字段")
        for row in reader:
            number = str(row.get("number") or "").strip()
            code = str(row.get("code") or "").strip()
            name = str(row.get("name") or "").strip()
            if not number or not number.isdigit() or int(number) <= 0:
                raise ValueError("角色目录存在无效编号: {}".format(number))
            if not ROLE_CODE_RE.fullmatch(code):
                raise ValueError("角色目录存在无效角色英文名: {}".format(code))
            if number in seen_numbers:
                raise ValueError("角色目录编号重复: {}".format(number))
            if code in seen_codes:
                raise ValueError("角色英文名重复: {}".format(code))
            seen_numbers.add(number)
            seen_codes.add(code)
            rows.append({"number": number, "code": code, "name": name})
    return rows


def load_role_catalog(path: str | Path) -> Dict[str, str]:
    return {row["number"]: row["code"] for row in _read_role_rows(Path(path))}


def parse_roles(value: str | Iterable[str] | None, role_catalog: Dict[str, str] | None = None) -> Tuple[str, ...]:
    if value is None:
        return ()
    if isinstance(value, str):
        parts = [part for part in ROLE_SPLIT_RE.split(value.strip()) if part]
    else:
        parts = []
        for item in value:
            parts.extend(part for part in ROLE_SPLIT_RE.split(str(item).strip()) if part)

    result = []
    number_map = dict(DEFAULT_ROLE_NUMBERS) if role_catalog is None else dict(role_catalog)
    for part in parts:
        if part.isdigit():
            code = number_map.get(part)
            if code is None:
                raise UserManagerError("未知用户角色编号: {}".format(part))
        else:
            code = ROLE_LABELS.get(part, part)
            if code not in ROLE_NAMES and not ROLE_CODE_RE.fullmatch(code):
                raise UserManagerError("未知用户角色: {}".format(part))
        if code not in result:
            result.append(code)
    return tuple(result)


def role_display(code: str) -> str:
    return ROLE_NAMES.get(code, code)


def _enabled_role(value: Any) -> bool:
    if not isinstance(value, dict):
        return True
    status = str(value.get("status") or "").strip().lower()
    return status not in {"disable", "disabled", "0", "false", "off"}


def _portal_role_rows(values: Any) -> tuple[List[Dict[str, str]], Tuple[str, ...]]:
    rows: List[Dict[str, str]] = []
    seen = set()
    excluded = []
    for item in values if isinstance(values, list) else []:
        if isinstance(item, dict):
            code = str(item.get("role") or "").strip()
            name = str(item.get("roleCn") or item.get("name") or code).strip()
        elif isinstance(item, str):
            code = item.strip()
            name = code
        else:
            continue
        if not code or not _enabled_role(item):
            continue
        if code in USER_CREATION_EXCLUDED_ROLES:
            excluded.append(code)
            continue
        if not ROLE_CODE_RE.fullmatch(code):
            raise UserManagerError("门户角色英文名格式无效，无法写入角色目录: {}".format(code))
        if code in seen:
            continue
        seen.add(code)
        rows.append({"code": code, "name": name or code})
    if not rows:
        raise UserManagerError("门户没有可用于新增用户的启用角色")
    return rows, tuple(excluded)


def _read_history(path: Path) -> Dict[str, int]:
    if not path.is_file():
        return {}
    try:
        value = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, UnicodeDecodeError, json.JSONDecodeError) as exc:
        raise UserManagerError("无法读取角色编号历史 {}: {}".format(path, exc)) from exc
    codes = value.get("codes", {}) if isinstance(value, dict) else {}
    if not isinstance(codes, dict):
        raise UserManagerError("角色编号历史格式错误: {}".format(path))
    result = {}
    for code, number in codes.items():
        if not ROLE_CODE_RE.fullmatch(str(code)) or not isinstance(number, int) or number <= 0:
            raise UserManagerError("角色编号历史包含无效映射: {}".format(code))
        result[str(code)] = number
    return result


def _atomic_write_csv(path: Path, rows: List[Dict[str, str]]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, temporary = tempfile.mkstemp(prefix=".roles-", suffix=".csv", dir=str(path.parent))
    try:
        with os.fdopen(fd, "w", encoding="utf-8", newline="") as stream:
            writer = csv.DictWriter(stream, fieldnames=["number", "code", "name"])
            writer.writeheader()
            writer.writerows(rows)
        os.replace(temporary, path)
    except OSError as exc:
        try:
            os.unlink(temporary)
        except OSError:
            pass
        raise UserManagerError("无法保存角色目录 {}: {}".format(path, exc)) from exc


def _atomic_write_history(path: Path, codes: Mapping[str, int]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, temporary = tempfile.mkstemp(prefix=".role-history-", suffix=".json", dir=str(path.parent))
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as stream:
            json.dump({"codes": dict(sorted(codes.items()))}, stream, ensure_ascii=False, indent=2)
            stream.write("\n")
        os.replace(temporary, path)
    except OSError as exc:
        try:
            os.unlink(temporary)
        except OSError:
            pass
        raise UserManagerError("无法保存角色编号历史 {}: {}".format(path, exc)) from exc


def sync_role_catalog(
    path: str | Path,
    remote_roles: Any,
    history_path: str | Path | None = None,
) -> RoleCatalogSyncResult:
    """Align roles.csv with enabled portal roles while preserving numeric aliases."""
    source = Path(path)
    current_rows = _read_role_rows(source)
    remote_rows, excluded = _portal_role_rows(remote_roles)
    current_by_code = {row["code"]: row for row in current_rows}
    history_source = Path(history_path) if history_path is not None else source.with_name("role_catalog_history.json")
    history = _read_history(history_source)
    used_numbers = {int(row["number"]) for row in current_rows}
    used_numbers.update(history.values())
    next_number = max(used_numbers or {0}) + 1

    assigned: Dict[str, int] = {}
    for row in current_rows:
        assigned[row["code"]] = int(row["number"])
    for row in remote_rows:
        code = row["code"]
        if code not in assigned:
            historical_number = history.get(code)
            if historical_number is not None and historical_number not in assigned.values():
                assigned[code] = historical_number
            else:
                while next_number in assigned.values():
                    next_number += 1
                assigned[code] = next_number
                next_number += 1
        history[code] = assigned[code]
    for row in current_rows:
        history.setdefault(row["code"], int(row["number"]))

    remote_codes = {row["code"] for row in remote_rows}
    removed = tuple(row["code"] for row in current_rows if row["code"] not in remote_codes)
    added = tuple(row["code"] for row in remote_rows if row["code"] not in current_by_code)
    remote_by_code = {row["code"]: row for row in remote_rows}
    renamed = tuple(
        row["code"]
        for row in current_rows
        if row["code"] in remote_by_code and (row.get("name") or row["code"]) != remote_by_code[row["code"]]["name"]
    )
    new_rows = [
        {"number": str(assigned[row["code"]]), "code": row["code"], "name": row["name"]}
        for row in remote_rows
    ]
    changed = [
        (row.get("number", ""), row.get("code", ""), row.get("name", ""))
        for row in current_rows
    ] != [
        (row["number"], row["code"], row["name"])
        for row in new_rows
    ]
    if changed:
        _atomic_write_csv(source, new_rows)
    if history != _read_history(history_source):
        _atomic_write_history(history_source, history)
    return RoleCatalogSyncResult(changed, added, removed, renamed, excluded)
