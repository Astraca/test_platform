import json
from pathlib import Path

from .event import Event


class TimelineRecorder:
    def __init__(self, path: Path) -> None:
        self.path = path

    def record(self, event: Event) -> None:
        with self.path.open("a", encoding="utf-8") as stream:
            stream.write(json.dumps(event.as_dict(), sort_keys=True) + "\n")
