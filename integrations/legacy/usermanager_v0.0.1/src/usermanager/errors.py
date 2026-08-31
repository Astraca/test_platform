from __future__ import annotations

from dataclasses import dataclass
from typing import Iterable, List


class UserManagerError(Exception):
    """Base error for expected CLI failures."""


class ConfigurationError(UserManagerError):
    pass


class PortalError(UserManagerError):
    def __init__(self, message: str, path: str = "", status: int | None = None):
        super().__init__(message)
        self.path = path
        self.status = status


@dataclass(frozen=True)
class ValidationIssue:
    row: int
    field: str
    message: str

    def format(self) -> str:
        return "第 {} 行 [{}]: {}".format(self.row, self.field, self.message)


class InputValidationError(UserManagerError):
    def __init__(self, issues: Iterable[ValidationIssue]):
        self.issues: List[ValidationIssue] = list(issues)
        super().__init__("输入校验失败，共 {} 个问题".format(len(self.issues)))


class DepartmentResolutionError(UserManagerError):
    pass

