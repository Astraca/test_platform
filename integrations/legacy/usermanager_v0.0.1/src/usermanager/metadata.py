"""本地保存门户部门和角色元数据，并检测门户状态变化。"""

from __future__ import annotations

import hashlib
import json
import os
import tempfile
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path
from typing import Any, Dict

from .errors import UserManagerError


class MetadataError(UserManagerError):
    """门户元数据无法保存或读取。"""


@dataclass(frozen=True)
class MetadataSyncResult:
    changed: bool
    reason: str
    metadata_path: Path
    departments_path: Path
    roles_path: Path


def _fingerprint(value: Any) -> str:
    encoded = json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(",", ":")).encode("utf-8")
    return hashlib.sha256(encoded).hexdigest()


def _atomic_write(path: Path, value: Dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, temporary = tempfile.mkstemp(prefix=".metadata-", suffix=".json", dir=str(path.parent))
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as stream:
            json.dump(value, stream, ensure_ascii=False, indent=2)
            stream.write("\n")
        os.replace(temporary, path)
    except OSError as exc:
        try:
            os.unlink(temporary)
        except OSError:
            pass
        raise MetadataError("无法保存门户元数据 {}: {}".format(path, exc)) from exc


class MetadataStore:
    def __init__(self, directory: str | Path):
        self.directory = Path(directory)
        self.metadata_path = self.directory / "portal_metadata.json"
        self.departments_path = self.directory / "portal_departments.json"
        self.roles_path = self.directory / "portal_roles.json"

    def _read_metadata(self) -> Dict[str, Any] | None:
        if not self.metadata_path.exists():
            return None
        try:
            value = json.loads(self.metadata_path.read_text(encoding="utf-8"))
        except (OSError, UnicodeDecodeError, json.JSONDecodeError) as exc:
            raise MetadataError("无法读取门户元数据 {}: {}".format(self.metadata_path, exc)) from exc
        if not isinstance(value, dict):
            raise MetadataError("门户元数据格式错误: {}".format(self.metadata_path))
        return value

    def sync(self, snapshot: Dict[str, Any], base_url: str, username: str) -> MetadataSyncResult:
        departments = snapshot.get("departments", [])
        roles = snapshot.get("roles", [])
        current_departments_hash = _fingerprint(departments)
        current_roles_hash = _fingerprint(roles)
        previous = self._read_metadata()
        identity_changed = bool(
            previous
            and (previous.get("base_url") != base_url or previous.get("username") != username)
        )
        first_capture = previous is None
        files_missing = not self.departments_path.is_file() or not self.roles_path.is_file()
        data_changed = bool(
            previous
            and (
                previous.get("departments_sha256") != current_departments_hash
                or previous.get("roles_sha256") != current_roles_hash
            )
        )
        changed = first_capture or identity_changed or data_changed
        reasons = []
        if first_capture:
            reasons.append("首次保存")
        if files_missing and not first_capture:
            reasons.append("本地门户元数据文件缺失")
        if identity_changed:
            reasons.append("base_url 或 username 已变化")
        if data_changed:
            reasons.append("门户部门或角色已更新")
        changed = changed or files_missing
        reason = "；".join(reasons) if reasons else "门户部门和角色未变化"

        captured_at = str(
            snapshot.get("captured_at")
            if changed or not previous
            else previous.get("captured_at") or snapshot.get("captured_at")
            or datetime.now().astimezone().isoformat(timespec="seconds")
        )
        if changed:
            _atomic_write(
                self.departments_path,
                {
                    "captured_at": captured_at,
                    "base_url": base_url,
                    "username": username,
                    "departments": departments,
                },
            )
            _atomic_write(
                self.roles_path,
                {
                    "captured_at": captured_at,
                    "base_url": base_url,
                    "username": username,
                    "roles": roles,
                },
            )

        metadata = {
            "schema_version": 1,
            "base_url": base_url,
            "username": username,
            "captured_at": captured_at,
            "last_checked_at": datetime.now().astimezone().isoformat(timespec="seconds"),
            "updated": changed,
            "reason": reason,
            "departments_sha256": current_departments_hash,
            "roles_sha256": current_roles_hash,
            "departments_file": str(self.departments_path),
            "roles_file": str(self.roles_path),
        }
        _atomic_write(self.metadata_path, metadata)
        return MetadataSyncResult(
            changed,
            reason,
            self.metadata_path,
            self.departments_path,
            self.roles_path,
        )
