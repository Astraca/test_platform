import json
from pathlib import Path
from typing import Any

from selenium.common.exceptions import WebDriverException

from .chrome_perf import parse_performance_message

SUMMARY_KEYS = ("app", "idle", "timeout", "cpu", "util", "node", "host", "name", "status", "id")


def _body_summary(body: str) -> Any:
    try:
        value = json.loads(body)
    except (TypeError, ValueError):
        return {"type": "non_json", "length": len(body)}

    paths: list[dict[str, str]] = []

    def visit(item: Any, path: str = "", depth: int = 0) -> None:
        if depth > 5:
            return
        if isinstance(item, dict):
            for key, value in item.items():
                if any(part in key.lower() for part in SUMMARY_KEYS):
                    child = f"{path}.{key}" if path else key
                    paths.append({"path": child, "type": type(value).__name__})
                    visit(value, child, depth + 1)
        elif isinstance(item, list):
            for value in item[:10]:
                visit(value, path, depth + 1)

    visit(value)
    return {"fieldPaths": paths[:500]}


class NetworkProbe:
    def __init__(self, driver: Any, artifact_dir: Path) -> None:
        self.driver, self.artifact_dir = driver, artifact_dir

    def drain(self) -> list[dict[str, Any]]:
        records = []
        for entry in self.driver.get_log("performance"):
            record = parse_performance_message(entry.get("message", ""))
            if record:
                item = {"kind": record.kind, "method": record.method, "requestId": record.request_id,
                        "url": record.url, "nativeTimestamp": record.native_timestamp, **record.metadata}
                if record.kind == "http_response" and record.request_id and record.url and any(
                    marker in record.url for marker in ("getAppList", "findChooseBaseList", "workspace", "mydesktop")
                ):
                    try:
                        body = self.driver.execute_cdp_cmd(
                            "Network.getResponseBody", {"requestId": record.request_id}
                        ).get("body", "")
                        item["responseBodySummary"] = _body_summary(body)
                    except WebDriverException as exc:
                        item["responseBodyError"] = type(exc).__name__
                records.append(item)
        return records

    def write(self, records: list[dict[str, Any]]) -> None:
        http = [r for r in records if r["kind"].startswith("http_")]
        sockets = [r for r in records if r["kind"].startswith("websocket_")]
        for name, rows in (("http.jsonl", http), ("websockets.jsonl", sockets)):
            with (self.artifact_dir / name).open("a", encoding="utf-8") as stream:
                for row in rows:
                    stream.write(json.dumps(row, sort_keys=True) + "\n")
