"""Idempotent bilingual sample workspace seeder for Lumen Demo Mode and first-run onboarding."""
from __future__ import annotations

from datetime import date, timedelta
from typing import Any

from fastapi import APIRouter
from pydantic import BaseModel

from . import db_core as db

router = APIRouter(prefix="/api", tags=["demo"])


class DemoSeedReq(BaseModel):
    lang: str = "en"


def _copy(lang: str) -> dict[str, Any]:
    today = date.today()
    d0 = today.isoformat()
    d2 = (today + timedelta(days=2)).isoformat()
    d5 = (today + timedelta(days=5)).isoformat()
    d14 = (today + timedelta(days=14)).isoformat()
    d30 = (today + timedelta(days=30)).isoformat()
    if lang == "zh":
        return {
            "plans": [
                ("开放科学基准研究（示例）", "演示 Plan -> Milestone -> Task -> Subtask 自动进度联动与论文投稿路线。", d30, [
                    ("M1 · 文献综述与问题定义", d5, [
                        ("完成 15 篇核心文献 DOI 核验与笔记归档", "done", "high", d0, "科研"),
                        ("确定基线对比实验与唯一真值账本 ledger.json", "todo", "urgent", d2, "科研"),
                    ]),
                    ("M2 · 论文成稿与双格式同步", d14, [
                        ("生成 600 DPI 色盲友好主图并通过排版审计", "todo", "high", d5, "科研"),
                        ("一键导出 LaTeX PDF 与同源 Word 审阅稿", "todo", "normal", d14, "科研"),
                    ]),
                ]),
                ("个人技能与工具流升级（示例）", "每周固定节奏复盘科研工具链与代码库整洁度。", d30, [
                    ("M1 · 自动化门控与备份", d14, [
                        ("配置离线全量 JSON 备份并演练一键回滚", "done", "normal", d0, "工作"),
                        ("尝试使用 lumen_cli.py --json 接入 AI Agent", "todo", "normal", d5, "学习"),
                    ]),
                ]),
            ],
            "tasks": [
                ("每周组会汇报准备与进度同步", "科研", "high", d2, "weekly", "勾选完成后会自动生成下周例会待办"),
                ("整理本周精读论文的 BibTeX 引用库", "科研", "normal", d0, "", "可在『文献收藏』中一键导出 BibTeX / Markdown"),
                ("复盘本月实验记录并更新研究笔记", "学习", "low", d5, "", "支持按 Ctrl+K 全局搜索本地挂载目录"),
            ],
            "topic": ("可复现研究与开源工具", "open science, reproducible research, local-first"),
            "articles": [
                ("demo-openalex-001", "openalex", "The FAIR Guiding Principles for Scientific Data Management and Stewardship",
                 "Wilkinson, M. D. et al.", "Scientific Data", "2016-03-15", "https://doi.org/10.1038/sdata.2016.18",
                 "10.1038/sdata.2016.18", "Foundational framework for Findable, Accessible, Interoperable, and Reusable scientific data.",
                 1, "核心必引：数据可追溯与唯一真值账本的理论基石。"),
                ("demo-openalex-002", "openalex", "Ten Simple Rules for Reproducible Computational Research",
                 "Sandve, G. K. et al.", "PLOS Computational Biology", "2013-10-24", "https://doi.org/10.1371/journal.pcbi.1003285",
                 "10.1371/journal.pcbi.1003285", "Practical rules covering script-driven figures, random seeds, versioned code, and raw-data immutability.",
                 1, "可对照检查图件生成脚本与依赖锁定清单。"),
                ("demo-arxiv-003", "arxiv", "Local-First Software: You Own Your Data, in spite of the Cloud",
                 "Kleppmann, M. et al.", "Onward! / arXiv", "2019-10-20", "https://doi.org/10.1145/3359591.3359737",
                 "10.1145/3359591.3359737", "Seven ideals for software that keeps user data locally in SQLite/files without cloud lock-in.",
                 0, ""),
            ],
        }
    return {
        "plans": [
            ("Open-Science Benchmark Paper (Demo)", "Demonstrates Plan -> Milestone -> Task auto-progress & 0-to-publish roadmap.", d30, [
                ("M1 · Literature Audit & Problem Framing", d5, [
                    ("Verify DOIs for 15 core references via cite_index_shield", "done", "high", d0, "Research"),
                    ("Freeze baseline metrics into single-source ledger.json", "todo", "urgent", d2, "Research"),
                ]),
                ("M2 · Publication Figures & Dual-Format Sync", d14, [
                    ("Audit 600 DPI Okabe-Ito figures & layout clipping", "todo", "high", d5, "Research"),
                    ("Sync LaTeX manuscript to publication-styled Word (.docx)", "todo", "normal", d14, "Research"),
                ]),
            ]),
            ("Research Workflow Automation (Demo)", "Weekly hygiene for reproducible scripts, backups, and agent CLI workflows.", d30, [
                ("M1 · Offline Backup & CLI Mastery", d14, [
                    ("Export lossless JSON backup & verify atomic snapshot undo", "done", "normal", d0, "Work"),
                    ("Run `lumen status --json` from your AI agent workflow", "todo", "normal", d5, "Study"),
                ]),
            ]),
        ],
        "tasks": [
            ("Weekly lab sync & progress briefing", "Research", "high", d2, "weekly", "Auto-spawns next week's task when checked off."),
            ("Export curated BibTeX library from Collections", "Research", "normal", d0, "", "Open Saved Library to export BibTeX / Markdown / JSON."),
            ("Review local research notes via Ctrl+K Quick Search", "Study", "low", d5, "", "Mount any local folder read-only in Local Mounts."),
        ],
        "topic": ("Reproducible Research & Local-First Tools", "open science, reproducible research, local-first"),
        "articles": [
            ("demo-openalex-001", "openalex", "The FAIR Guiding Principles for Scientific Data Management and Stewardship",
             "Wilkinson, M. D. et al.", "Scientific Data", "2016-03-15", "https://doi.org/10.1038/sdata.2016.18",
             "10.1038/sdata.2016.18", "Foundational framework for Findable, Accessible, Interoperable, and Reusable scientific data.",
             1, "Core reference for traceable data provenance and ledger-backed reporting."),
            ("demo-openalex-002", "openalex", "Ten Simple Rules for Reproducible Computational Research",
             "Sandve, G. K. et al.", "PLOS Computational Biology", "2013-10-24", "https://doi.org/10.1371/journal.pcbi.1003285",
             "10.1371/journal.pcbi.1003285", "Practical checklist covering scripted plots, exact seeds, version control, and immutable raw data.",
             1, "Great checklist to cross-check against Lumen paper gates."),
            ("demo-arxiv-003", "arxiv", "Local-First Software: You Own Your Data, in spite of the Cloud",
             "Kleppmann, M. et al.", "Onward! / arXiv", "2019-10-20", "https://doi.org/10.1145/3359591.3359737",
             "10.1145/3359591.3359737", "Seven ideals for software that stores user data locally without cloud lock-in.",
             0, ""),
        ],
    }


def seed_demo_workspace(lang: str = "en", only_if_empty: bool = True) -> dict[str, Any]:
    """Populate a realistic, idempotent sample workspace without touching existing user records."""
    norm_lang = "zh" if str(lang).lower().startswith("zh") else "en"
    now = db.now_iso()
    with db._LOCK, db.connect() as conn:
        existing_tasks = int(conn.execute("SELECT COUNT(*) FROM tasks").fetchone()[0])
        existing_plans = int(conn.execute("SELECT COUNT(*) FROM plans").fetchone()[0])
        if only_if_empty and (existing_tasks > 0 or existing_plans > 0):
            return {"ok": True, "seeded": False, "skipped_reason": "workspace_not_empty", "counts": {"tasks": existing_tasks, "plans": existing_plans}}
        spec = _copy(norm_lang)
        created = {"plans": 0, "milestones": 0, "tasks": 0, "topics": 0, "articles": 0}
        for p_title, p_desc, p_due, milestones in spec["plans"]:
            cur = conn.execute(
                "INSERT INTO plans(title, description, status, due_at, created_at, updated_at) VALUES(?, ?, 'active', ?, ?, ?)",
                (p_title, p_desc, p_due, now, now),
            )
            pid = int(cur.lastrowid)
            created["plans"] += 1
            for idx, (m_title, m_due, m_tasks) in enumerate(milestones, start=1):
                mcur = conn.execute(
                    "INSERT INTO milestones(plan_id, title, due_at, sort_order, created_at) VALUES(?, ?, ?, ?, ?)",
                    (pid, m_title, m_due, idx, now),
                )
                mid = int(mcur.lastrowid)
                created["milestones"] += 1
                for t_title, t_status, t_prio, t_due, t_cat in m_tasks:
                    done_at = now if t_status == "done" else ""
                    conn.execute(
                        "INSERT INTO tasks(plan_id, milestone_id, category, title, priority, status, due_at, created_at, updated_at, completed_at) VALUES(?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
                        (pid, mid, t_cat, t_title, t_prio, t_status, t_due, now, now, done_at),
                    )
                    created["tasks"] += 1
        for title, cat, prio, due, rep, note in spec["tasks"]:
            conn.execute(
                "INSERT INTO tasks(category, title, note, priority, status, due_at, repeat_rule, created_at, updated_at) VALUES(?, ?, ?, ?, 'todo', ?, ?, ?, ?)",
                (cat, title, note, prio, due, rep, now, now),
            )
            created["tasks"] += 1
        t_name, t_kw = spec["topic"]
        conn.execute("INSERT INTO feed_topics(name, keywords, enabled, created_at) VALUES(?, ?, 1, ?)", (t_name, t_kw, now))
        created["topics"] += 1
        for ext_id, src, title, authors, venue, pub, url, doi, summary, saved, note in spec["articles"]:
            conn.execute(
                """INSERT OR IGNORE INTO feed_articles(dedup_key, doi, title, authors, venue, published_at, abstract, url, source, topic_name, is_read, is_saved, note, discovered_at)
                   VALUES(?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 0, ?, ?, ?)""",
                (ext_id, doi, title, authors, venue, pub, summary, url, src, t_name, saved, note, now),
            )
            created["articles"] += 1
    return {"ok": True, "seeded": True, "lang": norm_lang, "created": created}


@router.post("/demo/seed")
def api_demo_seed(req: DemoSeedReq) -> dict[str, Any]:
    return seed_demo_workspace(lang=req.lang, only_if_empty=True)
