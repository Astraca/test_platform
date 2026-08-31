import time
from dataclasses import asdict, dataclass, field
from typing import Any


@dataclass(frozen=True)
class Event:
    event_type: str
    source: str
    monotonic_ns: int = field(default_factory=time.perf_counter_ns)
    wall_time: float = field(default_factory=time.time)
    native_timestamp: float | None = None
    request_id: str | None = None
    url: str | None = None
    metadata: dict[str, Any] = field(default_factory=dict)

    def as_dict(self) -> dict[str, Any]:
        return asdict(self)
