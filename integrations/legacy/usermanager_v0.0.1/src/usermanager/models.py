from __future__ import annotations

from dataclasses import dataclass, field
from typing import Optional, Tuple


@dataclass(frozen=True)
class UserRecord:
    row_number: int
    login_name: str
    display_name: str
    password: str = field(repr=False)
    department_path: str = ""
    phone: str = ""
    email: str = ""
    id_number: str = ""
    description: str = ""
    roles: Tuple[str, ...] = ()
    expiration_date: Optional[str] = None
    department_id: Optional[int] = None

    @property
    def object_id(self) -> str:
        return self.login_name
