"""Minimal APIMart client for async image/video tasks. Standard library only.

Security notes:
- The API key is only ever sent to https://api.apimart.ai (the host is fixed).
- Redirects on authenticated calls are refused, so the key cannot be forwarded.
- Task ids from the API are validated before they are used in file names, and
  files are only written inside the chosen output directory.
"""

from __future__ import annotations

import json
import re
import shutil
import time
import urllib.error
import urllib.request
from pathlib import Path

API_BASE = "https://api.apimart.ai"
TERMINAL = {"completed", "failed", "cancelled"}
TASK_ID = re.compile(r"[A-Za-z0-9_-]{1,128}")
IMAGE_SUFFIXES = {".png", ".jpg", ".jpeg", ".webp", ".gif"}
VIDEO_SUFFIXES = {".mp4", ".mov", ".webm"}


try:  # surface our messages to the MCP client instead of a generic "Error executing tool"
    from mcp.server.mcpserver.exceptions import ToolError as _ErrorBase
except ImportError:  # pragma: no cover - lets the client module run without the MCP SDK
    _ErrorBase = RuntimeError


class APIMartError(_ErrorBase):
    pass


class _NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        raise urllib.error.HTTPError(req.full_url, code, f"refusing redirect to {newurl}", headers, fp)


_API_OPENER = urllib.request.build_opener(_NoRedirect)


class _HttpsOnlyRedirect(urllib.request.HTTPRedirectHandler):
    """Result downloads may redirect (CDN), but never to plain HTTP."""

    def redirect_request(self, req, fp, code, msg, headers, newurl):
        if not newurl.startswith("https://"):
            raise urllib.error.HTTPError(req.full_url, code, f"refusing non-HTTPS redirect to {newurl}", headers, fp)
        return super().redirect_request(req, fp, code, msg, headers, newurl)


_DOWNLOAD_OPENER = urllib.request.build_opener(_HttpsOnlyRedirect)
MAX_POLL_ERRORS = 3


def _request(method: str, path: str, key: str, body: dict | None = None) -> dict:
    data = None if body is None else json.dumps(body).encode()
    req = urllib.request.Request(f"{API_BASE}{path}", data=data, method=method)
    req.add_header("Authorization", f"Bearer {key}")
    req.add_header("Content-Type", "application/json")
    req.add_header("User-Agent", "apimart-mcp")
    try:
        with _API_OPENER.open(req, timeout=60) as resp:
            return json.load(resp)
    except urllib.error.HTTPError as err:
        detail = err.read().decode(errors="replace")[:500]
        raise APIMartError(f"HTTP {err.code} from {path}: {detail}") from None
    except urllib.error.URLError as err:
        raise APIMartError(f"Network error calling {path}: {err.reason}") from None


def check_task_id(task_id: object) -> str:
    if not isinstance(task_id, str) or not TASK_ID.fullmatch(task_id):
        raise APIMartError(f"Invalid task id: {str(task_id)[:100]!r}")
    return task_id


def submit(key: str, kind: str, payload: dict) -> str:
    """kind is 'images' or 'videos'."""
    reply = _request("POST", f"/v1/{kind}/generations", key, payload)
    data = reply.get("data")
    task = data[0] if isinstance(data, list) and data else data
    task_id = task.get("task_id") if isinstance(task, dict) else None
    try:
        return check_task_id(task_id)
    except APIMartError:
        raise APIMartError(f"Unexpected submit response: {json.dumps(reply)[:500]}") from None


def get_task(key: str, task_id: str) -> dict:
    check_task_id(task_id)
    return _request("GET", f"/v1/tasks/{task_id}?language=en", key).get("data") or {}


def wait(key: str, task_id: str, timeout: float, interval: float) -> dict:
    """Poll until the task ends or the timeout passes.

    Transient polling errors are retried; if polling keeps failing, the error
    names the task id so the result can still be fetched later instead of
    paying for a second generation.
    """
    deadline = time.monotonic() + timeout
    errors = 0
    while True:
        try:
            task = get_task(key, task_id)
            errors = 0
        except APIMartError as err:
            errors += 1
            if errors >= MAX_POLL_ERRORS:
                raise APIMartError(
                    f"{err} -- task {task_id} was submitted and may still finish; "
                    f"check it later with get_task instead of generating again"
                ) from None
            time.sleep(max(interval, 2))
            continue
        if task.get("status") in TERMINAL or time.monotonic() > deadline:
            return task
        time.sleep(interval)


def result_urls(task: dict) -> list[str]:
    result = task.get("result") or {}
    urls: list[str] = []
    for group in ("images", "videos"):
        for item in result.get(group) or []:
            value = item.get("url") if isinstance(item, dict) else None
            urls.extend(value if isinstance(value, list) else [value] if value else [])
    return [u for u in urls if isinstance(u, str)]


def download(url: str, out_dir: Path, stem: str, index: int) -> Path:
    check_task_id(stem)
    if not url.startswith("https://"):
        raise APIMartError(f"Refusing non-HTTPS result URL: {url[:200]}")
    out_dir = out_dir.expanduser().resolve()
    out_dir.mkdir(parents=True, exist_ok=True)
    suffix = Path(url.split("?", 1)[0]).suffix.lower()
    if suffix not in IMAGE_SUFFIXES | VIDEO_SUFFIXES:
        suffix = ".bin"
    path = (out_dir / f"{stem}-{index}{suffix}").resolve()
    if path.parent != out_dir:
        raise APIMartError(f"Refusing to write outside {out_dir}")
    tmp = path.with_name(path.name + ".part")
    try:
        with _DOWNLOAD_OPENER.open(url, timeout=300) as resp, open(tmp, "wb") as fh:
            shutil.copyfileobj(resp, fh, 1024 * 1024)
        tmp.replace(path)
    except (urllib.error.URLError, OSError) as err:
        tmp.unlink(missing_ok=True)
        raise APIMartError(
            f"Download failed for task {stem}: {err}. The result is still on the server for a while; "
            f"retry with get_task('{stem}')"
        ) from None
    return path
