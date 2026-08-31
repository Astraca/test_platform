from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Any, Dict, Iterable, List, Optional

from .errors import DepartmentResolutionError


SEGMENT_RE = re.compile(r"^(?P<cn>[^()]+)\((?P<en>[^()]+)\)$")


def _nodes(value: Any) -> List[Dict[str, Any]]:
    if isinstance(value, dict):
        for key in ("data", "children", "tree"):
            if isinstance(value.get(key), list):
                return value[key]
        return [value]
    return value if isinstance(value, list) else []


def _department(node: Dict[str, Any]) -> Dict[str, Any]:
    value = node.get("department")
    return value if isinstance(value, dict) else node


def _matches(node: Dict[str, Any], segment: str) -> bool:
    department = _department(node)
    title = str(node.get("title", ""))
    cn = str(department.get("depNameCN", department.get("nameCn", "")))
    en = str(department.get("depName", department.get("name", "")))
    match = SEGMENT_RE.fullmatch(segment)
    if match:
        return (match.group("cn"), match.group("en")) in {(cn, en), (title.split("(")[0], title[title.find("(") + 1:-1] if "(" in title and title.endswith(")") else "")}
    return segment in {title, cn, en}


def split_department_path(path: str) -> List[str]:
    """Parse the canonical department path without dropping empty segments."""
    if not path or not path.strip():
        raise DepartmentResolutionError("所属部门路径为空")
    raw_segments = path.split("/")
    if any(not segment.strip() for segment in raw_segments):
        raise DepartmentResolutionError("所属部门路径包含空段: {}".format(path))
    segments = [segment.strip() for segment in raw_segments]
    invalid = next((segment for segment in segments if not SEGMENT_RE.fullmatch(segment)), None)
    if invalid is not None:
        raise DepartmentResolutionError(
            "部门路径段格式无效，应使用 中文名(英文名): {}".format(invalid)
        )
    return segments


def flatten_departments(tree: Any) -> List[Dict[str, Any]]:
    """Return a stable, auditable view of the portal department tree."""
    departments: List[Dict[str, Any]] = []

    def visit(nodes: Any, parent_path: str = "", parent_id: int | None = None) -> None:
        for node in _nodes(nodes):
            if not isinstance(node, dict):
                continue
            department = _department(node)
            name_cn = str(department.get("depNameCN", department.get("nameCn", ""))).strip()
            name_en = str(department.get("depName", department.get("name", ""))).strip()
            dep_id = department.get("depId", node.get("value"))
            if not name_cn or not name_en:
                raise DepartmentResolutionError("部门缺少完整中英文名称")
            try:
                dep_id = int(dep_id)
            except (TypeError, ValueError) as exc:
                raise DepartmentResolutionError("部门缺少有效 depId: {}({})".format(name_cn, name_en)) from exc
            segment = "{}({})".format(name_cn, name_en)
            path = segment if not parent_path else parent_path + "/" + segment
            item = {
                "path": path,
                "name_cn": name_cn,
                "name_en": name_en,
                "dep_id": dep_id,
                "parent_id": parent_id,
                "depth": path.count("/") + 1,
            }
            # These fields explain the portal's scheduler-side department state.
            # They are optional because older portal versions omit them.
            if "gidNumber" in department:
                item["gid_number"] = department.get("gidNumber")
            if "depTId" in department:
                item["dep_t_id"] = department.get("depTId")
            if "synchronizeValue" in department:
                item["synchronize_value"] = department.get("synchronizeValue")
            departments.append(item)
            visit(node.get("children", []), path, dep_id)

    visit(tree)
    return departments


def department_paths_by_id(value: Any) -> Dict[int, str]:
    """Build an in-memory department ID to canonical path index."""
    if isinstance(value, dict):
        departments = value.get("departments", [])
    else:
        departments = value
    if not isinstance(departments, list):
        raise DepartmentResolutionError("门户部门目录格式错误")
    result: Dict[int, str] = {}
    for item in departments:
        if not isinstance(item, dict):
            continue
        try:
            department_id = int(item.get("dep_id"))
        except (TypeError, ValueError) as exc:
            raise DepartmentResolutionError("门户部门目录存在无效 dep_id") from exc
        path = str(item.get("path") or "").strip()
        if not path:
            raise DepartmentResolutionError("门户部门目录存在空路径: {}".format(department_id))
        previous = result.get(department_id)
        if previous is not None and previous != path:
            raise DepartmentResolutionError("门户部门目录存在重复部门 ID: {}".format(department_id))
        result[department_id] = path
    return result


def load_department_catalog(path: str | Path) -> Dict[int, str]:
    source = Path(path)
    if not source.is_file():
        raise DepartmentResolutionError(
            "本地门户部门目录不存在: {}；请先执行 preflight 同步门户部门配置".format(source)
        )
    try:
        value = json.loads(source.read_text(encoding="utf-8"))
    except (OSError, UnicodeDecodeError, json.JSONDecodeError) as exc:
        raise DepartmentResolutionError("无法读取门户部门目录 {}: {}".format(source, exc)) from exc
    return department_paths_by_id(value)


def resolve_department(tree: Any, path: str) -> int:
    segments = split_department_path(path)
    current = _nodes(tree)
    matched: Optional[Dict[str, Any]] = None
    for segment in segments:
        candidates = [node for node in current if isinstance(node, dict) and _matches(node, segment)]
        if len(candidates) != 1:
            if not candidates:
                raise DepartmentResolutionError("找不到部门: {}".format(segment))
            raise DepartmentResolutionError("部门名称不唯一: {}".format(segment))
        matched = candidates[0]
        current = _nodes(matched.get("children", []))
    department = _department(matched or {})
    dep_id = department.get("depId", matched.get("value") if matched else None)
    try:
        return int(dep_id)
    except (TypeError, ValueError) as exc:
        raise DepartmentResolutionError("部门缺少有效 depId: {}".format(path)) from exc
