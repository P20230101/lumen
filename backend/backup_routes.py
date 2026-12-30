"""Lossless JSON Backup, WAL-Safe SQLite Pre-Restore Snapshot & Data Health Stats API."""
from __future__ import annotations

from datetime import datetime, timezone
from pathlib import Path
import sqlite3
from typing import Any

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field

from . import config
from . import db_core as db
from . import feed_routes
from . import plans_routes
from . import search_routes
from . import tasks_routes

router = APIRouter(prefix="/api/backup", tags=["backup"])

_TABLES_ORDER = (
    "plans",
    "milestones",
    "tasks",
    "feed_topics",
    "feed_articles",
    "prefs",
    "mounted_dirs",
)
_MAX_ROWS_PER_TABLE = 20000
_MAX_FIELD_CHARS = 65536
_SCALAR_TYPES = (str, int, float, bool, type(None))
_ENUM_CHECKS = {
    ("tasks", "status"): tasks_routes.VALID_STATUSES,
    ("tasks", "priority"): tasks_routes.VALID_PRIORITIES,
    ("tasks", "repeat_rule"): tasks_routes.VALID_REPEATS,
    ("plans", "status"): plans_routes.VALID_PLAN_STATUSES,
}


class BackupRestoreReq(BaseModel):
    schema_version: int = Field(..., ge=1, le=2)
    data: dict[str, list[dict[str, Any]]]


@router.get("/stats")
def api_backup_stats() -> dict[str, Any]:
    with db._LOCK, db.connect() as conn:
        counts = {
            "tasks": conn.execute("SELECT COUNT(*) FROM tasks").fetchone()[0],
            "plans": conn.execute("SELECT COUNT(*) FROM plans").fetchone()[0],
            "articles": conn.execute("SELECT COUNT(*) FROM feed_articles").fetchone()[0],
            "saved_articles": conn.execute("SELECT COUNT(*) FROM feed_articles WHERE is_saved = 1").fetchone()[0],
            "mounts": conn.execute("SELECT COUNT(*) FROM mounted_dirs").fetchone()[0],
        }
    size_kb = round(config.DB_PATH.stat().st_size / 1024, 1) if config.DB_PATH.is_file() else 0.0
    bk_dir = config.DATA_DIR / "backups"
    bk_count = len(list(bk_dir.glob("*.sqlite3"))) if bk_dir.is_dir() and not config.is_link_or_junction(bk_dir) else 0
    return {
        "ok": True,
        "version": config.APP_VERSION,
        "counts": counts,
        "db_size_kb": size_kb,
        "safety_snapshots": bk_count,
    }


@router.get("/export")
def api_backup_export() -> dict[str, Any]:
    payload: dict[str, list[dict[str, Any]]] = {}
    with db._LOCK, db.connect() as conn:
        for tbl in _TABLES_ORDER:
            rows = conn.execute(f"SELECT * FROM {tbl}").fetchall()
            payload[tbl] = [dict(r) for r in rows]
    return {
        "ok": True,
        "schema_version": 2,
        "app_version": config.APP_VERSION,
        "exported_at": db.now_iso(),
        "data": payload,
    }


def _snapshot_db_before_restore() -> str:
    """Create a WAL-consistent SQLite backup snapshot using sqlite3 online backup API."""
    if not config.DB_PATH.is_file():
        return ""
    bk_dir = config.DATA_DIR / "backups"
    if bk_dir.exists() and config.is_link_or_junction(bk_dir):
        raise HTTPException(status_code=400, detail="备份目录为受限链接路径，已中止恢复")
    bk_dir.mkdir(parents=True, exist_ok=True)
    ts = datetime.now(timezone.utc).astimezone().strftime("%Y%m%d_%H%M%S_%f")
    dest = bk_dir / f"pre_restore_{ts}.sqlite3"
    src_conn = sqlite3.connect(str(config.DB_PATH.resolve()), check_same_thread=False)
    dst_conn = sqlite3.connect(str(dest.resolve()), check_same_thread=False)
    try:
        src_conn.execute("PRAGMA busy_timeout=5000;")
        src_conn.backup(dst_conn)
        dst_conn.commit()
    finally:
        dst_conn.close()
        src_conn.close()
    snaps = sorted(bk_dir.glob("pre_restore_*.sqlite3"), key=lambda p: p.stat().st_mtime, reverse=True)
    for old in snaps[10:]:
        try:
            if not config.is_link_or_junction(old) and config.is_safe_subpath(old, bk_dir):
                old.unlink()
        except OSError:
            pass
    return dest.name


def _sanitize_row(tbl: str, item: dict[str, Any], valid_set: set[str]) -> tuple[list[str], list[Any]] | None:
    cols: list[str] = []
    vals: list[Any] = []
    for k, v in item.items():
        if k not in valid_set:
            continue
        if not isinstance(v, _SCALAR_TYPES):
            raise HTTPException(status_code=400, detail=f"备份表 {tbl} 字段 {k} 含非法嵌套值")
        if isinstance(v, str) and len(v) > _MAX_FIELD_CHARS:
            raise HTTPException(status_code=400, detail=f"备份表 {tbl} 字段 {k} 长度超过安全上限")
        allowed = _ENUM_CHECKS.get((tbl, k))
        if allowed is not None and str(v or "") not in allowed:
            raise HTTPException(status_code=400, detail=f"备份表 {tbl} 字段 {k} 含不支持的枚举值")
        if tbl == "feed_articles" and k == "url":
            v = feed_routes._safe_http_url(str(v or ""))
        cols.append(k)
        vals.append(v)
    if tbl == "mounted_dirs":
        raw_path = str(item.get("path") or "").strip()
        if not raw_path or not search_routes._is_safe_mount_root(Path(raw_path)):
            return None  # Skip unsafe or non-existent mount path from another machine
    return (cols, vals) if cols else None


@router.post("/import")
def api_backup_import(req: BackupRestoreReq) -> dict[str, Any]:
    keys = set(req.data.keys())
    expected = set(_TABLES_ORDER)
    unknown = keys - expected
    missing = expected - keys
    if unknown:
        raise HTTPException(status_code=400, detail=f"备份文件包含未知数据表: {sorted(unknown)}")
    if missing:
        raise HTTPException(status_code=400, detail=f"备份文件不完整，缺少数据表: {sorted(missing)}")
    for tbl in _TABLES_ORDER:
        rows = req.data.get(tbl)
        if not isinstance(rows, list):
            raise HTTPException(status_code=400, detail=f"备份表 {tbl} 格式错误")
        if len(rows) > _MAX_ROWS_PER_TABLE:
            raise HTTPException(status_code=400, detail=f"备份表 {tbl} 行数超过安全上限 ({_MAX_ROWS_PER_TABLE})")

    restored: dict[str, int] = {}
    with db._LOCK:
        try:
            snap_name = _snapshot_db_before_restore()
        except HTTPException:
            raise
        except (sqlite3.Error, OSError) as exc:
            raise HTTPException(status_code=500, detail="恢复前创建安全快照失败，已保留原数据库不变") from exc
        try:
            with db.connect() as conn:
                conn.execute("PRAGMA foreign_keys=OFF;")
                try:
                    for tbl in reversed(_TABLES_ORDER):
                        conn.execute(f"DELETE FROM {tbl}")
                    for tbl in _TABLES_ORDER:
                        valid_set = {str(r[1]) for r in conn.execute(f"PRAGMA table_info({tbl})").fetchall()}
                        inserted = 0
                        for item in req.data[tbl]:
                            if not isinstance(item, dict):
                                raise HTTPException(status_code=400, detail=f"备份表 {tbl} 含非法记录")
                            sanitized = _sanitize_row(tbl, item, valid_set)
                            if not sanitized:
                                continue
                            cols, vals = sanitized
                            ph = ", ".join("?" for _ in cols)
                            col_sql = ", ".join(cols)
                            conn.execute(f"INSERT INTO {tbl}({col_sql}) VALUES({ph})", vals)
                            inserted += 1
                        restored[tbl] = inserted
                    if conn.execute("PRAGMA foreign_key_check").fetchall():
                        raise HTTPException(status_code=400, detail="备份数据关联关系不完整，已自动回滚")
                finally:
                    conn.execute("PRAGMA foreign_keys=ON;")
        except sqlite3.Error as exc:
            raise HTTPException(status_code=400, detail=f"备份数据格式或约束校验失败，已自动回滚: {exc}") from exc
    return {"ok": True, "restored": restored, "safety_snapshot": snap_name}
