import asyncio
import json
from typing import Any
from urllib.parse import urlencode

from backend.pet_tracker.api.app import app

def call_asgi_with_headers(
    method: str,
    path: str,
    *,
    query: dict[str, str] | None = None,
    json_body: Any = None,
    raw_body: bytes | None = None,
) -> tuple[int, Any, dict[str, str]]:
    body = raw_body if raw_body is not None else (
        json.dumps(json_body).encode("utf-8") if json_body is not None else b""
    )
    headers = [(b"accept", b"application/json")]
    if json_body is not None or raw_body is not None:
        headers.append((b"content-type", b"application/json"))

    scope = {
        "type": "http",
        "asgi": {"version": "3.0"},
        "http_version": "1.1",
        "method": method.upper(),
        "scheme": "http",
        "path": path,
        "raw_path": path.encode("utf-8"),
        "query_string": urlencode(query or {}).encode("utf-8"),
        "headers": headers,
        "client": ("127.0.0.1", 12345),
        "server": ("testserver", 80),
    }

    sent = False
    status_code = 500
    response_headers: dict[str, str] = {}
    chunks: list[bytes] = []

    async def receive() -> dict[str, Any]:
        nonlocal sent
        if not sent:
            sent = True
            return {"type": "http.request", "body": body, "more_body": False}
        return {"type": "http.disconnect"}

    async def send(message: dict[str, Any]) -> None:
        nonlocal status_code
        if message["type"] == "http.response.start":
            status_code = message["status"]
            for k, v in message.get("headers", []):
                response_headers[k.decode("latin-1").lower()] = v.decode("latin-1")
        elif message["type"] == "http.response.body":
            chunks.append(message.get("body", b""))

    asyncio.run(app(scope, receive, send))
    raw_resp = b"".join(chunks)
    if not raw_resp:
        return status_code, None, response_headers
    try:
        return status_code, json.loads(raw_resp.decode("utf-8")), response_headers
    except json.JSONDecodeError:
        return status_code, raw_resp.decode("utf-8"), response_headers

def call_asgi(
    method: str,
    path: str,
    *,
    query: dict[str, str] | None = None,
    json_body: Any = None,
    raw_body: bytes | None = None,
) -> tuple[int, Any]:
    status, data, _ = call_asgi_with_headers(
        method, path, query=query, json_body=json_body, raw_body=raw_body
    )
    return status, data