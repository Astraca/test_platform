import json
from typing import Any
from urllib.parse import parse_qsl, urlencode, urlsplit, urlunsplit

from .model import NetworkRecord

REDACTED = "[REDACTED]"
SENSITIVE = {"authorization", "cookie", "set-cookie", "sec-websocket-key", "password", "token", "ticket", "signature"}
FRAME_FIELDS = {"appid", "desktopid", "id", "jobid", "operation", "status", "event", "type", "action"}


def _safe(value: Any) -> Any:
    if isinstance(value, dict):
        return {key: (REDACTED if any(part in key.lower() for part in SENSITIVE) else _safe(item))
                for key, item in value.items()}
    if isinstance(value, list):
        return [_safe(item) for item in value]
    return value


def _safe_url(url: str | None) -> str | None:
    if not url:
        return url
    parts = urlsplit(url)
    query = [(key, REDACTED if any(word in key.lower() for word in SENSITIVE | {"sessionid"}) else val)
             for key, val in parse_qsl(parts.query, keep_blank_values=True)]
    return urlunsplit((parts.scheme, parts.netloc, parts.path, urlencode(query), parts.fragment))


def _frame_summary(payload: object) -> dict[str, Any]:
    if not isinstance(payload, str):
        return {"type": type(payload).__name__}
    try:
        value = json.loads(payload)
    except ValueError:
        return {"type": "non_json", "length": len(payload)}

    fields: list[dict[str, Any]] = []

    def visit(item: Any, path: str = "", depth: int = 0) -> None:
        if depth > 5 or len(fields) >= 100:
            return
        if isinstance(item, dict):
            for key, child in item.items():
                child_path = f"{path}.{key}" if path else key
                if key.lower() in FRAME_FIELDS and isinstance(child, (str, int, float, bool)):
                    fields.append({"path": child_path, "value": child})
                visit(child, child_path, depth + 1)
        elif isinstance(item, list):
            for child in item[:20]:
                visit(child, path, depth + 1)

    visit(value)
    return {"type": "json", "fields": fields}


def parse_performance_message(raw: str | dict[str, Any]) -> NetworkRecord | None:
    try:
        message = json.loads(raw) if isinstance(raw, str) else raw
        method = message["message"]["method"]
        params = message["message"].get("params", {})
    except (TypeError, ValueError, KeyError):
        return None
    supported = {
        "Network.requestWillBeSent": "http_request", "Network.responseReceived": "http_response",
        "Network.webSocketCreated": "websocket_created",
        "Network.webSocketWillSendHandshakeRequest": "websocket_handshake_request",
        "Network.webSocketHandshakeResponseReceived": "websocket_handshake_response",
        "Network.webSocketClosed": "websocket_closed", "Network.webSocketFrameError": "websocket_error",
        "Network.webSocketFrameReceived": "websocket_frame_received",
        "Network.webSocketFrameSent": "websocket_frame_sent",
    }
    kind = supported.get(method)
    if kind is None:
        return None
    response = params.get("response", {})
    metadata = _safe(params)
    if kind in {"websocket_frame_received", "websocket_frame_sent"}:
        frame = params.get("response", {})
        if isinstance(frame, dict):
            safe_frame = metadata.get("response")
            if isinstance(safe_frame, dict):
                safe_frame["payloadData"] = _frame_summary(frame.get("payloadData"))
    return NetworkRecord(kind, method, params.get("requestId"),
                         _safe_url(params.get("url") or response.get("url")), params.get("timestamp"), metadata)
