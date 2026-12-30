"""Loopback Security Middleware: anti-DNS-Rebinding, anti-CSRF, body cap & hardened HTTP headers."""
from __future__ import annotations

import ipaddress
import os
import urllib.parse

from starlette.middleware.base import BaseHTTPMiddleware
from starlette.requests import Request
from starlette.responses import JSONResponse, Response

_ALLOWED_HOSTS = frozenset({"127.0.0.1", "localhost", "::1"})
_MUTATING_METHODS = frozenset({"POST", "PUT", "PATCH", "DELETE"})
_SENSITIVE_READ_PATHS = frozenset({"/api/backup/export"})
_MAX_IMPORT_BYTES = 20 * 1024 * 1024
_MAX_API_BODY_BYTES = 2 * 1024 * 1024
_CSP = (
    "default-src 'self'; "
    "script-src 'self' 'unsafe-eval'; "
    "style-src 'self' 'unsafe-inline'; "
    "img-src 'self' data: blob:; "
    "font-src 'self' data:; "
    "connect-src 'self'; "
    "frame-ancestors 'none'; "
    "base-uri 'self'"
)


def _extract_hostname(raw_host: str) -> str:
    h = (raw_host or "").strip().lower()
    if not h:
        return ""
    if h.startswith("["):
        end = h.find("]")
        return h[1:end] if end > 0 else ""
    if ":" in h:
        return h.rsplit(":", 1)[0]
    return h


def is_loopback_host(raw_host: str) -> bool:
    host = _extract_hostname(raw_host)
    if not host:
        return False
    if host in _ALLOWED_HOSTS:
        return True
    if host == "testserver" and os.environ.get("PYTEST_CURRENT_TEST"):
        return True
    try:
        return ipaddress.ip_address(host).is_loopback
    except ValueError:
        return False


def is_loopback_origin(raw_origin: str) -> bool:
    origin = (raw_origin or "").strip()
    if not origin:
        return True
    try:
        parsed = urllib.parse.urlparse(origin)
    except ValueError:
        return False
    if parsed.scheme.lower() not in {"http", "https"} or not parsed.hostname:
        return False
    return is_loopback_host(parsed.hostname)


async def _enforce_body_limit(request: Request, max_bytes: int) -> bool:
    """Enforce actual streamed body cap (defeats Transfer-Encoding: chunked bypasses)."""
    cl = request.headers.get("content-length", "").strip()
    if cl.isdigit() and int(cl) > max_bytes:
        return False
    chunks: list[bytes] = []
    total = 0
    async for chunk in request.stream():
        total += len(chunk)
        if total > max_bytes:
            return False
        chunks.append(chunk)
    request._body = b"".join(chunks)
    return True


class LoopbackSecurityMiddleware(BaseHTTPMiddleware):
    """Defend local loopback API against DNS rebinding, cross-site CSRF, and clickjacking."""

    async def dispatch(self, request: Request, call_next) -> Response:
        host_hdr = request.headers.get("host", "").strip()
        if not host_hdr or not is_loopback_host(host_hdr):
            return JSONResponse(status_code=403, content={"detail": "Forbidden or missing Host header"})

        path = request.url.path
        method = request.method.upper()
        needs_csrf = path.startswith("/api/") and (
            method in _MUTATING_METHODS or path in _SENSITIVE_READ_PATHS
        )
        if needs_csrf:
            if request.headers.get("x-lumen-request", "").strip() != "1":
                return JSONResponse(
                    status_code=403,
                    content={"detail": "Missing required X-Lumen-Request header"},
                )
            origin = request.headers.get("origin", "")
            if origin and not is_loopback_origin(origin):
                return JSONResponse(status_code=403, content={"detail": "Forbidden cross-origin request"})
            sfs = request.headers.get("sec-fetch-site", "").strip().lower()
            if sfs and sfs not in {"same-origin", "none"}:
                return JSONResponse(status_code=403, content={"detail": "Forbidden cross-site request"})
            if method in _MUTATING_METHODS:
                limit = _MAX_IMPORT_BYTES if path == "/api/backup/import" else _MAX_API_BODY_BYTES
                if not await _enforce_body_limit(request, limit):
                    return JSONResponse(status_code=413, content={"detail": "请求体超过安全大小上限"})

        response = await call_next(request)
        response.headers.setdefault("X-Frame-Options", "DENY")
        response.headers.setdefault("X-Content-Type-Options", "nosniff")
        response.headers.setdefault("Referrer-Policy", "no-referrer")
        response.headers.setdefault("Content-Security-Policy", _CSP)
        if path.startswith("/api/"):
            response.headers["Cache-Control"] = "no-store"
        elif path.startswith("/static/") or path == "/":
            response.headers["Cache-Control"] = "no-cache"
        return response
