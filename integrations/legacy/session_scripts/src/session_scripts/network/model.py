from dataclasses import dataclass, field
from typing import Any


@dataclass
class NetworkRecord:
    kind: str
    method: str
    request_id: str | None
    url: str | None
    native_timestamp: float | None
    metadata: dict[str, Any] = field(default_factory=dict)
