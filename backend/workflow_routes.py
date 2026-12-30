"""Universal 0-to-Publish Workflow Bridge API (11 Sub-Tracks, Plan Bootstrap, Single-Pass Read-Only Gate X-Ray & Citations Export)."""
from __future__ import annotations

import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import urllib.parse
from typing import Any

from fastapi import APIRouter, HTTPException, Query
from pydantic import BaseModel, Field, field_validator

from . import config
from . import db_core as db
from . import plans_routes
from .workflow_catalog import ETHICS_LABELS, SUBTRACKS, SUBTRACK_MAP, build_bootstrap_blueprint

router = APIRouter(prefix="/api/workflow", tags=["workflow"])
_LANG_RE = re.compile(r"^[a-z]{2,3}(?:-[A-Za-z0-9]{2,8}){0,2}$")
_PREPRINT_HINT_RE = re.compile(
    r"(?:arxiv|biorxiv|medrxiv|ssrn|researchsquare|psyarxiv|osf\.io|chemrxiv|techrxiv|socarxiv|eartharxiv|preprints\.org|zenodo|"
    r"10\.48550/|10\.1101/|10\.21203/rs\.|10\.31234/|10\.31219/|10\.31235/|10\.31222/|10\.36227/|10\.20944/|10\.26434/chemrxiv|10\.2139/ssrn|10\.5281/zenodo)",
    re.IGNORECASE,
)
_FORBIDDEN_PATH_PARTS = config.FORBIDDEN_DIR_PARTS
_INSPECT_CHILD_FILES = (
    "workflow_state.json", "DAY0_INTAKE.md", "RESOURCE_PLAN.md", "PROPOSAL.md",
    "AI_USE_LOG.md", "citations_registry.json", "ledger.json", "SUBMISSION_CHECKLIST.md",
)
_INSPECT_CHILD_DIRS = ("evidence", "manuscript")
_ETHICS_LABELS = ETHICS_LABELS
_SUBTRACK_MAP = SUBTRACK_MAP


class BootstrapPlanReq(BaseModel):
    title: str = Field(..., min_length=1, max_length=120)
    track_code: str = Field(default="A1", max_length=20)
    target_lang: str = Field(default="en", max_length=24)
    due_at: str = Field(default="", max_length=32)

    @field_validator("title")
    @classmethod
    def _v_title(cls, v: str) -> str:
        s = v.strip()
        if not s: raise ValueError("论文题目不能为空白")
        return s

    @field_validator("track_code")
    @classmethod
    def _v_track(cls, v: str) -> str:
        code = v.strip().upper()
        if code not in _SUBTRACK_MAP: raise ValueError(f"不支持的赛道代码：{v}")
        return code

    @field_validator("target_lang")
    @classmethod
    def _v_lang(cls, v: str) -> str:
        s = v.strip()
        if not _LANG_RE.fullmatch(s): raise ValueError("目标语种格式非法（例如 en / zh / zh-Hans-CN / de / fr）")
        return s


class InspectDirReq(BaseModel):
    path: str = Field(..., min_length=2, max_length=400)


def _resolve_python_exe() -> str:
    if config.IS_FROZEN:
        return shutil.which("python3") or shutil.which("python") or ""
    exe = Path(sys.executable)
    if exe.name.lower() == "pythonw.exe":
        sib = exe.with_name("python.exe")
        if sib.is_file():
            return str(sib)
    return str(exe)


def _find_gate_scripts_dir() -> Path | None:
    env_dir = os.environ.get("LUMEN_GATE_SCRIPTS_DIR", "").strip()
    candidates: list[Path] = []
    if env_dir:
        candidates.append(Path(env_dir).expanduser())
    candidates.append(config.HUB_ROOT / "scripts" / "paper_gates")
    for c in candidates:
        checker = c / "universal_gate_check.py"
        if not checker.is_file():
            continue
        stop = Path(c.anchor) if c.anchor else Path(c.root or "/")
        if not config.has_symlink_component(c, stop) and not config.is_link_or_junction(checker):
            return c.resolve()
    return None


def _is_safe_paper_dir(target: Path) -> bool:
    if not target.is_absolute() or not target.is_dir(): return False
    stop = Path(target.anchor) if target.anchor else Path(target.root or "/")
    if config.has_symlink_component(target, stop): return False
    if config.is_sensitive_or_os_root(target): return False
    resolved = target.resolve()
    if {p.lower() for p in resolved.parts} & _FORBIDDEN_PATH_PARTS: return False
    for fn in _INSPECT_CHILD_FILES:
        fp = resolved / fn
        if fp.exists() and (config.is_link_or_junction(fp) or not config.is_safe_subpath(fp, resolved)): return False
    for dn in _INSPECT_CHILD_DIRS:
        dp = resolved / dn
        if not dp.exists(): continue
        if config.is_link_or_junction(dp) or not config.is_safe_subpath(dp, resolved): return False
        if dp.is_dir():
            for cur_root, dirs, files in os.walk(dp, followlinks=False):
                cur_p = Path(cur_root)
                for name in list(dirs) + list(files):
                    child = cur_p / name
                    if config.is_link_or_junction(child) or not config.is_safe_subpath(child, resolved):
                        return False
    return True


def _url_unquote_all(raw: str) -> str:
    cur = raw
    for _ in range(3):
        nxt = urllib.parse.unquote(cur)
        if nxt == cur:
            break
        cur = nxt
    return cur


def _is_preprint(doi: str, url: str, source: str = "", venue: str = "") -> bool:
    blob = _url_unquote_all(f"{doi} {url} {venue} {source}".strip())
    return bool(blob and _PREPRINT_HINT_RE.search(blob))


def _upgrade_to_https(url: str) -> str:
    s = (url or "").strip()
    if s.lower().startswith("https://"):
        return s
    if s.lower().startswith("http://"):
        host = (urllib.parse.urlparse(s).hostname or "").lower()
        if host in {"arxiv.org", "www.arxiv.org", "doi.org", "dx.doi.org", "openalex.org", "pubmed.ncbi.nlm.nih.gov"}:
            return "https://" + s[7:]
    return ""


@router.get("/tracks")
def api_list_tracks() -> dict[str, Any]:
    sdir = _find_gate_scripts_dir()
    return {
        "ok": True,
        "items": SUBTRACKS,
        "engine_ready": sdir is not None,
        "init_script": (sdir / "universal_paper_init.py").as_posix() if sdir else "",
    }


@router.post("/bootstrap-plan")
def api_bootstrap_plan(req: BootstrapPlanReq) -> dict[str, Any]:
    spec = _SUBTRACK_MAP[req.track_code]
    now = db.now_iso()
    blueprint = build_bootstrap_blueprint(spec, req.target_lang)
    with db._LOCK, db.connect() as conn:
        plan_title = f"论文：{req.title}"[:160]
        plan_desc = f"{spec['name']} · 目标语种 {req.target_lang} · 参考规范 {spec['guideline']}"[:600]
        cur = conn.execute(
            "INSERT INTO plans(title, description, status, due_at, created_at, updated_at) VALUES(?, ?, 'active', ?, ?, ?)",
            (plan_title, plan_desc, req.due_at.strip(), now, now),
        )
        pid = int(cur.lastrowid)
        for m_idx, (ms_title, tasks_def) in enumerate(blueprint):
            m_cur = conn.execute(
                "INSERT INTO milestones(plan_id, title, due_at, sort_order, created_at) VALUES(?, ?, '', ?, ?)",
                (pid, ms_title, m_idx, now),
            )
            ms_id = int(m_cur.lastrowid)
            for t_idx, (t_title, subs) in enumerate(tasks_def):
                t_cur = conn.execute(
                    "INSERT INTO tasks(plan_id, milestone_id, category, title, priority, status, sort_order, created_at, updated_at) "
                    "VALUES(?, ?, '科研', ?, 'normal', 'todo', ?, ?, ?)",
                    (pid, ms_id, t_title, t_idx, now, now),
                )
                tid = int(t_cur.lastrowid)
                for s_idx, s_title in enumerate(subs):
                    conn.execute(
                        "INSERT INTO tasks(plan_id, milestone_id, parent_id, category, title, priority, status, sort_order, created_at, updated_at) "
                        "VALUES(?, ?, ?, '科研', ?, 'normal', 'todo', ?, ?, ?)",
                        (pid, ms_id, tid, s_title, s_idx, now, now),
                    )
        row = dict(conn.execute("SELECT * FROM plans WHERE id = ?", (pid,)).fetchone())
        tree = plans_routes.compute_plan_tree(conn, row)
    return {"ok": True, "item": tree}


_XRAY_RUNNER = r"""
import json, pathlib, sys
sys.path.insert(0, sys.argv[1])
import universal_gate_check as g
p = pathlib.Path(sys.argv[2])
labels = [("gate1","第 1 关 · 立项与找源"),("gate2","第 2 关 · 证据与台账"),("gate3a","第 3A 关 · 母语母稿"),("gate3b","第 3B 关 · 目标终稿"),("gate4","第 4 关 · 投稿放行")]
stages = []
for k, lbl in labels:
    ok, errs = g.check_paper(p, k)
    stages.append({"stage": k, "label": lbl, "passed": bool(ok), "violation_count": len(errs), "violations": errs[:30]})
print(json.dumps(stages, ensure_ascii=False))
""".strip()


@router.post("/inspect-dir")
def api_inspect_dir(req: InspectDirReq) -> dict[str, Any]:
    target = Path(req.path.strip()).expanduser()
    if not _is_safe_paper_dir(target):
        raise HTTPException(status_code=400, detail="请输入本机存在的合法论文文件夹路径（拒绝符号链接、目录联接与敏感目录）")
    sdir = _find_gate_scripts_dir()
    if sdir is None:
        raise HTTPException(status_code=503, detail="未检测到通用门控检查引擎（请确认 scripts/paper_gates/ 完整或已配置 LUMEN_GATE_SCRIPTS_DIR）")
    resolved = target.resolve()

    detected: dict[str, Any] = {"initialized": False, "title": "", "track": "", "track_name": "", "target_lang": "", "ethics_label": "", "metrics_count": 0, "citations_count": 0}
    state_p = resolved / "workflow_state.json"
    if state_p.is_file() and state_p.stat().st_size <= 262144:
        try:
            st_obj = json.loads(state_p.read_text(encoding="utf-8-sig"))
            if isinstance(st_obj, dict):
                tr_code = str(st_obj.get("track") or "")[:24]
                eth = str(st_obj.get("ethics_classification") or "")[:40]
                detected.update({
                    "initialized": True,
                    "title": str(st_obj.get("title") or "")[:160],
                    "track": tr_code,
                    "track_name": (_SUBTRACK_MAP.get(tr_code) or {}).get("name", tr_code),
                    "target_lang": str(st_obj.get("target_lang") or "")[:24],
                    "ethics_label": _ETHICS_LABELS.get(eth, eth),
                })
        except (OSError, json.JSONDecodeError):
            pass
    for fname, field, key in (("ledger.json", "metrics_count", "metrics"), ("citations_registry.json", "citations_count", "citations")):
        fp = resolved / fname
        if fp.is_file() and fp.stat().st_size <= 524288:
            try:
                obj = json.loads(fp.read_text(encoding="utf-8-sig"))
                val = obj.get(key) if isinstance(obj, dict) else None
                if isinstance(val, (dict, list)):
                    detected[field] = len(val)
            except (OSError, json.JSONDecodeError):
                pass

    env = {**os.environ, "PYTHONIOENCODING": "utf-8", "PYTHONUTF8": "1"}
    try:
        proc = subprocess.run(
            [_resolve_python_exe(), "-O", "-B", "-X", "utf8", "-c", _XRAY_RUNNER, str(sdir), str(resolved)],
            stdin=subprocess.DEVNULL, capture_output=True, text=True, encoding="utf-8", errors="replace",
            timeout=20, shell=False, env=env, creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
        )
    except subprocess.TimeoutExpired as exc:
        raise HTTPException(status_code=504, detail="论文目录体检超时（超过 20 秒）") from exc
    if proc.returncode != 0:
        raise HTTPException(status_code=500, detail=f"体检引擎执行异常（退出码 {proc.returncode}），请确认论文目录结构与权限正常")
    try:
        stages_out = json.loads(proc.stdout.strip())
    except json.JSONDecodeError as exc:
        raise HTTPException(status_code=500, detail="体检引擎输出解析失败") from exc

    highest_passed = ""
    for st in stages_out:
        if st.get("passed"): highest_passed = str(st.get("label") or "")
    all_passed = bool(stages_out) and all(bool(st.get("passed")) for st in stages_out)
    return {"ok": True, "path": str(resolved), "detected": detected, "all_passed": all_passed, "highest_passed": highest_passed or "尚未通过第 1 关", "stages": stages_out}


@router.get("/export-citations")
def api_export_citations(
    q: str = Query(default="", max_length=160),
    topic: str = Query(default="", max_length=80),
    exclude_preprints: bool = Query(default=False),
) -> dict[str, Any]:
    today = db.today_str()
    with db._LOCK, db.connect() as conn:
        rows = [dict(r) for r in conn.execute("SELECT * FROM feed_articles WHERE is_saved = 1 ORDER BY id DESC").fetchall()]
    tok, top_f = q.strip().lower(), topic.strip().lower()
    if top_f:
        rows = [r for r in rows if str(r.get("topic_name") or "").strip().lower() == top_f]
    if tok:
        rows = [
            r for r in rows
            if tok in f"{r.get('title','')} {r.get('authors','')} {r.get('venue','')} {r.get('doi','')} {r.get('topic_name','')} {r.get('note','')}".lower()
        ]
    rows = rows[:500]
    citations: list[dict[str, Any]] = []
    preprints_flagged, skipped = 0, 0
    for idx, r in enumerate(rows, start=1):
        doi = str(r.get("doi") or "").strip()
        raw_url = str(r.get("url") or "").strip()
        https_url = _upgrade_to_https(raw_url)
        is_pre = _is_preprint(doi, raw_url, str(r.get("source") or ""), str(r.get("venue") or ""))
        if is_pre and exclude_preprints:
            continue
        if not doi and not https_url:
            skipped += 1
            continue
        if is_pre:
            preprints_flagged += 1
        entry: dict[str, Any] = {
            "id": f"lumen_ref_{r['id'] or idx}",
            "title": str(r.get("title") or ""),
            "authors": str(r.get("authors") or ""),
            "venue": str(r.get("venue") or ""),
            "published_at": str(r.get("published_at") or ""),
            "credential_type": "doi" if doi else "official_url",
            "credential_value": doi if doi else https_url,
            "verified_by": f"lumen_{r.get('source') or 'saved'}",
            "quote_checked": False,
            "is_preprint": is_pre,
        }
        if not doi:
            entry["accessed_date"] = today
        if is_pre:
            entry["role"] = "background_only"
        if r.get("note"):
            entry["note"] = str(r["note"])
        citations.append(entry)
    return {
        "ok": True,
        "summary": {
            "total_matched": len(rows),
            "exported": len(citations),
            "preprints_flagged": preprints_flagged,
            "skipped_without_credential": skipped,
        },
        "registry": {
            "schema_version": "2.1",
            "allowed_credentials": ["doi", "pmid", "isbn", "standard_id", "archive_id", "official_url"],
            "citations": citations,
        },
    }
