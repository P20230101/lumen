"""Generic Research & Study Plans API (Plans -> Milestones -> Tasks -> Subtasks + Auto Progress)."""
from __future__ import annotations

from typing import Any

from fastapi import APIRouter, HTTPException, Query
from pydantic import BaseModel, Field, field_validator

from . import db_core as db

router = APIRouter(prefix="/api/plans", tags=["plans"])
VALID_PLAN_STATUSES = frozenset({"active", "paused", "done", "archived"})


def _req_non_blank(v: str | None) -> str | None:
    if v is None:
        return None
    s = v.strip()
    if not s:
        raise ValueError("名称不能为空白")
    return s


class PlanCreateReq(BaseModel):
    title: str = Field(..., min_length=1, max_length=160)
    description: str = Field(default="", max_length=600)
    due_at: str = Field(default="", max_length=32)

    @field_validator("title")
    @classmethod
    def _v_title(cls, v: str) -> str:
        return str(_req_non_blank(v))


class PlanPatchReq(BaseModel):
    title: str | None = Field(default=None, min_length=1, max_length=160)
    description: str | None = Field(default=None, max_length=600)
    status: str | None = None
    due_at: str | None = Field(default=None, max_length=32)

    @field_validator("title")
    @classmethod
    def _v_title(cls, v: str | None) -> str | None:
        return _req_non_blank(v)


class MilestoneCreateReq(BaseModel):
    title: str = Field(..., min_length=1, max_length=120)
    due_at: str = Field(default="", max_length=32)

    @field_validator("title")
    @classmethod
    def _v_title(cls, v: str) -> str:
        return str(_req_non_blank(v))


class MilestonePatchReq(BaseModel):
    title: str | None = Field(default=None, min_length=1, max_length=120)
    due_at: str | None = Field(default=None, max_length=32)

    @field_validator("title")
    @classmethod
    def _v_title(cls, v: str | None) -> str | None:
        return _req_non_blank(v)


def compute_plan_tree(conn, plan_row: dict[str, Any]) -> dict[str, Any]:
    pid = int(plan_row["id"])
    ms_rows = [dict(r) for r in conn.execute("SELECT * FROM milestones WHERE plan_id = ? ORDER BY sort_order, id", (pid,)).fetchall()]
    t_rows = [dict(r) for r in conn.execute("SELECT * FROM tasks WHERE plan_id = ? AND status != 'cancelled' ORDER BY sort_order, id", (pid,)).fetchall()]

    children_map: dict[int, list[dict[str, Any]]] = {}
    top_tasks: list[dict[str, Any]] = []
    for t in t_rows:
        if t["parent_id"] is not None:
            children_map.setdefault(int(t["parent_id"]), []).append(t)
        else:
            top_tasks.append(t)

    # Leaf-based progress calculation (subtasks count independently; collapsed still counts)
    leaf_total = 0
    leaf_done = 0
    next_task: dict[str, Any] | None = None
    for t in top_tasks:
        subs = children_map.get(int(t["id"]), [])
        t["subtasks"] = subs
        if subs:
            for s in subs:
                leaf_total += 1
                if s["status"] == "done":
                    leaf_done += 1
                elif next_task is None:
                    next_task = s
        else:
            leaf_total += 1
            if t["status"] == "done":
                leaf_done += 1
            elif next_task is None:
                next_task = t

    ms_groups: list[dict[str, Any]] = []
    used_task_ids: set[int] = set()
    for ms in ms_rows:
        ms_tasks = [t for t in top_tasks if t["milestone_id"] == ms["id"]]
        for t in ms_tasks:
            used_task_ids.add(int(t["id"]))
        m_total, m_done = 0, 0
        for t in ms_tasks:
            subs = t.get("subtasks") or []
            if subs:
                m_total += len(subs)
                m_done += sum(1 for s in subs if s["status"] == "done")
            else:
                m_total += 1
                m_done += 1 if t["status"] == "done" else 0
        ms_groups.append({
            **ms,
            "tasks": ms_tasks,
            "done_count": m_done,
            "total_count": m_total,
            "pct": round((m_done / m_total) * 100) if m_total else 0,
        })

    ungrouped = [t for t in top_tasks if int(t["id"]) not in used_task_ids]
    pct = round((leaf_done / leaf_total) * 100) if leaf_total else (100 if plan_row["status"] == "done" else 0)
    return {
        **plan_row,
        "milestones": ms_groups,
        "ungrouped_tasks": ungrouped,
        "task_count": len(top_tasks),
        "subtask_count": sum(len(v) for v in children_map.values()),
        "leaf_done": leaf_done,
        "leaf_total": leaf_total,
        "pct": pct,
        "next_step": {"id": next_task["id"], "title": next_task["title"]} if next_task else None,
    }


@router.get("")
def api_list_plans(status: str = Query(default="all")) -> dict[str, Any]:
    with db._LOCK, db.connect() as conn:
        rows = [dict(r) for r in conn.execute("SELECT * FROM plans ORDER BY sort_order, id DESC").fetchall()]
        trees = [compute_plan_tree(conn, r) for r in rows]
    filtered = trees if status == "all" else [p for p in trees if p["status"] == status]
    total_leaf = sum(p["leaf_total"] for p in trees if p["status"] == "active")
    done_leaf = sum(p["leaf_done"] for p in trees if p["status"] == "active")
    overall_pct = round((done_leaf / total_leaf) * 100) if total_leaf else 0
    return {
        "ok": True,
        "items": filtered,
        "summary": {
            "total": len(trees),
            "active": sum(1 for p in trees if p["status"] == "active"),
            "done": sum(1 for p in trees if p["status"] == "done"),
            "leaf_done": done_leaf,
            "leaf_total": total_leaf,
            "overall_pct": overall_pct,
        },
    }


@router.post("")
def api_create_plan(req: PlanCreateReq) -> dict[str, Any]:
    now = db.now_iso()
    with db._LOCK, db.connect() as conn:
        cur = conn.execute(
            "INSERT INTO plans(title, description, status, due_at, created_at, updated_at) VALUES(?, ?, 'active', ?, ?, ?)",
            (req.title.strip(), req.description.strip(), req.due_at.strip(), now, now),
        )
        pid = int(cur.lastrowid)
        conn.execute(
            "INSERT INTO milestones(plan_id, title, due_at, sort_order, created_at) VALUES(?, '第一阶段', '', 0, ?)",
            (pid, now),
        )
        row = dict(conn.execute("SELECT * FROM plans WHERE id = ?", (pid,)).fetchone())
        tree = compute_plan_tree(conn, row)
    return {"ok": True, "item": tree}


@router.patch("/{plan_id}")
def api_patch_plan(plan_id: int, req: PlanPatchReq) -> dict[str, Any]:
    with db._LOCK, db.connect() as conn:
        cur = conn.execute("SELECT * FROM plans WHERE id = ?", (plan_id,)).fetchone()
        if not cur:
            raise HTTPException(status_code=404, detail="找不到指定研究计划")
        data = dict(cur)
        if req.title is not None:
            data["title"] = req.title.strip()
        if req.description is not None:
            data["description"] = req.description.strip()
        if req.status is not None and req.status in VALID_PLAN_STATUSES:
            data["status"] = req.status
        if req.due_at is not None:
            data["due_at"] = req.due_at.strip()
        conn.execute(
            "UPDATE plans SET title=?, description=?, status=?, due_at=?, updated_at=? WHERE id=?",
            (data["title"], data["description"], data["status"], data["due_at"], db.now_iso(), plan_id),
        )
        row = dict(conn.execute("SELECT * FROM plans WHERE id = ?", (plan_id,)).fetchone())
        tree = compute_plan_tree(conn, row)
    return {"ok": True, "item": tree}


@router.delete("/{plan_id}")
def api_delete_plan(plan_id: int) -> dict[str, Any]:
    with db._LOCK, db.connect() as conn:
        cur = conn.execute("DELETE FROM plans WHERE id = ?", (plan_id,))
        if cur.rowcount == 0:
            raise HTTPException(status_code=404, detail="找不到指定研究计划")
    return {"ok": True, "deleted_id": plan_id}


@router.post("/{plan_id}/milestones")
def api_create_milestone(plan_id: int, req: MilestoneCreateReq) -> dict[str, Any]:
    with db._LOCK, db.connect() as conn:
        if not conn.execute("SELECT 1 FROM plans WHERE id = ?", (plan_id,)).fetchone():
            raise HTTPException(status_code=404, detail="找不到指定研究计划")
        cur = conn.execute(
            "INSERT INTO milestones(plan_id, title, due_at, created_at) VALUES(?, ?, ?, ?)",
            (plan_id, req.title.strip(), req.due_at.strip(), db.now_iso()),
        )
        row = dict(conn.execute("SELECT * FROM milestones WHERE id = ?", (cur.lastrowid,)).fetchone())
    return {"ok": True, "item": row}


@router.patch("/milestones/{milestone_id}")
def api_patch_milestone(milestone_id: int, req: MilestonePatchReq) -> dict[str, Any]:
    with db._LOCK, db.connect() as conn:
        cur = conn.execute("SELECT * FROM milestones WHERE id = ?", (milestone_id,)).fetchone()
        if not cur:
            raise HTTPException(status_code=404, detail="找不到指定阶段里程碑")
        d = dict(cur)
        if req.title is not None:
            d["title"] = req.title.strip()
        if req.due_at is not None:
            d["due_at"] = req.due_at.strip()
        conn.execute("UPDATE milestones SET title=?, due_at=? WHERE id=?", (d["title"], d["due_at"], milestone_id))
        row = dict(conn.execute("SELECT * FROM milestones WHERE id = ?", (milestone_id,)).fetchone())
    return {"ok": True, "item": row}


@router.delete("/milestones/{milestone_id}")
def api_delete_milestone(milestone_id: int) -> dict[str, Any]:
    with db._LOCK, db.connect() as conn:
        cur = conn.execute("DELETE FROM milestones WHERE id = ?", (milestone_id,))
        if cur.rowcount == 0:
            raise HTTPException(status_code=404, detail="找不到指定阶段里程碑")
    return {"ok": True, "deleted_id": milestone_id}
