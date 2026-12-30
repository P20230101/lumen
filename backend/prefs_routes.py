"""Appearance Preferences (6 Atmospheres + Custom Light-Source Engine) & Dashboard API."""
from __future__ import annotations

import json
from typing import Any

from fastapi import APIRouter
from pydantic import BaseModel, Field

from . import config
from . import db_core as db
from . import feed_routes
from . import plans_routes

router = APIRouter(prefix="/api", tags=["dashboard_and_prefs"])

_DEFAULT_PREFS: dict[str, Any] = {
    "theme_mode": "light",
    "atmosphere": "glacier",
    "atmosphere_enabled": True,
    "light_mode": "mist",
    "atm_hue": 222,
    "atm_span": 26,
    "atm_sat": 58,
    "atm_alpha": 52,
    "light_angle": 315,
    "mini_effect": "glass",
    "mini_topmost": True,
}


class PrefsUpdateReq(BaseModel):
    theme_mode: str | None = Field(default=None, pattern="^(light|dark|system)$")
    atmosphere: str | None = Field(default=None, max_length=32)
    atmosphere_enabled: bool | None = None
    light_mode: str | None = Field(default=None, pattern="^(mist|aurora|skylight)$")
    atm_hue: int | None = Field(default=None, ge=0, le=360)
    atm_span: int | None = Field(default=None, ge=8, le=70)
    atm_sat: int | None = Field(default=None, ge=15, le=95)
    atm_alpha: int | None = Field(default=None, ge=15, le=90)
    light_angle: int | None = Field(default=None, ge=0, le=360)
    mini_effect: str | None = Field(default=None, pattern="^(glass|blur)$")
    mini_topmost: bool | None = None


def load_ui_prefs() -> dict[str, Any]:
    raw = db.get_pref("ui_prefs", "")
    out = dict(_DEFAULT_PREFS)
    if raw:
        try:
            parsed = json.loads(raw)
            if isinstance(parsed, dict):
                out.update({k: parsed[k] for k in _DEFAULT_PREFS if k in parsed})
        except json.JSONDecodeError:
            pass
    return out


@router.get("/prefs")
def api_get_prefs() -> dict[str, Any]:
    return {"ok": True, "prefs": load_ui_prefs(), "presets": config.ATMOSPHERE_PRESETS}


@router.post("/prefs")
def api_save_prefs(req: PrefsUpdateReq) -> dict[str, Any]:
    valid_atm = {p["id"] for p in config.ATMOSPHERE_PRESETS} | {"custom"}
    data = req.model_dump(exclude_none=True)
    if "atmosphere" in data and data["atmosphere"] not in valid_atm:
        data.pop("atmosphere", None)
    with db._LOCK, db.connect() as conn:
        row = conn.execute("SELECT value FROM prefs WHERE key = 'ui_prefs'").fetchone()
        cur = dict(_DEFAULT_PREFS)
        if row and row["value"]:
            try:
                parsed = json.loads(str(row["value"]))
                if isinstance(parsed, dict):
                    cur.update({k: parsed[k] for k in _DEFAULT_PREFS if k in parsed})
            except json.JSONDecodeError:
                pass
        cur.update(data)
        conn.execute(
            "INSERT INTO prefs(key, value, updated_at) VALUES('ui_prefs', ?, ?) "
            "ON CONFLICT(key) DO UPDATE SET value=excluded.value, updated_at=excluded.updated_at",
            (json.dumps(cur, ensure_ascii=False), db.now_iso()),
        )
    return {"ok": True, "prefs": cur}


@router.get("/dashboard/today")
def api_dashboard_today() -> dict[str, Any]:
    today = db.today_str()
    with db._LOCK, db.connect() as conn:
        all_top = [dict(r) for r in conn.execute("SELECT * FROM tasks WHERE parent_id IS NULL").fetchall()]
        done_today = conn.execute("SELECT COUNT(*) FROM tasks WHERE status = 'done' AND completed_at LIKE ?", (f"{today}%",)).fetchone()[0]
        unread_feed = conn.execute("SELECT COUNT(*) FROM feed_articles WHERE is_read = 0").fetchone()[0]
        total_feed = conn.execute("SELECT COUNT(*) FROM feed_articles").fetchone()[0]
        saved_feed = conn.execute("SELECT COUNT(*) FROM feed_articles WHERE is_saved = 1").fetchone()[0]
        latest_feed = [dict(r) for r in conn.execute("SELECT id, title, authors, venue, source, published_at, is_read, is_saved, url, doi, topic_name FROM feed_articles ORDER BY discovered_at DESC, id DESC LIMIT 6").fetchall()]
        for art in latest_feed:
            art["url"] = feed_routes._safe_http_url(str(art.get("url") or ""))
        plan_rows = [dict(r) for r in conn.execute("SELECT * FROM plans WHERE status = 'active' ORDER BY sort_order, id DESC").fetchall()]
        plans = [plans_routes.compute_plan_tree(conn, p) for p in plan_rows]
    prio_rank = {"urgent": 0, "high": 1, "normal": 2, "low": 3}
    all_top.sort(key=lambda r: (0 if r["status"] == "todo" else 1, prio_rank.get(r["priority"], 2), r["due_at"] or "9999-99-99", -int(r["id"])))
    todo_rows = [r for r in all_top if r["status"] == "todo"]
    done_rows = [r for r in all_top if r["status"] == "done"]
    cancel_rows = [r for r in all_top if r["status"] == "cancelled"]
    overdue_cnt = sum(1 for t in todo_rows if (t.get("due_at") or "")[:10] and (t.get("due_at") or "")[:10] < today)
    leaf_total = sum(p["leaf_total"] for p in plans)
    leaf_done = sum(p["leaf_done"] for p in plans)
    plan_pct = round((leaf_done / leaf_total) * 100) if leaf_total else 0
    return {
        "ok": True,
        "today": today,
        "kpi": {
            "todo_count": len(todo_rows),
            "done_count": len(done_rows),
            "cancelled_count": len(cancel_rows),
            "done_today": done_today,
            "overdue_count": overdue_cnt,
            "unread_feed": unread_feed,
            "total_feed": total_feed,
            "saved_feed": saved_feed,
            "plan_pct": plan_pct,
        },
        "tasks": todo_rows[:18],
        "all_tasks": todo_rows[:40] + done_rows[:15] + cancel_rows[:10],
        "latest_feed": latest_feed,
        "plans": plans[:6],
    }
