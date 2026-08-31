from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime
from typing import Any, Dict, Iterable, List, Sequence

from .client import PortalClient
from .departments import flatten_departments, resolve_department
from .errors import DepartmentResolutionError, PortalError
from .models import UserRecord
from .rsa import encrypt_password
from .roles import USER_CREATION_EXCLUDED_ROLES


@dataclass
class ItemResult:
    record: UserRecord
    status: str
    stage: str
    message: str
    department_id: int | None = None
    user_conf: str = ""

    def as_dict(self) -> Dict[str, Any]:
        return {
            "row": self.record.row_number,
            "object_id": self.record.object_id,
            "status": self.status,
            "stage": self.stage,
            "message": self.message,
            "department_id": self.department_id,
            "expected_department_id": self.record.department_id,
            "roles": list(self.record.roles),
        }


def _remote_roles(values: Any) -> set[str]:
    result = set()
    for item in values if isinstance(values, list) else []:
        if isinstance(item, dict) and item.get("role"):
            status = str(item.get("status") or "").strip().lower()
            if status in {"disable", "disabled", "0", "false", "off"}:
                continue
            role = str(item["role"])
            if role not in USER_CREATION_EXCLUDED_ROLES:
                result.add(role)
        elif isinstance(item, str) and item:
            if item not in USER_CREATION_EXCLUDED_ROLES:
                result.add(item)
    return result


def _role_snapshot(values: Any) -> List[Dict[str, Any]]:
    result = []
    for item in values if isinstance(values, list) else []:
        if isinstance(item, dict):
            result.append(dict(item))
        elif isinstance(item, str) and item:
            result.append({"role": item})
    return result


def _user_group_snapshot(values: Any) -> List[Dict[str, Any]]:
    result = []
    for item in values if isinstance(values, list) else []:
        if isinstance(item, dict):
            result.append(dict(item))
    return result


def _default_user_conf(values: Any) -> str:
    """Match the portal form: use the first returned user configuration."""
    for item in values if isinstance(values, list) else []:
        if isinstance(item, dict) and str(item.get("userConf") or "").strip():
            return str(item["userConf"]).strip()
        if isinstance(item, str) and item.strip():
            return item.strip()
    raise ValueError("门户未返回可用的默认用户配置，无法创建用户")


def build_portal_snapshot(tree: Any, roles: Any, user_groups: Any = None) -> Dict[str, Any]:
    snapshot = {
        "captured_at": datetime.now().astimezone().isoformat(timespec="seconds"),
        "departments": flatten_departments(tree),
        "roles": _role_snapshot(roles),
    }
    if user_groups is not None:
        snapshot["user_groups"] = _user_group_snapshot(user_groups)
    return snapshot


def _as_int(value: Any) -> int | None:
    try:
        return int(value)
    except (TypeError, ValueError):
        return None


def _portal_user_group_blockers(user_groups: Any) -> List[str]:
    """Find broken nested-group references before addUser can encounter them."""
    groups = [item for item in user_groups if isinstance(item, dict)] if isinstance(user_groups, list) else []
    names = {str(item.get("group_name") or "").strip() for item in groups}
    blockers = []
    for item in groups:
        group_name = str(item.get("group_name") or "").strip() or "<未命名用户组>"
        members = item.get("group_member")
        if not isinstance(members, list):
            continue
        for member in members:
            value = str(member or "").strip()
            if value.endswith("/") and value[:-1] not in names:
                blockers.append(
                    "门户用户组 {} 包含无效成员引用 {}，请先修复门户用户组配置".format(group_name, value)
                )
    return blockers


def _department_state_blocker(department: Dict[str, Any]) -> str:
    """Return a clear portal-state error for an unsynchronized child department."""
    if department.get("parent_id") is None:
        return ""
    details = []
    dep_t_id = _as_int(department.get("dep_t_id"))
    gid_number = _as_int(department.get("gid_number"))
    if "dep_t_id" in department and dep_t_id == 0:
        details.append("depTId=0")
    if "gid_number" in department and gid_number == 0:
        details.append("gidNumber=0")
    if not details:
        return ""
    return (
        "门户部门 {}（ID：{}）未完成调度器用户组初始化（{}），"
        "请先在门户完成部门/调度同步后再提交"
    ).format(department.get("path", ""), department.get("dep_id", ""), "、".join(details))


@dataclass
class PreflightReport:
    items: List[ItemResult]
    portal_snapshot: Dict[str, Any]
    blockers: List[str] = field(default_factory=list)
    portal_drift: List[str] = field(default_factory=list)
    confirmed_drift: List[str] = field(default_factory=list)
    allow_portal_drift: bool = False
    existing_users: List[str] = field(default_factory=list)

    @property
    def blocked(self) -> bool:
        return bool(self.blockers) or (bool(self.portal_drift) and not self.allow_portal_drift)

    def __iter__(self):
        return iter(self.items)

    def __len__(self) -> int:
        return len(self.items)

    def __getitem__(self, index):
        return self.items[index]


def preflight(
    client: PortalClient,
    records: Sequence[UserRecord],
    allow_portal_drift: bool = False,
    existing_user_policy: str = "skip",
    confirm_existing_delete: bool = False,
    remote_departments: Any = None,
    remote_roles: Any = None,
    remote_user_confs: Any = None,
    remote_user_groups: Any = None,
) -> PreflightReport:
    if existing_user_policy not in {"abort", "skip", "replace"}:
        raise ValueError("未知已存在用户策略: {}".format(existing_user_policy))
    tree = client.get_department_tree() if remote_departments is None else remote_departments
    portal_roles = client.get_roles() if remote_roles is None else remote_roles
    user_confs = client.get_user_confs() if remote_user_confs is None else remote_user_confs
    user_groups = (
        client.get_user_groups()
        if remote_user_groups is None and hasattr(client, "get_user_groups")
        else remote_user_groups
    )
    available_roles = _remote_roles(portal_roles)
    try:
        default_user_conf = _default_user_conf(user_confs)
    except ValueError as exc:
        default_user_conf = ""
        user_conf_blocker = str(exc)
    else:
        user_conf_blocker = ""
    snapshot = build_portal_snapshot(tree, portal_roles, user_groups)
    snapshot_departments = snapshot["departments"]
    results = []
    blockers: List[str] = []
    blockers.extend(_portal_user_group_blockers(user_groups))
    if user_conf_blocker:
        blockers.append(user_conf_blocker)
    portal_drift: List[str] = []
    confirmed_drift: List[str] = []
    existing_users: List[str] = []
    for record in records:
        try:
            department_id = resolve_department(tree, record.department_path)
            canonical_path = "/".join(part.strip() for part in record.department_path.split("/"))
            department_matches = [item for item in snapshot_departments if item["path"] == canonical_path]
            if len(department_matches) != 1 or department_matches[0]["dep_id"] != department_id:
                message = "门户部门快照无法确认: {}".format(record.department_path)
                blockers.append(message)
                raise ValueError(message)
            if record.department_id is not None and record.department_id != department_id:
                message = (
                    "本地所属部门ID与门户不一致: 路径 {}，本地ID {}，门户ID {}"
                    .format(record.department_path, record.department_id, department_id)
                )
                portal_drift.append(message)
                if allow_portal_drift:
                    confirmed_drift.append(message)
                else:
                    raise ValueError(message)
            department_snapshot = next(
                (item for item in snapshot_departments if item["dep_id"] == department_id),
                None,
            )
            if department_snapshot is not None:
                department_state_message = _department_state_blocker(department_snapshot)
                if department_state_message:
                    if department_state_message not in blockers:
                        blockers.append(department_state_message)
                    raise ValueError(department_state_message)
            unknown_roles = [role for role in record.roles if role not in available_roles]
            if unknown_roles:
                message = "门户当前不可用角色: {}".format(", ".join(unknown_roles))
                blockers.append(message)
                raise ValueError(message)
            available, message = client.check_user_name(record.login_name)
            if not available:
                existing_users.append(record.object_id)
                if existing_user_policy == "skip":
                    results.append(
                        ItemResult(
                            record,
                            "skipped",
                            "existing",
                            "按策略跳过{}".format("：{}".format(message) if message else ""),
                            department_id,
                        )
                    )
                    continue
                if existing_user_policy == "replace":
                    if confirm_existing_delete:
                        message = "用户已存在；门户删除接口尚未确认，当前未执行删除或重建"
                    else:
                        message = "用户已存在；覆盖需要显式确认删除，请添加 --confirm-existing-delete"
                else:
                    message = "用户已存在，按终止策略终止整批{}".format("：{}".format(message) if message else "")
                blockers.append("第 {} 行 {}".format(record.row_number, message))
                results.append(ItemResult(record, "failed", "existing", message, department_id))
                continue
            if record.id_number:
                available, message = client.check_user_card(record.id_number)
                if not available:
                    raise ValueError(message)
            valid, message = client.check_user_password(record.password)
            if not valid:
                raise ValueError(message)
            success_message = "预检通过"
            if record.department_id is not None and record.department_id != department_id:
                success_message += "（已确认门户部门ID变化）"
            results.append(
                ItemResult(
                    record,
                    "success",
                    "preflighted",
                    success_message,
                    department_id,
                    default_user_conf,
                )
            )
        except DepartmentResolutionError as exc:
            blockers.append("第 {} 行所属部门无法与门户快照对应: {}".format(record.row_number, exc))
            results.append(ItemResult(record, "failed", "portal_state", str(exc)))
        except (ValueError, PortalError) as exc:
            results.append(ItemResult(record, "failed", "preflight", str(exc)))
    return PreflightReport(
        results,
        snapshot,
        blockers=blockers,
        portal_drift=portal_drift,
        confirmed_drift=confirmed_drift,
        allow_portal_drift=allow_portal_drift,
        existing_users=existing_users,
    )


def create_users(client: PortalClient, preflight_results: Iterable[ItemResult], fail_fast: bool = False) -> List[ItemResult]:
    results = []
    for result in preflight_results:
        if result.status != "success":
            results.append(result)
            if fail_fast:
                break
            continue
        record = result.record
        if not result.user_conf:
            message = "预检未提供门户用户配置，拒绝发送创建请求"
            results.append(ItemResult(record, "failed", "create", message, result.department_id))
            if fail_fast:
                break
            continue
        payload: Dict[str, Any] = {
            "userName": record.login_name,
            "userNameCn": record.display_name,
            "userCard": record.id_number,
            "userDep": result.department_id,
            "userTel": record.phone,
            "userMail": record.email,
            "userNote": record.description,
            "userConf": result.user_conf,
            "userNoExpiration": not bool(record.expiration_date),
            "synchronizeValue": False,
            "userRole": ",".join(record.roles),
            "userPassword": encrypt_password(record.password),
            "userExpireTime": record.expiration_date or "",
        }
        try:
            client.create_user(payload)
            results.append(ItemResult(record, "success", "created", "创建成功", result.department_id))
        except PortalError as exc:
            results.append(ItemResult(record, "failed", "create", str(exc), result.department_id))
            if fail_fast:
                break
    return results
