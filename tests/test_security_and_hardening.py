"""Comprehensive Security, SSRF, Symlink, Backup Rollback & Cross-Platform Tests for Lumen."""
from __future__ import annotations

import io
import os
from pathlib import Path
import sys
import urllib.error
import urllib.request

from fastapi.testclient import TestClient
import pytest

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from backend import config, db_core, feed_routes, main, search_routes  # noqa: E402


def _client(tmp_path: Path, monkeypatch, with_csrf: bool = True) -> TestClient:
    monkeypatch.setattr(config, "DATA_DIR", tmp_path)
    monkeypatch.setattr(config, "DB_PATH", tmp_path / "sec_test.sqlite3")
    db_core._INITIALIZED_DBS.clear()
    headers = {"X-Lumen-Request": "1"} if with_csrf else {}
    return TestClient(main.app, headers=headers)


# --- 1. Loopback Security Middleware (DNS Rebinding / CSRF / Headers) ---

def test_dns_rebinding_host_rejected(tmp_path: Path, monkeypatch) -> None:
    c = _client(tmp_path, monkeypatch, with_csrf=True)
    r = c.get("/api/health", headers={"Host": "evil.attacker.com:8766"})
    assert r.status_code == 403
    assert "Host" in r.json()["detail"]


def test_csrf_missing_header_blocked_on_mutations_and_export(tmp_path: Path, monkeypatch) -> None:
    c = _client(tmp_path, monkeypatch, with_csrf=False)
    assert c.post("/api/tasks", json={"title": "csrf test"}).status_code == 403
    assert c.patch("/api/tasks/1", json={"status": "done"}).status_code == 403
    assert c.delete("/api/tasks/1").status_code == 403
    assert c.get("/api/backup/export").status_code == 403
    # Non-sensitive health read remains reachable
    assert c.get("/api/health").status_code == 200


def test_csrf_foreign_origin_and_cross_site_blocked(tmp_path: Path, monkeypatch) -> None:
    c = _client(tmp_path, monkeypatch, with_csrf=True)
    r1 = c.post("/api/tasks", json={"title": "bad origin"}, headers={"Origin": "https://evil.example"})
    assert r1.status_code == 403
    r2 = c.post("/api/tasks", json={"title": "bad sfs"}, headers={"Sec-Fetch-Site": "cross-site"})
    assert r2.status_code == 403
    # Loopback same-origin succeeds
    r3 = c.post(
        "/api/tasks",
        json={"title": "legit local"},
        headers={"Origin": "http://127.0.0.1:8766", "Sec-Fetch-Site": "same-origin"},
    )
    assert r3.status_code == 200


def test_security_response_headers_present(tmp_path: Path, monkeypatch) -> None:
    c = _client(tmp_path, monkeypatch, with_csrf=True)
    r = c.get("/api/health")
    assert r.headers.get("x-frame-options") == "DENY"
    assert r.headers.get("x-content-type-options") == "nosniff"
    assert r.headers.get("referrer-policy") == "no-referrer"
    assert "frame-ancestors 'none'" in (r.headers.get("content-security-policy") or "")
    assert r.headers.get("cache-control") == "no-store"


def test_backup_import_oversized_content_length_413(tmp_path: Path, monkeypatch) -> None:
    c = _client(tmp_path, monkeypatch, with_csrf=True)
    r = c.post(
        "/api/backup/import",
        content="{}",
        headers={"Content-Type": "application/json", "Content-Length": str(25 * 1024 * 1024)},
    )
    assert r.status_code == 413


# --- 2. SSRF, XML DTD & Upstream Feed Hardening ---

def test_safe_http_url_blocks_loopback_private_and_schemes() -> None:
    assert feed_routes._safe_http_url("https://doi.org/10.1000/xyz") == "https://doi.org/10.1000/xyz"
    for bad in (
        "javascript:alert(1)",
        "file:///etc/passwd",
        "http://127.0.0.1:8766/api/backup/export",
        "http://localhost:8766/",
        "http://169.254.169.254/latest/meta-data/",
        "http://10.0.0.1/admin",
        "http://192.168.1.1/",
        "http://[::1]:8766/",
    ):
        assert feed_routes._safe_http_url(bad) == "", f"Should block {bad}"


def test_feed_fetcher_blocks_oversized_and_xml_dtd(monkeypatch) -> None:
    class _FakeResp:
        def __init__(self, payload: bytes):
            self._bio = io.BytesIO(payload)
        def read(self, n: int = -1) -> bytes:
            return self._bio.read(n)
        def __enter__(self):
            return self
        def __exit__(self, *args):
            return False

    # Oversized (>2 MiB) rejected
    monkeypatch.setattr(feed_routes._SAFE_OPENER, "open", lambda req, timeout=10: _FakeResp(b"x" * (2 * 1024 * 1024 + 5)))
    with pytest.raises(ValueError, match="safety limit"):
        feed_routes._fetch_openalex("mechanics")

    # XML DTD / ENTITY rejected
    dtd_xml = b'<?xml version="1.0"?><!DOCTYPE foo [<!ENTITY xxe "boom">]><feed></feed>'
    monkeypatch.setattr(feed_routes._SAFE_OPENER, "open", lambda req, timeout=10: _FakeResp(dtd_xml))
    with pytest.raises(ValueError, match="DTD"):
        feed_routes._fetch_arxiv("mechanics")


def test_feed_refresh_sanitizes_upstream_errors(tmp_path: Path, monkeypatch) -> None:
    c = _client(tmp_path, monkeypatch, with_csrf=True)
    assert c.post("/api/feed/topics", json={"name": "AI", "keywords": "agent verification"}).status_code == 200
    monkeypatch.setattr(
        feed_routes._SAFE_OPENER,
        "open",
        lambda req, timeout=10: (_ for _ in ()).throw(urllib.error.URLError("internal-proxy-secret:9999")),
    )
    r = c.post("/api/feed/refresh")
    assert r.status_code == 200
    errs = r.json()["errors"]
    assert len(errs) == 2
    assert all("internal-proxy-secret" not in e for e in errs)


# --- 3. Path Traversal, Sensitive Dirs & Symlink Isolation ---

def test_mounts_reject_relative_sensitive_and_os_root(tmp_path: Path, monkeypatch) -> None:
    c = _client(tmp_path, monkeypatch, with_csrf=True)
    assert c.post("/api/mounts", json={"label": "rel", "path": "./relative_dir"}).status_code == 400
    ssh_dir = tmp_path / ".ssh"
    ssh_dir.mkdir()
    assert c.post("/api/mounts", json={"label": "ssh", "path": str(ssh_dir)}).status_code == 400
    root_anchor = Path(tmp_path.anchor or "/")
    assert c.post("/api/mounts", json={"label": "root", "path": str(root_anchor)}).status_code == 400


def test_mounts_delete_and_open_cross_platform(tmp_path: Path, monkeypatch) -> None:
    c = _client(tmp_path, monkeypatch, with_csrf=True)
    ok_dir = tmp_path / "papers_ok"
    ok_dir.mkdir()
    res = c.post("/api/mounts", json={"label": "Papers", "path": str(ok_dir)})
    assert res.status_code == 200
    mid = res.json()["item"]["id"]
    assert c.post(f"/api/mounts/{mid}/open").status_code == 200
    assert c.delete(f"/api/mounts/{mid}").status_code == 200
    assert c.delete(f"/api/mounts/{mid}").status_code == 404


def test_has_symlink_component_rejects_relative_and_real_link(tmp_path: Path) -> None:
    import subprocess
    assert config.has_symlink_component(Path("relative/sub"), tmp_path) is True
    real_dir = tmp_path / "real_target"
    real_dir.mkdir()
    link_dir = tmp_path / "sym_link"
    created = False
    try:
        os.symlink(real_dir, link_dir, target_is_directory=True)
        created = True
    except OSError:
        if sys.platform == "win32":
            rc = subprocess.call(
                ["cmd", "/c", "mklink", "/J", str(link_dir), str(real_dir)],
                stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
            )
            created = (rc == 0)
    assert created, "Failed to create symlink or Windows directory junction"
    assert search_routes._is_safe_mount_root(link_dir) is False


# --- 4. Backup / Restore Validation & Atomic Rollback ---

def test_backup_restore_rejects_bad_schema_enum_and_rolls_back_on_fk_error(tmp_path: Path, monkeypatch) -> None:
    c = _client(tmp_path, monkeypatch, with_csrf=True)
    t_orig = c.post("/api/tasks", json={"title": "Keep Me Safe"}).json()["item"]
    exported = c.get("/api/backup/export").json()
    assert exported["schema_version"] == 2

    # Unsupported schema_version rejected
    bad_schema = {**exported, "schema_version": 9}
    assert c.post("/api/backup/import", json=bad_schema).status_code == 422

    # Invalid enum rejected without touching existing task
    bad_enum = {
        "schema_version": 2,
        "data": {**exported["data"], "tasks": [{**t_orig, "status": "hacked_status"}]},
    }
    assert c.post("/api/backup/import", json=bad_enum).status_code == 400
    tasks_after = c.get("/api/tasks").json()["items"]
    assert len(tasks_after) == 1 and tasks_after[0]["title"] == "Keep Me Safe"

    # Foreign-key violation rolls back cleanly, preserving existing row
    bad_fk = {
        "schema_version": 2,
        "data": {**exported["data"], "tasks": [{**t_orig, "plan_id": 999999}]},
    }
    assert c.post("/api/backup/import", json=bad_fk).status_code == 400
    tasks_after_fk = c.get("/api/tasks").json()["items"]
    assert len(tasks_after_fk) == 1 and tasks_after_fk[0]["title"] == "Keep Me Safe"


def test_backup_restore_rejects_oversized_field(tmp_path: Path, monkeypatch) -> None:
    c = _client(tmp_path, monkeypatch, with_csrf=True)
    t_orig = c.post("/api/tasks", json={"title": "Normal"}).json()["item"]
    exported = c.get("/api/backup/export").json()
    huge = {
        "schema_version": 2,
        "data": {**exported["data"], "tasks": [{**t_orig, "note": "A" * 70000}]},
    }
    assert c.post("/api/backup/import", json=huge).status_code == 400


def test_backup_restore_roundtrips_cancelled_task_and_done_plan(tmp_path: Path, monkeypatch) -> None:
    c = _client(tmp_path, monkeypatch, with_csrf=True)
    plan = c.post("/api/plans", json={"title": "Completed Study"}).json()["item"]
    assert c.patch(f"/api/plans/{plan['id']}", json={"status": "done"}).status_code == 200
    task = c.post("/api/tasks", json={"title": "Dropped Idea", "plan_id": plan["id"]}).json()["item"]
    assert c.patch(f"/api/tasks/{task['id']}", json={"status": "cancelled"}).status_code == 200
    exported = c.get("/api/backup/export").json()
    restored = c.post("/api/backup/import", json={"schema_version": exported["schema_version"], "data": exported["data"]})
    assert restored.status_code == 200
    assert restored.json()["restored"]["plans"] == 1
    assert restored.json()["restored"]["tasks"] == 1


def test_host_missing_and_testserver_gated_by_pytest_env(monkeypatch) -> None:
    from backend import security
    assert security.is_loopback_host("") is False
    assert security.is_loopback_host("127.0.0.1:8766") is True
    assert security.is_loopback_host("[::1]:8766") is True
    monkeypatch.delenv("PYTEST_CURRENT_TEST", raising=False)
    assert security.is_loopback_host("testserver") is False


def test_chunked_body_limit_blocks_without_content_length(tmp_path: Path, monkeypatch) -> None:
    import asyncio
    from backend import security

    class _FakeChunkedReq:
        headers = {}
        _body = b""
        async def stream(self):
            yield b"a" * 64
            yield b"b" * 64

    assert asyncio.run(security._enforce_body_limit(_FakeChunkedReq(), 100)) is False
    assert asyncio.run(security._enforce_body_limit(_FakeChunkedReq(), 200)) is True


def test_url_sanitizer_blocks_alt_ipv4_cgnat_and_utf16_dtd(monkeypatch) -> None:
    for bad in (
        "http://2130706433:8766/",
        "http://0x7f000001:8766/",
        "http://127.1:8766/",
        "http://100.64.0.1/",
        "http://[::ffff:100.64.0.1]/",
        "http://[::ffff:127.0.0.1]:8766/",
    ):
        assert feed_routes._safe_http_url(bad) == "", f"Should block {bad}"
    utf16_dtd = '<?xml version="1.0"?><!DOCTYPE foo><feed/>'.encode("utf-16")
    class _FakeResp:
        def read(self, n: int = -1) -> bytes: return utf16_dtd
        def __enter__(self): return self
        def __exit__(self, *args): return False
    monkeypatch.setattr(feed_routes._SAFE_OPENER, "open", lambda req, timeout=10: _FakeResp())
    with pytest.raises(ValueError, match="DTD"):
        feed_routes._fetch_arxiv("test")


def test_os_sensitive_paths_ipv6_url_and_bundled_paper_gates(tmp_path: Path, monkeypatch) -> None:
    import os
    import run_hub
    from backend import workflow_routes
    sensitive_target = Path(r"C:\Program Files (x86)") if os.name == "nt" else Path("/etc")
    assert config.is_sensitive_or_os_root(sensitive_target) is True
    assert run_hub._format_url("::1", 8766) == "http://[::1]:8766/"
    monkeypatch.delenv("LUMEN_GATE_SCRIPTS_DIR", raising=False)
    sdir = workflow_routes._find_gate_scripts_dir()
    assert sdir is not None and (sdir / "universal_gate_check.py").is_file()
    assert sdir == (config.HUB_ROOT / "scripts" / "paper_gates").resolve()
    c = _client(tmp_path, monkeypatch, with_csrf=True)
    tr = c.get("/api/workflow/tracks").json()
    assert tr["engine_ready"] is True and "\\" not in tr["init_script"]
    # General mutating endpoints enforce 2 MiB body cap
    r_big = c.post("/api/tasks", content="x" * (2 * 1024 * 1024 + 16), headers={"Content-Type": "application/json"})
    assert r_big.status_code == 413
