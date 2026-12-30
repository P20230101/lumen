"""Tasks, Priorities, Calendar Timeline, and Today Dashboard Aggregation API."""
from __future__ import annotations

from calendar import monthrange
from datetime import date, timedelta
from typing import Any

from fastapi import APIRouter, HTTPException, Query
from pydantic import BaseModel, Field, field_validator

from . import db_core as db

router = APIRouter(prefix="/api", tags=["tasks"])

VALID_PRIORITIES = frozenset({"urgent", "high", "normal", "low"})
VALID_STATUSES = frozenset({"todo", "done", "cancelled"})
VALID_REPEATS = frozenset({"", "daily", "weekly", "monthly"})
_PRIO_RANK = {"urgent": 0, "high": 1, "normal": 2, "low": 3}


def _advance_date_str(raw: str, rule: str) -> str:
    s = (raw or "").strip()
    if len(s) < 10:
        base = date.fromisoformat(db.today_str())
        suffix = ""
    else:
        try:
            base = date.fromisoformat(s[:10])
            suffix = s[10:]
        except ValueError:
            base = date.fromisoformat(db.today_str())
            suffix = ""
    try:
        if rule == "daily":
            nxt = base + timedelta(days=1)
        elif rule == "weekly":
            nxt = base + timedelta(days=7)
        elif rule == "monthly":
            m = base.month + 1
            y = base.year + (1 if m > 12 else 0)
            m = 1 if m > 12 else m
            d = min(base.day, monthrange(y, m)[1])
            nxt = date(y, m, d)
        else:
            return s
    except (OverflowError, ValueError):
        return base.isoformat() + suffix
    return nxt.isoformat() + suffix


class TaskCreateReq(BaseModel):
    title: str = Field(..., min_length=1, max_length=200)
    category: str = Field(default="科研", max_length=40)
    priority: str = Field(default="normal")
    due_at: str = Field(default="", max_length=32)
    remind_at: str = Field(default="", max_length=32)
    repeat_rule: str = Field(default="", max_length=16)
    note: str = Field(default="", max_length=1000)
    plan_id: int | None = None
    milestone_id: int | None = None
    parent_id: int | None = None

    @field_validator("title")
    @classmethod
    def _non_blank_title(cls, v: str) -> str:
        s = v.strip()
        if not s:
            raise ValueError("待办标题不能为空白")
        return s


class TaskPatchReq(BaseModel):
    title: str | None = Field(default=None, min_length=1, max_length=200)
    category: str | None = Field(default=None, max_length=40)
    priority: str | None = None
    status: str | None = None
    due_at: str | None = Field(default=None, max_length=32)
    remind_at: str | None = Field(default=None, max_length=32)
    repeat_rule: str | None = Field(default=None, max_length=16)
    note: str | None = Field(default=None, max_length=1000)

    @field_validator("title")
    @classmethod
    def _non_blank_opt_title(cls, v: str | None) -> str | None:
        if v is None:
            return None
        s = v.strip()
        if not s:
            raise ValueError("待办标题不能为空白")
        return s


def _sort_tasks(rows: list[dict[str, Any]]) -> list[dict[str, Any]]:
    return sorted(
        rows,
        key=lambda r: (
            0 if r["status"] == "todo" else 1,
            _PRIO_RANK.get(r["priority"], 2),
            r["due_at"] or "9999-99-99",
            -int(r["id"]),
        ),
    )


@router.get("/tasks")
def api_list_tasks(
    status: str = Query(default="all"),
    category: str = Query(default=""),
    plan_id: int | None = Query(default=None),
    top_only: bool = Query(default=False),
) -> dict[str, Any]:
    with db._LOCK, db.connect() as conn:
        clauses, params = [], []
        if status in VALID_STATUSES:
            clauses.append("status = ?")
            params.append(status)
        if category.strip():
            clauses.append("category = ?")
            params.append(category.strip())
        if plan_id is not None:
            clauses.append("plan_id = ?")
            params.append(plan_id)
        if top_only:
            clauses.append("parent_id IS NULL")
        where = (" WHERE " + " AND ".join(clauses)) if clauses else ""
        rows = [dict(r) for r in conn.execute(f"SELECT * FROM tasks{where}", params).fetchall()]
        cats = [str(r[0]) for r in conn.execute("SELECT DISTINCT category FROM tasks ORDER BY category").fetchall()]
        counts = {
            "all": conn.execute("SELECT COUNT(*) FROM tasks WHERE parent_id IS NULL").fetchone()[0],
            "todo": conn.execute("SELECT COUNT(*) FROM tasks WHERE parent_id IS NULL AND status='todo'").fetchone()[0],
            "done": conn.execute("SELECT COUNT(*) FROM tasks WHERE parent_id IS NULL AND status='done'").fetchone()[0],
            "cancelled": conn.execute("SELECT COUNT(*) FROM tasks WHERE parent_id IS NULL AND status='cancelled'").fetchone()[0],
        }
    return {"ok": True, "items": _sort_tasks(rows), "categories": cats or ["科研", "学习", "组会与汇报"], "counts": counts}


@router.post("/tasks")
def api_create_task(req: TaskCreateReq) -> dict[str, Any]:
    prio = req.priority if req.priority in VALID_PRIORITIES else "normal"
    rep = req.repeat_rule if req.repeat_rule in VALID_REPEATS else ""
    cat = req.category.strip() or "科研"
    now = db.now_iso()
    with db._LOCK, db.connect() as conn:
        plan_id, ms_id = req.plan_id, req.milestone_id
        if req.parent_id is not None:
            parent = conn.execute("SELECT id, plan_id, milestone_id, parent_id FROM tasks WHERE id = ?", (req.parent_id,)).fetchone()
            if not parent:
                raise HTTPException(status_code=404, detail="找不到所属父任务")
            if parent["parent_id"] is not None:
                raise HTTPException(status_code=400, detail="子任务最多支持两级嵌套")
            plan_id = parent["plan_id"]
            ms_id = parent["milestone_id"]
        else:
            if plan_id is not None:
                if not conn.execute("SELECT 1 FROM plans WHERE id = ?", (plan_id,)).fetchone():
                    raise HTTPException(status_code=400, detail="指定的计划不存在")
            if ms_id is not None:
                ms_row = conn.execute("SELECT plan_id FROM milestones WHERE id = ?", (ms_id,)).fetchone()
                if not ms_row:
                    raise HTTPException(status_code=400, detail="指定的里程碑不存在")
                if plan_id is not None and int(ms_row["plan_id"]) != int(plan_id):
                    raise HTTPException(status_code=400, detail="里程碑不属于所选计划")
                plan_id = int(ms_row["plan_id"])
        cur = conn.execute(
            """
            INSERT INTO tasks(plan_id, milestone_id, parent_id, category, title, note, priority, status, due_at, remind_at, repeat_rule, created_at, updated_at)
            VALUES(?, ?, ?, ?, ?, ?, ?, 'todo', ?, ?, ?, ?, ?)
            """,
            (plan_id, ms_id, req.parent_id, cat, req.title.strip(), req.note.strip(), prio, req.due_at.strip(), req.remind_at.strip(), rep, now, now),
        )
        row = dict(conn.execute("SELECT * FROM tasks WHERE id = ?", (cur.lastrowid,)).fetchone())
    return {"ok": True, "item": row}


@router.patch("/tasks/{task_id}")
def api_patch_task(task_id: int, req: TaskPatchReq) -> dict[str, Any]:
    with db._LOCK, db.connect() as conn:
        cur = conn.execute("SELECT * FROM tasks WHERE id = ?", (task_id,)).fetchone()
        if not cur:
            raise HTTPException(status_code=404, detail="找不到指定待办任务")
        data = dict(cur)
        prev_status = data["status"]
        if req.title is not None:
            data["title"] = req.title.strip()
        if req.category is not None:
            data["category"] = req.category.strip() or data["category"]
        if req.priority is not None and req.priority in VALID_PRIORITIES:
            data["priority"] = req.priority
        if req.status is not None and req.status in VALID_STATUSES:
            data["status"] = req.status
            data["completed_at"] = db.now_iso() if req.status == "done" else ""
        if req.due_at is not None:
            data["due_at"] = req.due_at.strip()
        if req.remind_at is not None:
            data["remind_at"] = req.remind_at.strip()
        if req.repeat_rule is not None and req.repeat_rule in VALID_REPEATS:
            data["repeat_rule"] = req.repeat_rule
        if req.note is not None:
            data["note"] = req.note.strip()
        now = db.now_iso()
        conn.execute(
            """
            UPDATE tasks SET title=?, category=?, priority=?, status=?, due_at=?, remind_at=?, repeat_rule=?, note=?, updated_at=?, completed_at=?
            WHERE id=?
            """,
            (data["title"], data["category"], data["priority"], data["status"], data["due_at"], data["remind_at"], data.get("repeat_rule", ""), data["note"], now, data["completed_at"], task_id),
        )
        def _spawn_repeat(src_row: dict[str, Any], src_id: int) -> dict[str, Any] | None:
            rep_v = str(src_row.get("repeat_rule") or "")
            if rep_v not in {"daily", "weekly", "monthly"} or src_row.get("parent_id") is not None:
                return None
            nxt_due = _advance_date_str(str(src_row.get("due_at") or ""), rep_v)
            nxt_rem = _advance_date_str(str(src_row.get("remind_at") or ""), rep_v) if src_row.get("remind_at") else ""
            conn.execute("UPDATE tasks SET repeat_rule='' WHERE id=?", (src_id,))
            ncur = conn.execute(
                """
                INSERT INTO tasks(plan_id, milestone_id, parent_id, category, title, note, priority, status, due_at, remind_at, repeat_rule, created_at, updated_at)
                VALUES(?, ?, NULL, ?, ?, ?, ?, 'todo', ?, ?, ?, ?, ?)
                """,
                (src_row["plan_id"], src_row["milestone_id"], src_row["category"], src_row["title"], src_row["note"], src_row["priority"], nxt_due, nxt_rem, rep_v, now, now),
            )
            return dict(conn.execute("SELECT * FROM tasks WHERE id = ?", (ncur.lastrowid,)).fetchone())

        spawned: dict[str, Any] | None = None
        if prev_status != "done" and data["status"] == "done":
            spawned = _spawn_repeat(data, task_id)

        # Keep parent <-> subtask completion consistent between Home Todo and Research Plans
        if req.status in {"done", "todo", "cancelled"}:
            if data["parent_id"] is None:
                conn.execute(
                    "UPDATE tasks SET status=?, completed_at=?, updated_at=? WHERE parent_id=? AND status != 'cancelled'",
                    (data["status"], data["completed_at"], now, task_id),
                )
            elif data["parent_id"] is not None:
                sibs = [
                    str(r[0]) for r in conn.execute(
                        "SELECT status FROM tasks WHERE parent_id=? AND status != 'cancelled'", (data["parent_id"],)
                    ).fetchall()
                ]
                # Only auto-complete parent when >=1 non-cancelled child exists and all are done;
                # if every child was cancelled, parent reverts to an independent leaf task (matches compute_plan_tree).
                if sibs:
                    p_cur = conn.execute("SELECT * FROM tasks WHERE id=?", (data["parent_id"],)).fetchone()
                    if p_cur and (str(p_cur["status"]) != "cancelled" or req.status in {"todo", "done"}):
                        p_data = dict(p_cur)
                        p_st = "done" if all(s == "done" for s in sibs) else "todo"
                        conn.execute(
                            "UPDATE tasks SET status=?, completed_at=?, updated_at=? WHERE id=?",
                            (p_st, now if p_st == "done" else "", now, data["parent_id"]),
                        )
                        if p_data["status"] != "done" and p_st == "done" and spawned is None:
                            spawned = _spawn_repeat(p_data, int(data["parent_id"]))
        row = dict(conn.execute("SELECT * FROM tasks WHERE id = ?", (task_id,)).fetchone())
    return {"ok": True, "item": row, "spawned": spawned}


@router.delete("/tasks/{task_id}")
def api_delete_task(task_id: int) -> dict[str, Any]:
    with db._LOCK, db.connect() as conn:
        cur = conn.execute("DELETE FROM tasks WHERE id = ?", (task_id,))
        if cur.rowcount == 0:
            raise HTTPException(status_code=404, detail="找不到指定待办任务")
    return {"ok": True, "deleted_id": task_id}


@router.get("/calendar")
def api_calendar() -> dict[str, Any]:
    today = db.today_str()
    scheduled: list[dict[str, Any]] = []
    unscheduled: list[dict[str, Any]] = []
    overdue: list[dict[str, Any]] = []
    with db._LOCK, db.connect() as conn:
        tasks = [dict(r) for r in conn.execute("SELECT * FROM tasks WHERE status = 'todo'").fetchall()]
        plans = [dict(r) for r in conn.execute("SELECT * FROM plans WHERE status = 'active'").fetchall()]
    for t in tasks:
        dt = (t.get("remind_at") or t.get("due_at") or "").strip()
        day = dt[:10]
        entry = {
            "kind": "task", "id": t["id"], "title": t["title"], "priority": t["priority"],
            "category": t["category"], "date": day, "time_label": dt[11:16] if len(dt) >= 16 else "",
            "tag": "提醒" if t.get("remind_at") else "截止",
        }
        if not day:
            unscheduled.append(entry)
        elif day < today:
            overdue.append(entry)
        else:
            scheduled.append(entry)
    for p in plans:
        day = str(p.get("due_at") or "").strip()[:10]
        if not day:
            continue
        entry = {
            "kind": "plan", "id": p["id"], "title": p["title"], "priority": "high",
            "category": "研究计划", "date": day, "time_label": str(p.get("due_at") or "")[11:16],
            "tag": "计划截止",
        }
        if day < today:
            overdue.append(entry)
        else:
            scheduled.append(entry)
    scheduled.sort(key=lambda x: (x["date"], x["time_label"], _PRIO_RANK.get(x["priority"], 2)))
    overdue.sort(key=lambda x: (x["date"], _PRIO_RANK.get(x["priority"], 2)))
    grouped: list[dict[str, Any]] = []
    by_day: dict[str, list[dict[str, Any]]] = {}
    for item in scheduled:
        by_day.setdefault(item["date"], []).append(item)
    for d in sorted(by_day):
        grouped.append({"date": d, "items": by_day[d]})
    return {
        "ok": True,
        "today": today,
        "days": grouped,
        "unscheduled": unscheduled,
        "overdue": overdue,
        "counts": {"scheduled": len(scheduled), "unscheduled": len(unscheduled), "overdue": len(overdue)},
    }
