"""Isolated end-to-end tests for Research Hub Studio v1.0.0 (zero production DB pollution)."""
from __future__ import annotations

from pathlib import Path
import pytest
from fastapi.testclient import TestClient

from backend import config, db_core, main


@pytest.fixture
def hub_client(tmp_path: Path, monkeypatch: pytest.MonkeyPatch):
    db_file = tmp_path / "test_hub.sqlite3"
    monkeypatch.setattr(config, "DB_PATH", db_file)
    db_core._INITIALIZED_DBS.clear()
    return TestClient(main.app, headers={"X-Lumen-Request": "1"}), tmp_path


def test_health_no_cdn_docs_and_prefs(hub_client) -> None:
    client, _ = hub_client
    h = client.get("/api/health")
    assert h.status_code == 200 and h.json()["app"] == "research-hub-studio"
    assert client.get("/docs").status_code == 404

    p0 = client.get("/api/prefs").json()
    assert len(p0["presets"]) == 6
    assert all("dot_grad" in pr and "light_angle" in pr for pr in p0["presets"])
    p1 = client.post("/api/prefs", json={
        "theme_mode": "dark", "atmosphere": "custom", "atmosphere_enabled": True,
        "light_mode": "aurora", "atm_hue": 245, "atm_span": 30, "atm_sat": 62,
        "atm_alpha": 48, "light_angle": 180, "mini_effect": "blur",
    }).json()
    assert p1["prefs"]["theme_mode"] == "dark" and p1["prefs"]["light_mode"] == "aurora"
    assert p1["prefs"]["light_angle"] == 180 and p1["prefs"]["mini_effect"] == "blur"


def test_tasks_calendar_and_plan_leaf_progress(hub_client) -> None:
    client, _ = hub_client
    plan = client.post("/api/plans", json={"title": "通用研究计划 A", "due_at": "2027-02-01"}).json()["item"]
    pid = plan["id"]
    ms_id = plan["milestones"][0]["id"]

    t1 = client.post("/api/tasks", json={"title": "阶段主任务 1", "plan_id": pid, "milestone_id": ms_id, "priority": "high", "due_at": "2027-01-10"}).json()["item"]
    s1 = client.post("/api/tasks", json={"title": "子任务 1-A", "parent_id": t1["id"]}).json()["item"]
    s2 = client.post("/api/tasks", json={"title": "子任务 1-B", "parent_id": t1["id"]}).json()["item"]

    # Complete 1 of 2 leaf subtasks -> 50%, next_step is s2
    client.patch(f"/api/tasks/{s1['id']}", json={"status": "done"})
    plans = client.get("/api/plans?status=active").json()["items"]
    assert plans[0]["pct"] == 50
    assert plans[0]["next_step"]["id"] == s2["id"]

    # Invalid foreign keys must return 400 instead of 500
    assert client.post("/api/tasks", json={"title": "坏计划任务", "plan_id": 99999}).status_code == 400
    assert client.post("/api/tasks", json={"title": "坏里程碑任务", "milestone_id": 99999}).status_code == 400

    # Overdue + unscheduled + scheduled calendar buckets
    client.post("/api/tasks", json={"title": "逾期任务", "due_at": "2020-01-01", "priority": "urgent"})
    client.post("/api/tasks", json={"title": "待安排任务"})
    cal = client.get("/api/calendar").json()
    assert cal["counts"]["overdue"] >= 1
    assert cal["counts"]["scheduled"] >= 1
    assert cal["counts"]["unscheduled"] >= 1

    dash = client.get("/api/dashboard/today").json()
    assert dash["kpi"]["plan_pct"] == 50
    assert dash["kpi"]["overdue_count"] >= 1
    assert "all_tasks" in dash and "done_count" in dash["kpi"] and "saved_feed" in dash["kpi"]


def test_feed_dedup_anchor_and_readonly_mounts_search(hub_client) -> None:
    client, tmp_path = hub_client
    a1 = client.post("/api/feed/articles", json={"title": "Paper Alpha", "doi": "10.1000/Alpha.1", "authors": "Lin", "url": "javascript:alert(1)", "is_saved": True}).json()["item"]
    assert a1["url"] == ""
    a_bad = client.post("/api/feed/articles", json={"title": "Malformed IPv6", "url": "http://[::1", "is_saved": False}).json()["item"]
    assert a_bad["url"] == ""
    # Duplicate DOI with uppercase/prefix must dedupe cleanly
    a2 = client.post("/api/feed/articles", json={"title": "Paper Alpha Dup", "doi": "https://doi.org/10.1000/alpha.1", "is_saved": True}).json()["item"]
    assert a1["id"] == a2["id"]

    client.post("/api/feed/anchor", json={"article_id": a1["id"]})
    lst = client.get("/api/feed/articles?only_saved=true&limit=500").json()
    assert lst["last_seen_id"] == a1["id"] and lst["saved_count"] == 1

    # Mount an external read-only project-kit folder and search it
    ext = tmp_path / "demo_ext_proj"
    ext.mkdir()
    (ext / "HANDOFF.md").write_text("# 交接\n- 状态：进行中测试\n", encoding="utf-8")
    (ext / "TASKS.md").write_text("- [x] 完成搭建\n- [ ] 写文档\n", encoding="utf-8")
    (ext / "notes_alpha.md").write_text("hello", encoding="utf-8")

    m = client.post("/api/mounts", json={"label": "外部示例项目", "path": str(ext), "kind": "project_kit"})
    assert m.status_code == 200
    mounts = client.get("/api/mounts").json()["items"]
    assert mounts[0]["pct"] == 50 and mounts[0]["open_tasks"] == 1

    sr = client.get("/api/search?q=alpha").json()
    assert len(sr["articles"]) == 1 and len(sr["files"]) == 1
