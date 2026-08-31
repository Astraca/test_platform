from __future__ import annotations

import re
from datetime import date, datetime, timedelta
from typing import Iterable, List, Set

from .departments import SEGMENT_RE
from .errors import InputValidationError, ValidationIssue
from .models import UserRecord
from .roles import USER_CREATION_EXCLUDED_ROLES


LOGIN_RE = re.compile(r"^[a-zA-Z0-9_.][a-zA-Z0-9_.-]*$")
DISPLAY_NAME_RE = re.compile(r"^[\u4e00-\u9fa5\u3400-\u4dbfA-Za-z0-9_\.]+$")
ID_RE = re.compile(r"^(\d{15}|\d{18}|\d{17}(X|x))$")
PHONE_RE = re.compile(r"^(\d{0,12}|0\d{2}-\d{8}|0\d{3}-\d{7,8}|(\d{4}|\d{3})-\d{3,8}-\d{1,5}|\d{7,8}-\d{1,4})$")
EMAIL_RE = re.compile(r"^([a-zA-Z0-9_.\-\+])+@(([a-zA-Z0-9-\+_])+\.)+([a-zA-Z0-9]{2,4})+$")
THREE_ADMIN_ROLES = {"Admin", "Auditor", "Security"}
ID_WEIGHTS = (7, 9, 10, 5, 8, 4, 2, 1, 6, 3, 7, 9, 10, 5, 8, 4, 2)
ID_CHECK_CODES = "10X98765432"


def _valid_calendar_date(value: str) -> bool:
    try:
        datetime.strptime(value, "%Y%m%d")
    except ValueError:
        return False
    return True


def valid_id_number(value: str) -> bool:
    if not ID_RE.fullmatch(value):
        return False
    if len(value) == 15:
        return _valid_calendar_date("19" + value[6:12])
    normalized = value.upper()
    if not _valid_calendar_date(normalized[6:14]):
        return False
    checksum = sum(int(digit) * weight for digit, weight in zip(normalized[:17], ID_WEIGHTS)) % 11
    return normalized[-1] == ID_CHECK_CODES[checksum]


def validate_records(records: Iterable[UserRecord], today: date | None = None) -> None:
    records = list(records)
    issues: List[ValidationIssue] = []
    seen: Set[str] = set()
    current_date = today or date.today()
    for record in records:
        def issue(field: str, message: str) -> None:
            issues.append(ValidationIssue(record.row_number, field, message))

        key = record.login_name.casefold()
        if not record.login_name:
            issue("登录账号", "不能为空")
        elif len(record.login_name) > 20 or not LOGIN_RE.fullmatch(record.login_name):
            issue("登录账号", "必须符合门户账号格式且最多 20 个字符")
        if key:
            if key in seen:
                issue("登录账号", "输入文件内重复")
            seen.add(key)

        if not record.display_name:
            issue("用户中文名", "不能为空")
        elif len(record.display_name) > 24 or not DISPLAY_NAME_RE.fullmatch(record.display_name):
            issue("用户中文名", "只能包含字母、数字、下划线、点和汉字，最多 24 个字符")

        if not record.password:
            issue("用户密码", "不能为空")
        else:
            if not 10 <= len(record.password) <= 64:
                issue("用户密码", "长度必须为 10-64 个字符")
            if not re.search(r"[A-Z]", record.password) or not re.search(r"[a-z]", record.password) or not re.search(r"\d", record.password):
                issue("用户密码", "必须同时包含大写字母、小写字母和数字")
            if record.password != record.password.strip():
                issue("用户密码", "不能以空格开头或结尾")
            if record.login_name and record.login_name.casefold() in record.password.casefold():
                issue("用户密码", "不能包含登录账号")

        if not record.department_path and record.department_id is None:
            issue("所属部门", "所属部门ID或所属部门至少填写一个")
        department_segments = [part.strip() for part in record.department_path.split("/")]
        if record.department_path and any(not SEGMENT_RE.fullmatch(segment) for segment in department_segments):
            issue("所属部门", "每一级都应使用 中文名(英文名) 格式，多级部门用 / 分隔")
        if record.department_id is not None and record.department_id <= 0:
            issue("所属部门ID", "必须为正整数")

        if record.department_path and "DepAdmin" in record.roles and len([segment for segment in department_segments if segment]) < 2:
            issue("用户角色", "部门管理员不能分配给根部门用户")
        if "DepAdmin" in record.roles and THREE_ADMIN_ROLES.intersection(record.roles):
            issue("用户角色", "部门管理员不能与系统管理员、安全审计员或授权管控员同时选择")
        excluded_roles = USER_CREATION_EXCLUDED_ROLES.intersection(record.roles)
        if excluded_roles:
            issue("用户角色", "门户特殊角色不能用于新增用户: {}".format(", ".join(sorted(excluded_roles))))

        if record.phone and not PHONE_RE.fullmatch(record.phone):
            issue("电话号码", "格式不符合门户校验规则")
        if record.email and not EMAIL_RE.fullmatch(record.email):
            issue("邮箱", "格式不符合门户校验规则")
        if record.id_number and not valid_id_number(record.id_number):
            issue("身份证号码", "必须为有效的 15 位或 18 位身份证号码，并通过日期和校验码检查")
        if len(record.description) > 500:
            issue("描述或备注信息", "最多 500 个字符")
        if record.expiration_date:
            if not re.fullmatch(r"\d{4}-\d{2}-\d{2}", record.expiration_date):
                issue("账号过期时间", "必须为 YYYY-MM-DD")
            else:
                try:
                    expiration_date = datetime.strptime(record.expiration_date, "%Y-%m-%d").date()
                except ValueError:
                    issue("账号过期时间", "必须为有效日期，格式为 YYYY-MM-DD")
                else:
                    if expiration_date < current_date + timedelta(days=1):
                        issue(
                            "账号过期时间",
                            "不能早于明天（至少为 {}）".format((current_date + timedelta(days=1)).isoformat()),
                        )

    if issues:
        raise InputValidationError(issues)
