"""End-to-End Acceptance Tests for Lumen Universal 0-to-Publish Workflow Bridge."""
from __future__ import annotations

import hashlib
import json
from pathlib import Path
import re
import shutil
import subprocess
import sys

from fastapi.testclient import TestClient

ROOT = Path(__file__).resolve().parents[2]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from backend import config, db_core, main, workflow_routes  # noqa: E402


def _isolated_client(tmp_path: Path, monkeypatch) -> TestClient:
    db_file = tmp_path / "lumen_wf.sqlite3"
    monkeypatch.setattr(config, "DATA_DIR", tmp_path)
    monkeypatch.setattr(config, "DB_PATH", db_file)
    db_core._INITIALIZED_DBS.clear()
    return TestClient(main.app, headers={"X-Lumen-Request": "1"})


def test_tracks_ethics_sync_and_bootstrap_plan_cascade(tmp_path: Path, monkeypatch) -> None:
    client = _isolated_client(tmp_path, monkeypatch)
    r = client.get("/api/workflow/tracks")
    assert r.status_code == 200
    by_code = {it["code"]: it for it in r.json()["items"]}
    assert set(by_code) == {"A1", "A2", "B_ML", "B_SYS", "C_WET", "C_RCT", "C_OBS", "D_QUANT", "D_QUAL", "D_REVIEW", "E_THEORY"}
    assert by_code["B_ML"]["ethics"] == "public_deidentified_licensed"
    assert by_code["B_SYS"]["name"] == "算法与计算系统（理论/随机化/实测）"
    assert by_code["C_RCT"]["guideline"] == "CONSORT 2025 / SPIRIT 2025 / ICH E9(R1)"
    assert by_code["D_REVIEW"]["ethics"] == "exempt_certified"
    assert "涉人问卷/行为实验须 IRB" in by_code["D_QUANT"]["ethics_label"]
    for code, spec in by_code.items():
        assert spec["writing_card"].startswith("docs/writing_base/"), f"Missing writing_card for {code}"
        assert (ROOT / spec["writing_card"]).is_file(), f"Writing card missing on disk: {spec['writing_card']}"

    # Bootstrap quantitative A1 plan with BCP-47 tag zh-Hans-CN
    p1 = client.post("/api/workflow/bootstrap-plan", json={"title": "高分子光学测试", "track_code": "A1", "target_lang": "zh-Hans-CN", "due_at": "2027-06-01"})
    assert p1.status_code == 200
    tree1 = p1.json()["item"]
    assert len(tree1["milestones"]) == 4
    assert tree1["task_count"] == 8
    assert tree1["leaf_total"] == 12
    first_parent = tree1["milestones"][0]["tasks"][0]
    assert first_parent["category"] == "科研"
    all_subs = [s["title"] for ms in tree1["milestones"] for t in ms["tasks"] for s in t["subtasks"]]
    assert any("ledger.json" in s for s in all_subs)
    assert any("docs/writing_base/01_工科与物理实验写作风格卡.md" in s and "写前骨架" in s and "核心主张审计表" in s for s in all_subs)

    # Checking parent task in Home Todo cascades to its subtasks so Plan progress updates cleanly
    assert client.patch(f"/api/tasks/{first_parent['id']}", json={"status": "done"}).status_code == 200
    refreshed = client.get("/api/plans?status=active").json()["items"][0]
    assert refreshed["leaf_done"] == len(first_parent["subtasks"])
    assert refreshed["pct"] > 0

    # Unchecking one child cascades parent back to todo; cancelling last todo child flips parent back to done
    first_sub = first_parent["subtasks"][0]
    assert client.patch(f"/api/tasks/{first_sub['id']}", json={"status": "todo"}).status_code == 200
    parent_row = [t for t in client.get("/api/tasks").json()["items"] if t["id"] == first_parent["id"]][0]
    assert parent_row["status"] == "todo"
    assert client.patch(f"/api/tasks/{first_sub['id']}", json={"status": "cancelled"}).status_code == 200
    parent_row2 = [t for t in client.get("/api/tasks").json()["items"] if t["id"] == first_parent["id"]][0]
    assert parent_row2["status"] == "done"

    # Completing last child of a repeating parent spawns exactly ONE next occurrence (no duplicate on undo+recheck)
    rep_p = client.post("/api/tasks", json={"title": "每周组会", "due_at": "2026-12-30", "repeat_rule": "weekly"}).json()["item"]
    rep_c = client.post("/api/tasks", json={"title": "准备材料", "parent_id": rep_p["id"]}).json()["item"]
    done_c = client.patch(f"/api/tasks/{rep_c['id']}", json={"status": "done"}).json()
    assert done_c["spawned"] is not None and done_c["spawned"]["due_at"] == "2027-01-06"
    assert client.patch(f"/api/tasks/{rep_c['id']}", json={"status": "todo"}).status_code == 200
    recheck_c = client.patch(f"/api/tasks/{rep_c['id']}", json={"status": "done"}).json()
    assert recheck_c["spawned"] is None
    weekly_copies = [t for t in client.get("/api/tasks").json()["items"] if t["title"] == "每周组会"]
    assert len(weekly_copies) == 2

    # Cancelling the ONLY child (0 done) keeps parent as standalone todo leaf (does NOT falsely mark done)
    solo_p = client.post("/api/tasks", json={"title": "独立任务", "due_at": "2026-12-30", "repeat_rule": "weekly"}).json()["item"]
    solo_c = client.post("/api/tasks", json={"title": "取消掉的子项", "parent_id": solo_p["id"]}).json()["item"]
    cancel_c = client.patch(f"/api/tasks/{solo_c['id']}", json={"status": "cancelled"}).json()
    assert cancel_c["spawned"] is None
    solo_row = [t for t in client.get("/api/tasks").json()["items"] if t["id"] == solo_p["id"]][0]
    assert solo_row["status"] == "todo"

    # Non-quantitative E_THEORY plan uses audit_trail.md
    p2 = client.post("/api/workflow/bootstrap-plan", json={"title": "形式化证明理论", "track_code": "E_THEORY", "target_lang": "zh"})
    assert p2.status_code == 200
    assert any("audit_trail.md" in s["title"] for ms in p2.json()["item"]["milestones"] for t in ms["tasks"] for s in t["subtasks"])

    # Cancelling parent cascades cancelled to its non-cancelled children; reviving child revives parent (no orphan todo)
    par_cancel = client.post("/api/tasks", json={"title": "将取消的父任务"}).json()["item"]
    sub_cancel = client.post("/api/tasks", json={"title": "随父取消的子任务", "parent_id": par_cancel["id"]}).json()["item"]
    assert client.patch(f"/api/tasks/{par_cancel['id']}", json={"status": "cancelled"}).status_code == 200
    sub_row = [t for t in client.get("/api/tasks").json()["items"] if t["id"] == sub_cancel["id"]][0]
    assert sub_row["status"] == "cancelled"
    assert client.patch(f"/api/tasks/{sub_cancel['id']}", json={"status": "todo"}).status_code == 200
    par_revived = [t for t in client.get("/api/tasks").json()["items"] if t["id"] == par_cancel["id"]][0]
    assert par_revived["status"] == "todo"

    # Reject bad track or invalid/uppercase BCP-47 tag
    assert client.post("/api/workflow/bootstrap-plan", json={"title": "Bad", "track_code": "ZZ"}).status_code == 422
    assert client.post("/api/workflow/bootstrap-plan", json={"title": "Bad", "track_code": "A1", "target_lang": "EN"}).status_code == 422
    assert client.post("/api/workflow/bootstrap-plan", json={"title": "Bad", "track_code": "A1", "target_lang": "zh-Hans-CN-extra"}).status_code == 422


def test_export_citations_https_arxiv_scoping_and_preprints(tmp_path: Path, monkeypatch) -> None:
    client = _isolated_client(tmp_path, monkeypatch)
    client.post("/api/feed/articles", json={
        "title": "Formal Peer-Reviewed Polymer Study",
        "doi": "10.1038/s41586-020-2649-2",
        "venue": "Nature",
        "topic_name": "PaperA",
        "is_saved": True,
    })
    # arXiv article stored with http:// and no DOI (exact pattern from feed_routes._fetch_arxiv)
    client.post("/api/feed/articles", json={
        "title": "Recent arXiv Preprint",
        "url": "http://arxiv.org/abs/2501.00001",
        "topic_name": "PaperA",
        "is_saved": True,
    })
    client.post("/api/feed/articles", json={
        "title": "Zenodo Dataset Preprint",
        "doi": "10.5281/zenodo.1234567",
        "topic_name": "PaperB",
        "is_saved": True,
    })
    client.post("/api/feed/articles", json={"title": "Local Note No URL", "topic_name": "PaperA", "is_saved": True})

    res = client.get("/api/workflow/export-citations?topic=PaperA")
    assert res.status_code == 200
    data = res.json()
    assert data["summary"]["exported"] == 2
    assert data["summary"]["preprints_flagged"] == 1
    assert data["summary"]["skipped_without_credential"] == 1
    assert "allowed_credentials" in data["registry"]
    cites = data["registry"]["citations"]
    assert all(c["quote_checked"] is False for c in cites)
    arx = [c for c in cites if c["is_preprint"]][0]
    assert arx["credential_type"] == "official_url"
    assert arx["credential_value"].startswith("https://arxiv.org/")
    assert arx["role"] == "background_only"

    # exclude_preprints=true drops preprints cleanly
    res_no_pre = client.get("/api/workflow/export-citations?exclude_preprints=true")
    assert res_no_pre.json()["summary"]["exported"] == 1
    assert res_no_pre.json()["summary"]["preprints_flagged"] == 0

    # Direct check of URL-encoded & venue/source preprint detection + filter-before-500-cap regression
    assert workflow_routes._is_preprint("", "", "ar%58iv", "") is True
    assert workflow_routes._is_preprint("", "", "bioRxiv", "") is True
    assert workflow_routes._is_preprint("", "", "SSRN", "") is True
    assert workflow_routes._is_preprint("", "https://osf.io/abcde", "", "") is True
    assert workflow_routes._is_preprint("10.20944/preprints202501.0001.v1", "", "", "") is True
    with db_core._LOCK, db_core.connect() as conn:
        now = db_core.now_iso()
        conn.executemany(
            "INSERT INTO feed_articles(dedup_key, doi, title, topic_name, is_saved, discovered_at) VALUES(?, ?, ?, ?, 1, ?)",
            [(f"bulk:{i}", f"10.1000/bulk.{i}", f"Bulk Paper {i}", "Bulk", now) for i in range(505)],
        )
    res_old = client.get("/api/workflow/export-citations?topic=PaperA")
    assert res_old.json()["summary"]["exported"] == 2


def test_inspect_dir_single_pass_readonly_and_security_blocks(tmp_path: Path, monkeypatch) -> None:
    client = _isolated_client(tmp_path, monkeypatch)
    assert client.post("/api/workflow/inspect-dir", json={"path": str(tmp_path / "missing_dir")}).status_code == 400
    ssh_dir = tmp_path / ".ssh" / "keys"
    ssh_dir.mkdir(parents=True)
    assert client.post("/api/workflow/inspect-dir", json={"path": str(ssh_dir)}).status_code == 400

    sdir = workflow_routes._find_gate_scripts_dir()
    if sdir is not None and (sdir / "universal_paper_init.py").is_file():
        paper_dir = tmp_path / "demo_paper"
        subprocess.run(
            [sys.executable, "-O", "-B", str(sdir / "universal_paper_init.py"), "init", "--dir", str(paper_dir), "--track", "A1", "--title", "Demo Study", "--lang", "zh", "--target-lang", "en"],
            stdin=subprocess.DEVNULL, capture_output=True, text=True, check=True,
            creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
        )
        def _snap(root: Path) -> list[tuple[str, str]]:
            return sorted(
                (p.relative_to(root).as_posix(), hashlib.sha256(p.read_bytes()).hexdigest())
                for p in root.rglob("*") if p.is_file()
            )
        before_snap = _snap(paper_dir)
        insp = client.post("/api/workflow/inspect-dir", json={"path": str(paper_dir)})
        assert insp.status_code == 200
        body = insp.json()
        assert body["detected"]["initialized"] is True
        assert body["detected"]["track"] == "A1"
        assert body["all_passed"] is False
        assert len(body["stages"]) == 5
        assert body["stages"][0]["passed"] is False
        assert len(body["stages"][0]["violations"]) >= 5
        assert before_snap == _snap(paper_dir)


def test_workflow_frontend_assets_zero_domain_leak(tmp_path: Path, monkeypatch) -> None:
    client = _isolated_client(tmp_path, monkeypatch)
    forbidden = ("PA12", "MatchID", "ISO 16842", "Abaqus", "VFM", "IJIE", "mechanics-studio-v4", "00_工作台")
    for url in (
        "/static/views/WorkflowView.js",
        "/static/components/WorkflowGateInspector.js",
        "/static/lib/workflow_roadmap.js",
        "/static/lib/workflow_tracks.js",
        "/static/lib/writing_base_map.js",
        "/static/views/CollectionsView.js",
    ):
        r = client.get(url)
        assert r.status_code == 200
        for bad in forbidden:
            assert bad not in r.text, f"Forbidden domain token {bad!r} leaked in {url}"


def test_writing_base_closure_and_zero_conflict_regression(tmp_path: Path, monkeypatch) -> None:
    client = _isolated_client(tmp_path, monkeypatch)
    wb_js = client.get("/static/lib/writing_base_map.js").text
    tracks_js = client.get("/static/lib/workflow_tracks.js").text
    roadmap_js = client.get("/static/lib/workflow_roadmap.js").text
    view_js = client.get("/static/views/WorkflowView.js").text

    expected_codes = ("A1", "A2", "B_ML", "B_SYS", "C_WET", "C_RCT", "C_OBS", "D_QUANT", "D_QUAL", "D_REVIEW", "E_THEORY")
    for code in expected_codes:
        assert f"{code}:" in wb_js, f"{code} missing in writing_base_map.js"
    for rel in (
        "docs/writing_base/00_通用全环节专家写作底座.md",
        "docs/writing_base/01_工科与物理实验写作风格卡.md",
        "docs/writing_base/02_化学合成与表征写作风格卡.md",
        "docs/writing_base/03_AI与计算系统写作风格卡.md",
        "docs/writing_base/04_生医与临床研究写作风格卡.md",
        "docs/writing_base/05_社科经管与系统综述写作风格卡.md",
        "docs/writing_base/06_纯理论与人文历史写作风格卡.md",
        "docs/writing_base/99_单刊蒸馏插件模板.md",
    ):
        assert Path(rel).name in wb_js
        assert (ROOT / rel).is_file(), f"Missing writing base doc: {rel}"
    assert "docs/writing_base/journals/<slug>__<article_type>.md" in wb_js
    assert "核心主张审计表" in roadmap_js and "[待补]" in roadmap_js
    assert "selectedSubtrack" in view_js and "复制本赛道写前骨架提示词" in view_js

    # Zero-conflict checks against old outdated track wording
    assert "跑 3–5 个随机种子" not in tracks_js
    assert "确定性算法与系统工程" not in tracks_js
    assert "回顾性公共数据库" not in tracks_js
    assert "独立统计单元" in tracks_js and "测试总体不确定性" in tracks_js
    assert "算法与计算系统（理论/随机化/实测）" in tracks_js
    assert "观察性研究与临床预测模型（描述/关联/因果/TRIPOD+AI）" in tracks_js
    assert "按认识论范式选用匹配质量标准" in tracks_js

    # Zero CONSORT 2010 regression across backend / frontend / docs
    consort_re = re.compile(r"CONSORT\s*2010", re.IGNORECASE)
    for folder in ("backend", "frontend", "docs"):
        for fp in (ROOT / folder).rglob("*"):
            if not fp.is_file() or "vendor" in fp.parts or fp.suffix not in {".py", ".js", ".html", ".htm", ".css", ".md"}:
                continue
            assert not consort_re.search(fp.read_text(encoding="utf-8")), f"Stale CONSORT 2010 in {fp}"

    # Verify ESM module runtime mapping via node when available
    if shutil.which("node"):
        map_url = (ROOT / "frontend" / "lib" / "writing_base_map.js").as_uri()
        script = (
            f"import {{ SUBTRACK_WRITING_MAP, resolveWritingBase, buildPreWriteSkeletonPrompt }} from '{map_url}';"
            "const codes = Object.keys(SUBTRACK_WRITING_MAP);"
            "const out = codes.map(c => { const wb = resolveWritingBase(SUBTRACK_WRITING_MAP[c].group, c);"
            "return { code: c, cardPath: wb.cardPath, promptOk: buildPreWriteSkeletonPrompt('测试课题', wb.group, c).includes('[待补') }; });"
            "console.log(JSON.stringify(out));"
        )
        proc = subprocess.run(
            ["node", "--input-type=module", "-e", script],
            stdin=subprocess.DEVNULL, capture_output=True, text=True, encoding="utf-8", check=True,
            creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
        )
        rows = json.loads(proc.stdout.strip())
        assert {r["code"] for r in rows} == set(expected_codes)
        assert all(r["promptOk"] and r["cardPath"].startswith("docs/writing_base/") for r in rows)
