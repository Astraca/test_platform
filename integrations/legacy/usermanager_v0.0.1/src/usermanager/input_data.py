from __future__ import annotations

import csv
import re
import zipfile
from dataclasses import replace
from pathlib import Path
from typing import Dict, Iterable, List, Mapping, Sequence, Tuple
from xml.etree import ElementTree

from .models import UserRecord
from .departments import department_paths_by_id
from .roles import parse_roles


FIELD_ALIASES = {
    "登录账号": "login_name",
    "用户名": "display_name",
    "用户中文名": "display_name",
    "用户密码": "password",
    "所属部门": "department_path",
    "所属部门ID": "department_id",
    "部门ID": "department_id",
    "电话号码": "phone",
    "邮箱": "email",
    "身份证号码": "id_number",
    "描述或备注信息": "description",
    "说明": "description",
    "用户角色": "roles",
    "用户角色编号": "roles",
    "角色编号": "roles",
    "账号过期时间": "expiration_date",
}
REQUIRED_FIELDS = {"login_name", "display_name", "password"}
HEADER_NOTE_RE = re.compile(r"(?:\n|\r|注：|例：).*$", re.S)


def normalize_header(value: str) -> str:
    value = str(value or "").replace("\r\n", "\n").strip()
    value = HEADER_NOTE_RE.sub("", value)
    value = value.replace("（必填）", "").replace("(必填)", "")
    return re.sub(r"\s+", "", value).strip()


def _clean(value: object) -> str:
    return "" if value is None else str(value).strip()


def _password(value: object) -> str:
    return "" if value is None else str(value)


def _department_id(value: object) -> int | None:
    cleaned = _clean(value)
    if not cleaned:
        return None
    if not cleaned.isdigit() or int(cleaned) <= 0:
        raise ValueError("所属部门ID 必须为空或正整数")
    return int(cleaned)


def _map_headers(headers: Sequence[str]) -> Dict[int, str]:
    mapping: Dict[int, str] = {}
    seen = set()
    unknown = []
    for index, raw in enumerate(headers):
        normalized = normalize_header(raw)
        if not normalized:
            continue
        field = FIELD_ALIASES.get(normalized)
        if field is None:
            unknown.append(normalized)
            continue
        if field in seen:
            raise ValueError("输入文件存在重复字段: {}".format(normalized))
        seen.add(field)
        mapping[index] = field
    if unknown:
        raise ValueError("输入文件存在未知字段: {}".format(", ".join(unknown)))
    missing = REQUIRED_FIELDS - seen
    if missing:
        names = {field: name for name, field in FIELD_ALIASES.items()}
        raise ValueError("输入文件缺少必填字段: {}".format(", ".join(names[field] for field in sorted(missing))))
    if "department_path" not in seen and "department_id" not in seen:
        raise ValueError("输入文件必须包含 所属部门 或 所属部门ID 字段")
    return mapping


def _records_from_rows(
    rows: Iterable[Tuple[int, Sequence[object]]],
    default_roles: Iterable[str],
    role_catalog: Mapping[str, str] | None = None,
) -> List[UserRecord]:
    rows = list(rows)
    if not rows:
        raise ValueError("输入文件没有表头")
    header_row, headers = rows[0]
    mapping = _map_headers([str(item or "") for item in headers])
    default_role_tuple = parse_roles(default_roles, dict(role_catalog or {}))
    records = []
    for row_number, values in rows[1:]:
        if not any(str(value or "").strip() for value in values):
            continue
        data = {field: values[index] if index < len(values) else "" for index, field in mapping.items()}
        roles = parse_roles(_clean(data.get("roles")), dict(role_catalog or {})) if _clean(data.get("roles")) else default_role_tuple
        records.append(
            UserRecord(
                row_number=row_number,
                login_name=_clean(data.get("login_name")),
                display_name=_clean(data.get("display_name")),
                password=_password(data.get("password")),
                department_path=_clean(data.get("department_path")),
                department_id=_department_id(data.get("department_id")),
                phone=_clean(data.get("phone")),
                email=_clean(data.get("email")),
                id_number=_clean(data.get("id_number")),
                description=_clean(data.get("description")),
                roles=roles,
                expiration_date=_clean(data.get("expiration_date")) or None,
            )
        )
    return records


def _read_csv(path: Path) -> List[Tuple[int, Sequence[object]]]:
    with path.open("r", encoding="utf-8-sig", newline="") as stream:
        reader = csv.reader(stream)
        return [(index, row) for index, row in enumerate(reader, start=1)]


XML_NS = "http://schemas.openxmlformats.org/spreadsheetml/2006/main"
REL_NS = "http://schemas.openxmlformats.org/officeDocument/2006/relationships"
PKG_REL_NS = "http://schemas.openxmlformats.org/package/2006/relationships"


def _column_number(reference: str) -> int:
    letters = re.match(r"[A-Z]+", reference.upper())
    if not letters:
        raise ValueError("无效的 Excel 单元格地址: {}".format(reference))
    result = 0
    for char in letters.group(0):
        result = result * 26 + ord(char) - ord("A") + 1
    return result


def _rich_text(element: ElementTree.Element) -> str:
    return "".join(node.text or "" for node in element.findall(".//{%s}t" % XML_NS))


def _xlsx_sheet_name(archive: zipfile.ZipFile) -> str:
    workbook = ElementTree.fromstring(archive.read("xl/workbook.xml"))
    relationships = ElementTree.fromstring(archive.read("xl/_rels/workbook.xml.rels"))
    relation_map = {
        relation.attrib["Id"]: relation.attrib["Target"]
        for relation in relationships.findall("{%s}Relationship" % PKG_REL_NS)
    }
    sheet = workbook.find(".//{%s}sheet" % XML_NS)
    if sheet is None:
        raise ValueError("XLSX 没有工作表")
    target = relation_map[sheet.attrib["{%s}id" % REL_NS]]
    if not target.startswith("xl/"):
        target = "xl/" + target.lstrip("/")
    return target


def _read_xlsx(path: Path) -> List[Tuple[int, Sequence[object]]]:
    with zipfile.ZipFile(path) as archive:
        shared = []
        if "xl/sharedStrings.xml" in archive.namelist():
            root = ElementTree.fromstring(archive.read("xl/sharedStrings.xml"))
            shared = [_rich_text(item) for item in root.findall("{%s}si" % XML_NS)]
        sheet = ElementTree.fromstring(archive.read(_xlsx_sheet_name(archive)))
        rows = []
        for row in sheet.findall(".//{%s}row" % XML_NS):
            row_number = int(row.attrib.get("r", len(rows) + 1))
            values: Dict[int, str] = {}
            for cell in row.findall("{%s}c" % XML_NS):
                index = _column_number(cell.attrib["r"]) - 1
                kind = cell.attrib.get("t")
                if kind == "inlineStr":
                    value = _rich_text(cell)
                else:
                    value_node = cell.find("{%s}v" % XML_NS)
                    value = value_node.text if value_node is not None and value_node.text is not None else ""
                    if kind == "s" and value:
                        value = shared[int(value)]
                values[index] = value
            if values:
                width = max(values) + 1
                rows.append((row_number, [values.get(index, "") for index in range(width)]))
        return rows


def parse_input(
    path: str | Path,
    default_roles: Iterable[str] = (),
    role_catalog: Mapping[str, str] | None = None,
) -> List[UserRecord]:
    source = Path(path)
    if not source.is_file():
        raise ValueError("输入文件不存在: {}".format(source))
    suffix = source.suffix.lower()
    if suffix == ".csv":
        rows = _read_csv(source)
    elif suffix == ".xlsx":
        rows = _read_xlsx(source)
    else:
        raise ValueError("仅支持 CSV 或 XLSX 输入文件: {}".format(source))
    return _records_from_rows(rows, default_roles, role_catalog)


def map_department_records(
    records: Iterable[UserRecord],
    departments: Mapping[int, str] | Iterable[Mapping[str, object]],
) -> Tuple[List[UserRecord], List[UserRecord]]:
    """Map department IDs in memory and return (mapped, unresolved) records."""
    paths = dict(departments) if isinstance(departments, Mapping) else department_paths_by_id(list(departments))
    mapped: List[UserRecord] = []
    unresolved: List[UserRecord] = []
    for record in records:
        if record.department_id is None:
            mapped.append(record)
            continue
        department_path = paths.get(record.department_id)
        if department_path is None:
            unresolved.append(record)
            continue
        mapped.append(replace(record, department_path=department_path))
    return mapped, unresolved
