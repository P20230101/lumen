"""End-to-End Acceptance Suite for Lumen v1.0.0 (Long-Term Data Safety & Daily Workflows)."""
from __future__ import annotations

from pathlib import Path
import sys

from fastapi.testclient import TestClient

ROOT = Path(__file__).resolve().parents[2]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from backend import config, db_core, main  # noqa: E402


def _isolated_client(tmp_path: Path, monkeypatch) -> TestClient:
    db_file = tmp_path / "lumen_e2e.sqlite3"
    monkeypatch.setattr(config, "DATA_DIR", tmp_path)
    monkeypatch.setattr(config, "DB_PATH", db_file)
    db_core._INITIALIZED_DBS.clear()
    return TestClient(main.app, headers={"X-Lumen-Request": "1"})


def test_task_edit_and_repeating_auto_spawn(tmp_path: Path, monkeypatch) -> None:
    client = _isolated_client(tmp_path, monkeypatch)
    r = client.post("/api/tasks", json={"title": "每周组会整理", "category": "科研", "priority": "high", "due_at": "2026-12-29", "repeat_rule": "weekly"})
    assert r.status_code == 200
    tid = r.json()["item"]["id"]

    # Edit title, note, reminder, repeat
    r = client.patch(f"/api/tasks/{tid}", json={"title": "每周组会纪要", "note": "汇总实验进展", "remind_at": "2026-12-29 09:00", "repeat_rule": "weekly"})
    assert r.status_code == 200
    assert r.json()["item"]["title"] == "每周组会纪要"
    assert r.json()["item"]["note"] == "汇总实验进展"

    # Complete repeating task -> spawns next week's occurrence & clears repeat_rule on completed copy
    done = client.patch(f"/api/tasks/{tid}", json={"status": "done"})
    assert done.status_code == 200
    spawned = done.json()["spawned"]
    assert spawned is not None
    assert spawned["status"] == "todo"
    assert spawned["due_at"] == "2027-01-05"
    assert spawned["remind_at"] == "2027-01-05 09:00"
    assert spawned["repeat_rule"] == "weekly"

    # Undo & re-check original must NOT spawn a duplicate copy
    client.patch(f"/api/tasks/{tid}", json={"status": "todo"})
    recheck = client.patch(f"/api/tasks/{tid}", json={"status": "done"})
    assert recheck.status_code == 200 and recheck.json()["spawned"] is None

    # Date overflow boundary (9999-12-31) must not crash with HTTP 500
    edge = client.post("/api/tasks", json={"title": "边界日期", "due_at": "9999-12-31", "repeat_rule": "daily"}).json()["item"]
    edge_done = client.patch(f"/api/tasks/{edge['id']}", json={"status": "done"})
    assert edge_done.status_code == 200

    # Whitespace-only titles must be rejected
    assert client.post("/api/tasks", json={"title": "   "}).status_code == 422


def test_plan_edit_pause_milestone_rename_and_leaf_progress(tmp_path: Path, monkeypatch) -> None:
    client = _isolated_client(tmp_path, monkeypatch)
    p = client.post("/api/plans", json={"title": "年度论文", "description": "初稿", "due_at": "2027-03-01"}).json()["item"]
    pid = p["id"]
    ms_id = p["milestones"][0]["id"]

    # Edit plan & pause/resume
    assert client.patch(f"/api/plans/{pid}", json={"title": "年度顶刊论文", "status": "paused"}).json()["item"]["status"] == "paused"
    assert client.patch(f"/api/plans/{pid}", json={"status": "active"}).json()["item"]["status"] == "active"

    # Rename milestone
    ms = client.patch(f"/api/plans/milestones/{ms_id}", json={"title": "实验与数据冻结"}).json()["item"]
    assert ms["title"] == "实验与数据冻结"

    # Parent + 2 subtasks -> leaf progress 50% when 1 done
    parent = client.post("/api/tasks", json={"title": "数据核验", "plan_id": pid, "milestone_id": ms_id}).json()["item"]
    s1 = client.post("/api/tasks", json={"title": "核验A", "parent_id": parent["id"]}).json()["item"]
    client.post("/api/tasks", json={"title": "核验B", "parent_id": parent["id"]})
    client.patch(f"/api/tasks/{s1['id']}", json={"status": "done"})

    listed = client.get("/api/plans?status=active").json()["items"]
    assert listed[0]["pct"] == 50
    assert listed[0]["next_step"]["title"] == "核验B"


def test_literature_notes_anchor_xss_and_delete(tmp_path: Path, monkeypatch) -> None:
    client = _isolated_client(tmp_path, monkeypatch)
    art = client.post("/api/feed/articles", json={
        "title": "A Rigorous Study of Glass Interfaces",
        "doi": "10.1000/lumen.2026.01",
        "url": "javascript:alert(1)",
        "is_saved": True,
    }).json()["item"]
    aid = art["id"]
    assert art["url"] == ""  # XSS protocol stripped

    # Save reading note & anchor
    patched = client.patch(f"/api/feed/articles/{aid}", json={"note": "核心公式 Eq.4 值得复现", "is_read": True}).json()["item"]
    assert patched["note"] == "核心公式 Eq.4 值得复现"
    assert client.post("/api/feed/anchor", json={"article_id": aid}).json()["last_seen_id"] == aid

    # Delete article cleanly
    assert client.delete(f"/api/feed/articles/{aid}").status_code == 200
    assert client.get("/api/feed/articles?only_saved=true").json()["items"] == []


def test_backup_export_import_lossless_and_safety_snapshot(tmp_path: Path, monkeypatch) -> None:
    client = _isolated_client(tmp_path, monkeypatch)
    t = client.post("/api/tasks", json={"title": "长期保存的重要待办", "category": "科研", "repeat_rule": "daily"}).json()["item"]
    client.post("/api/feed/articles", json={"title": "Saved Paper For Migration", "is_saved": True})
    client.post("/api/prefs", json={"atmosphere": "nebula", "theme_mode": "dark"})

    exported = client.get("/api/backup/export").json()
    assert exported["schema_version"] == 2
    assert len(exported["data"]["tasks"]) == 1

    # Mutate live DB (delete task)
    client.delete(f"/api/tasks/{t['id']}")
    assert client.get("/api/tasks").json()["items"] == []

    # Reject empty/partial data: {} so existing DB cannot be silently wiped
    assert client.post("/api/backup/import", json={"schema_version": 2, "data": {}}).status_code == 400
    assert len(client.get("/api/tasks").json()["items"]) == 0

    # Reject unknown table & malformed non-scalar / missing NOT NULL rows cleanly with HTTP 400
    assert client.post("/api/backup/import", json={"schema_version": 2, "data": {"evil_table": []}}).status_code == 400
    bad_rows = {k: [] for k in exported["data"]}
    bad_rows["tasks"] = [{"title": ["bad_list"]}]
    assert client.post("/api/backup/import", json={"schema_version": 2, "data": bad_rows}).status_code == 400
    bad_null = {k: [] for k in exported["data"]}
    bad_null["tasks"] = [{"title": "missing_created_at"}]
    assert client.post("/api/backup/import", json={"schema_version": 2, "data": bad_null}).status_code == 400

    # Inject XSS URL into backup payload -> must be sanitized on restore & search
    import sqlite3
    tampered = {k: [dict(r) for r in v] for k, v in exported["data"].items()}
    tampered["feed_articles"][0]["url"] = "javascript:alert(1)"

    # Hold a WAL read transaction while inserting a new row, then restore -> safety snapshot MUST contain WAL row!
    reader = sqlite3.connect(str(tmp_path / "lumen_e2e.sqlite3"))
    reader.execute("BEGIN")
    reader.execute("SELECT COUNT(*) FROM tasks").fetchone()
    client.post("/api/tasks", json={"title": "In WAL Only"})
    try:
        restored = client.post("/api/backup/import", json={"schema_version": 2, "data": tampered})
    finally:
        reader.close()
    assert restored.status_code == 200
    assert restored.json()["restored"]["tasks"] == 1
    snap_path = tmp_path / "backups" / restored.json()["safety_snapshot"]
    assert snap_path.is_file()
    sc = sqlite3.connect(str(snap_path))
    snap_titles = [r[0] for r in sc.execute("SELECT title FROM tasks").fetchall()]
    sc.close()
    assert "In WAL Only" in snap_titles

    # Verify recovered records, prefs & XSS stripped everywhere
    assert client.get("/api/tasks").json()["items"][0]["title"] == "长期保存的重要待办"
    assert client.get("/api/prefs").json()["prefs"]["atmosphere"] == "nebula"
    assert client.get("/api/search?q=Saved").json()["articles"][0]["url"] == ""
    stats = client.get("/api/backup/stats").json()
    assert stats["counts"]["saved_articles"] == 1
    assert stats["safety_snapshots"] >= 1
