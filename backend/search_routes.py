"""Whitelisted Local File Fast Search & External project-kit Read-Only Bridge."""
from __future__ import annotations

import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
from typing import Any

from fastapi import APIRouter, HTTPException, Query
from pydantic import BaseModel, Field, field_validator

from . import config
from . import db_core as db
from . import feed_routes

router = APIRouter(prefix="/api", tags=["search_and_mounts"])
_MAX_SCAN_FILES = 600
_MAX_DEPTH = 4
_TODO_OPEN_RE = re.compile(r"^\s*-\s*\[\s*\]\s+(.+)$")
_TODO_DONE_RE = re.compile(r"^\s*-\s*\[[xX]\]\s+(.+)$")


class MountCreateReq(BaseModel):
    label: str = Field(..., min_length=1, max_length=80)
    path: str = Field(..., min_length=1, max_length=400)
    kind: str = Field(default="files", pattern="^(files|project_kit)$")

    @field_validator("label", "path")
    @classmethod
    def _non_blank(cls, v: str) -> str:
        s = v.strip()
        if not s:
            raise ValueError("字段不能为空白")
        return s


def _is_safe_mount_root(root: Path) -> bool:
    if not root.is_absolute() or not root.is_dir():
        return False
    stop = Path(root.anchor) if root.anchor else Path(root.root or "/")
    if config.has_symlink_component(root, stop):
        return False
    return not config.is_sensitive_or_os_root(root)


def _read_project_kit_summary(root: Path) -> dict[str, Any]:
    """Strictly read-only summary of any external project-kit directory (HANDOFF.md + TASKS.md)."""
    if not _is_safe_mount_root(root):
        return {"exists": False, "status_line": "目录不存在或已受限", "open_tasks": 0, "done_tasks": 0, "pct": 0, "next_steps": []}
    status_line, next_steps = "", []
    open_cnt, done_cnt = 0, 0
    handoff = root / "HANDOFF.md"
    if handoff.is_file() and not config.is_link_or_junction(handoff) and config.is_safe_subpath(handoff, root):
        for ln in handoff.read_text(encoding="utf-8", errors="ignore").splitlines()[:40]:
            s = ln.strip()
            if s.startswith("- 状态："):
                status_line = s.split("：", 1)[1].strip()[:120]
                break
            if s.startswith("- 状态:"):
                status_line = s.split(":", 1)[1].strip()[:120]
                break
    tasks_p = root / "TASKS.md"
    if tasks_p.is_file() and not config.is_link_or_junction(tasks_p) and config.is_safe_subpath(tasks_p, root):
        for ln in tasks_p.read_text(encoding="utf-8", errors="ignore").splitlines():
            m_open = _TODO_OPEN_RE.match(ln)
            if m_open:
                open_cnt += 1
                if len(next_steps) < 3:
                    next_steps.append(m_open.group(1).strip()[:100])
            elif _TODO_DONE_RE.match(ln):
                done_cnt += 1
    total = open_cnt + done_cnt
    return {
        "exists": root.is_dir(),
        "status_line": status_line or ("已关联研究项目" if root.is_dir() else "目录不存在"),
        "open_tasks": open_cnt,
        "done_tasks": done_cnt,
        "pct": round((done_cnt / total) * 100) if total else 0,
        "next_steps": next_steps,
    }


def _scan_whitelisted_files(root: Path, tokens: list[str], limit: int = 25) -> list[dict[str, Any]]:
    if not _is_safe_mount_root(root):
        return []
    hits: list[dict[str, Any]] = []
    scanned = 0
    root_res = root.resolve()
    for dirpath, dirnames, filenames in os.walk(root_res, followlinks=False):
        dp = Path(dirpath)
        if dp != root_res and (config.is_link_or_junction(dp) or not config.is_safe_subpath(dp, root_res)):
            dirnames[:] = []
            continue
        try:
            rel_parts = dp.relative_to(root_res).parts
        except ValueError:
            dirnames[:] = []
            continue
        if len(rel_parts) >= _MAX_DEPTH:
            dirnames[:] = []
        else:
            dirnames[:] = [
                d for d in dirnames
                if not d.startswith(".")
                and d.lower() not in config.EXCLUDED_SCAN_DIRS
                and not config.is_link_or_junction(dp / d)
                and config.is_safe_subpath(dp / d, root_res)
            ]
        for fn in filenames:
            scanned += 1
            if scanned > _MAX_SCAN_FILES:
                return hits
            fp = dp / fn
            if fp.suffix.lower() not in config.ALLOWED_SEARCH_EXTS or config.is_link_or_junction(fp) or not config.is_safe_subpath(fp, root_res):
                continue
            rel = fp.relative_to(root_res).as_posix()
            low = rel.lower()
            if all(tok in low for tok in tokens):
                hits.append({"name": fn, "rel_path": rel, "abs_path": str(fp), "ext": fp.suffix.lower().lstrip(".")})
                if len(hits) >= limit:
                    return hits
    return hits


def _read_paper_workspace_hint(root: Path) -> dict[str, Any] | None:
    """Strictly read-only detection of universal paper workspace metadata (workflow_state.json)."""
    if not _is_safe_mount_root(root):
        return None
    wf = root / "workflow_state.json"
    if not wf.is_file() or config.is_link_or_junction(wf) or not config.is_safe_subpath(wf, root):
        return None
    try:
        if wf.stat().st_size > 262144:
            return None
        obj = json.loads(wf.read_text(encoding="utf-8-sig"))
        if isinstance(obj, dict) and obj.get("track"):
            return {
                "title": str(obj.get("title") or root.name)[:120],
                "track": str(obj.get("track") or "")[:24],
                "target_lang": str(obj.get("target_lang") or "")[:24],
            }
    except (OSError, ValueError):
        return None
    return None


@router.get("/mounts")
def api_list_mounts() -> dict[str, Any]:
    with db._LOCK, db.connect() as conn:
        rows = [dict(r) for r in conn.execute("SELECT * FROM mounted_dirs ORDER BY id DESC").fetchall()]
    out = []
    for r in rows:
        p = Path(r["path"])
        summary = _read_project_kit_summary(p) if r["kind"] == "project_kit" else {"exists": _is_safe_mount_root(p)}
        paper_ws = _read_paper_workspace_hint(p)
        out.append({**r, **summary, "paper_workspace": paper_ws})
    return {"ok": True, "items": out}


@router.post("/mounts")
def api_add_mount(req: MountCreateReq) -> dict[str, Any]:
    target = Path(req.path.strip()).expanduser()
    if not _is_safe_mount_root(target):
        raise HTTPException(status_code=400, detail="请输入本机存在的合法文件夹路径（不支持符号链接或目录联接）")
    resolved = str(target.resolve())
    with db._LOCK, db.connect() as conn:
        conn.execute(
            "INSERT OR REPLACE INTO mounted_dirs(label, path, kind, created_at) VALUES(?, ?, ?, ?)",
            (req.label.strip(), resolved, req.kind, db.now_iso()),
        )
        row = dict(conn.execute("SELECT * FROM mounted_dirs WHERE path = ?", (resolved,)).fetchone())
    return {"ok": True, "item": row}


@router.delete("/mounts/{mount_id}")
def api_delete_mount(mount_id: int) -> dict[str, Any]:
    with db._LOCK, db.connect() as conn:
        cur = conn.execute("DELETE FROM mounted_dirs WHERE id = ?", (mount_id,))
        if cur.rowcount == 0:
            raise HTTPException(status_code=404, detail="找不到指定关联目录")
    return {"ok": True, "deleted_id": mount_id}


@router.post("/mounts/{mount_id}/open")
def api_open_mount(mount_id: int) -> dict[str, Any]:
    with db._LOCK, db.connect() as conn:
        row = conn.execute("SELECT path FROM mounted_dirs WHERE id = ?", (mount_id,)).fetchone()
    if not row:
        raise HTTPException(status_code=404, detail="找不到指定关联目录")
    target = Path(str(row["path"]))
    if not _is_safe_mount_root(target):
        raise HTTPException(status_code=404, detail="目录已不存在或受安全策略限制")
    if os.environ.get("PYTEST_CURRENT_TEST") is None:
        if sys.platform == "win32":
            starter = getattr(os, "startfile", None)
            if callable(starter):
                starter(str(target))
        elif sys.platform == "darwin":
            opener = shutil.which("open")
            if not opener:
                raise HTTPException(status_code=501, detail="当前系统未找到目录打开命令 (open)")
            subprocess.Popen([opener, str(target)])
        else:
            opener = shutil.which("xdg-open")
            if not opener:
                raise HTTPException(status_code=501, detail="当前系统未找到目录打开命令 (xdg-open)")
            subprocess.Popen([opener, str(target)])
    return {"ok": True, "path": str(target)}


@router.get("/search")
def api_global_search(q: str = Query(default="", max_length=120)) -> dict[str, Any]:
    clean = q.strip()
    if not clean:
        return {"ok": True, "tasks": [], "plans": [], "articles": [], "files": []}
    like = f"%{clean}%"
    tokens = [t.lower() for t in clean.split() if t.strip()]
    with db._LOCK, db.connect() as conn:
        tasks = [dict(r) for r in conn.execute("SELECT id, title, category, priority, status, due_at FROM tasks WHERE title LIKE ? OR note LIKE ? LIMIT 15", (like, like)).fetchall()]
        plans = [dict(r) for r in conn.execute("SELECT id, title, status, due_at FROM plans WHERE title LIKE ? OR description LIKE ? LIMIT 10", (like, like)).fetchall()]
        articles = [dict(r) for r in conn.execute("SELECT id, title, authors, venue, is_saved, url FROM feed_articles WHERE title LIKE ? OR authors LIKE ? OR doi LIKE ? OR note LIKE ? LIMIT 15", (like, like, like, like)).fetchall()]
        for art in articles:
            art["url"] = feed_routes._safe_http_url(str(art.get("url") or ""))
        mounts = [dict(r) for r in conn.execute("SELECT id, label, path FROM mounted_dirs").fetchall()]
    files: list[dict[str, Any]] = []
    for m in mounts:
        if len(files) >= 25:
            break
        for hit in _scan_whitelisted_files(Path(m["path"]), tokens, limit=10):
            files.append({**hit, "mount_label": m["label"], "mount_id": m["id"]})
            if len(files) >= 25:
                break
    return {"ok": True, "tasks": tasks, "plans": plans, "articles": articles, "files": files}
