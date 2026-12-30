#!/usr/bin/env python3
"""Headless Agent-First CLI for Lumen: deterministic, idempotent, --dry-run, --json & instant undo."""
from __future__ import annotations

import argparse
import json
import os
from pathlib import Path
import subprocess
import sys
from typing import Any

ROOT = Path(__file__).resolve().parent
GATES_DIR = ROOT / "scripts" / "paper_gates"


def _emit(payload: dict[str, Any], as_json: bool) -> int:
    if as_json:
        print(json.dumps(payload, ensure_ascii=False, indent=2))
    else:
        tag = "PASS" if payload.get("ok") else "FAIL"
        msg = payload.get("message") or payload.get("detail") or payload.get("code") or ""
        print(f"[{tag}] {msg}")
    return 0 if payload.get("ok") else int(payload.get("exit_code") or 1)


def _err(code: str, detail: str, fix_hint: str = "", as_json: bool = False, exit_code: int = 1) -> int:
    return _emit({"ok": False, "code": code, "detail": detail, "fix_hint": fix_hint, "exit_code": exit_code}, as_json)


def _run_tool(script_name: str, extra_args: list[str], as_json: bool, dry_run: bool = False) -> int:
    sp = GATES_DIR / script_name
    if not sp.is_file():
        return _err("MISSING_GATE_SCRIPT", f"Bundled script not found: {script_name}", "Verify scripts/paper_gates/.", as_json, 2)
    if dry_run:
        return _emit({"ok": True, "dry_run": True, "command": [sys.executable, "-B", sp.as_posix(), *extra_args], "message": f"DRY-RUN: would execute {script_name}"}, as_json)
    proc = subprocess.run([sys.executable, "-B", str(sp), *extra_args], capture_output=True, text=True, encoding="utf-8", errors="replace")
    ok = proc.returncode == 0
    return _emit({
        "ok": ok,
        "code": "OK" if ok else "TOOL_FAILED",
        "exit_code": proc.returncode,
        "script": script_name,
        "stdout": proc.stdout.strip()[-4000:],
        "stderr": proc.stderr.strip()[-1500:],
        "message": f"{script_name} exited {proc.returncode}",
    }, as_json)


def _cmd_status(args: argparse.Namespace) -> int:
    from backend import config, db_core
    with db_core._LOCK, db_core.connect() as conn:
        tasks_n = conn.execute("SELECT COUNT(*) FROM tasks").fetchone()[0]
        plans_n = conn.execute("SELECT COUNT(*) FROM plans").fetchone()[0]
        saved_n = conn.execute("SELECT COUNT(*) FROM feed_articles WHERE is_saved = 1").fetchone()[0]
    bundled = sorted(p.name for p in GATES_DIR.glob("*.py")) if GATES_DIR.is_dir() else []
    return _emit({
        "ok": True,
        "app": config.APP_TITLE,
        "version": config.APP_VERSION,
        "db_path": config.DB_PATH.as_posix(),
        "counts": {"tasks": tasks_n, "plans": plans_n, "saved_articles": saved_n},
        "bundled_publishing_tools": bundled,
        "message": f"{config.APP_TITLE} v{config.APP_VERSION} ready ({tasks_n} tasks, {plans_n} plans, {len(bundled)} publishing tools)",
    }, args.json)


def _cmd_tasks(args: argparse.Namespace) -> int:
    from backend import db_core
    if args.action == "list":
        with db_core._LOCK, db_core.connect() as conn:
            rows = [dict(r) for r in conn.execute("SELECT id, title, status, priority, due_at FROM tasks ORDER BY id DESC LIMIT 50").fetchall()]
        return _emit({"ok": True, "count": len(rows), "items": rows, "message": f"Found {len(rows)} task(s)"}, args.json)
    if args.action == "add":
        title = (args.title or "").strip()
        if not title:
            return _err("MISSING_TITLE", "--title is required for tasks add", "Pass --title \"...\"", args.json, 2)
        if args.dry_run:
            return _emit({"ok": True, "dry_run": True, "would_create": {"title": title, "priority": args.priority}, "message": f"DRY-RUN: would create task '{title}'"}, args.json)
        now = db_core.now_iso()
        with db_core._LOCK, db_core.connect() as conn:
            cur = conn.execute(
                "INSERT INTO tasks(title, category, priority, status, due_at, created_at, updated_at) VALUES(?, '通用', ?, 'todo', ?, ?, ?)",
                (title, args.priority, args.due_at or "", now, now),
            )
            tid = int(cur.lastrowid)
        return _emit({"ok": True, "id": tid, "title": title, "message": f"Created task #{tid}: {title}"}, args.json)
    if args.action == "done":
        if not args.id:
            return _err("MISSING_ID", "--id is required for tasks done", "Pass --id <task_id>", args.json, 2)
        if args.dry_run:
            return _emit({"ok": True, "dry_run": True, "would_update": {"id": args.id, "status": "done"}, "message": f"DRY-RUN: would mark task #{args.id} done"}, args.json)
        with db_core._LOCK, db_core.connect() as conn:
            cur = conn.execute("UPDATE tasks SET status = 'done', updated_at = ? WHERE id = ?", (db_core.now_iso(), args.id))
            if cur.rowcount == 0:
                return _err("NOT_FOUND", f"Task #{args.id} not found", "Run `tasks list --json` to inspect IDs.", args.json, 1)
        return _emit({"ok": True, "id": args.id, "status": "done", "message": f"Marked task #{args.id} done"}, args.json)
    return _err("INVALID_ACTION", f"Unsupported tasks action: {args.action}", "", args.json, 2)


def _cmd_backup(args: argparse.Namespace) -> int:
    from backend import backup_routes
    if args.action == "export":
        payload = backup_routes.api_backup_export()
        if args.dry_run:
            summary = {k: len(v) for k, v in payload["data"].items()}
            return _emit({"ok": True, "dry_run": True, "counts": summary, "message": f"DRY-RUN: would export backup ({summary})"}, args.json)
        if not args.file:
            return _err("MISSING_FILE", "--file is required for backup export", "Pass --file backup.json", args.json, 2)
        out_p = Path(args.file).expanduser().resolve()
        out_p.parent.mkdir(parents=True, exist_ok=True)
        out_p.write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        return _emit({"ok": True, "file": out_p.as_posix(), "message": f"Exported lossless backup to {out_p.name}"}, args.json)
    if args.action == "restore":
        if not args.file or not Path(args.file).is_file():
            return _err("MISSING_FILE", "Valid --file backup JSON is required", "Pass --file <backup.json>", args.json, 2)
        try:
            raw = json.loads(Path(args.file).read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError) as exc:
            return _err("INVALID_JSON", f"Failed to parse backup JSON: {exc}", "Verify the backup file is valid UTF-8 JSON.", args.json, 2)
        if args.dry_run:
            counts = {k: len(v) for k, v in (raw.get("data") or {}).items() if isinstance(v, list)}
            return _emit({"ok": True, "dry_run": True, "schema_version": raw.get("schema_version"), "counts": counts, "message": "DRY-RUN: backup JSON parsed cleanly"}, args.json)
        req = backup_routes.BackupRestoreReq(schema_version=raw.get("schema_version", 2), data=raw.get("data") or {})
        res = backup_routes.api_backup_import(req)
        return _emit({"ok": True, **res, "message": f"Restored backup (safety snapshot: {res.get('safety_snapshot')})"}, args.json)
    return _err("INVALID_ACTION", f"Unsupported backup action: {args.action}", "", args.json, 2)


def _cmd_paper(args: argparse.Namespace) -> int:
    act = args.action
    if act == "init":
        if not args.dir or not args.title:
            return _err("MISSING_ARGS", "--dir and --title are required", "Pass --dir <path> --track A1 --title \"...\"", args.json, 2)
        return _run_tool("universal_paper_init.py", ["init", "--dir", args.dir, "--track", args.track, "--title", args.title, "--lang", args.lang, "--target-lang", args.target_lang], args.json, args.dry_run)
    if act == "check":
        if not args.dir:
            return _err("MISSING_ARGS", "--dir is required for paper check", "", args.json, 2)
        return _run_tool("universal_gate_check.py", ["--dir", args.dir, "--gate", args.gate], args.json, args.dry_run)
    if act == "cite-audit":
        if not args.bib:
            return _err("MISSING_ARGS", "--bib is required for paper cite-audit", "", args.json, 2)
        return _run_tool("cite_index_shield.py", ["audit", "--bib", args.bib], args.json, args.dry_run)
    if act == "fig-audit":
        if not args.png:
            return _err("MISSING_ARGS", "--png is required for paper fig-audit", "", args.json, 2)
        cli_args = ["--audit", args.png]
        if args.ledger:
            cli_args += ["--ledger", args.ledger]
        if args.write_sidecar:
            cli_args.append("--write-sidecar")
        if args.dry_run:
            cli_args.append("--dry-run")
        return _run_tool("universal_figure_kit.py", cli_args, args.json, False)
    if act == "sync-check":
        if not args.ledger or not args.doc:
            return _err("MISSING_ARGS", "--ledger and --doc are required for sync-check", "", args.json, 2)
        return _run_tool("check_manuscript_consistency.py", ["--ledger", args.ledger, "--doc", args.doc], args.json, args.dry_run)
    if act == "publish-docx":
        if not args.tex or not args.out:
            return _err("MISSING_ARGS", "--tex and --out are required for publish-docx", "", args.json, 2)
        try:
            import docx  # noqa: F401
        except ImportError:
            return _err("MISSING_OPTIONAL_DEP", "python-docx is required for LaTeX -> Word sync", "Run: pip install -r requirements-publishing.txt", args.json, 2)
        cli_args = ["--tex", args.tex, "--out", args.out]
        if args.bib:
            cli_args += ["--bib", args.bib]
        return _run_tool("tex_to_synced_docx.py", cli_args, args.json, args.dry_run)
    return _err("INVALID_ACTION", f"Unsupported paper action: {act}", "", args.json, 2)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Lumen Headless Agent-First CLI (deterministic, --dry-run, --json).")
    parser.add_argument("--data-dir", default="", help="Override SQLite data directory.")
    sub = parser.add_subparsers(dest="cmd", required=True)

    p_st = sub.add_parser("status", help="Show studio health, counts & bundled publishing tools.")
    p_st.add_argument("--json", action="store_true")

    p_tk = sub.add_parser("tasks", help="List, add, or complete tasks headlessly.")
    p_tk.add_argument("action", choices=("list", "add", "done"))
    p_tk.add_argument("--title", default="")
    p_tk.add_argument("--priority", default="normal", choices=("low", "normal", "high", "urgent"))
    p_tk.add_argument("--due-at", default="")
    p_tk.add_argument("--id", type=int, default=0)
    p_tk.add_argument("--dry-run", action="store_true")
    p_tk.add_argument("--json", action="store_true")

    p_bk = sub.add_parser("backup", help="Export or restore lossless backups with automatic snapshot undo.")
    p_bk.add_argument("action", choices=("export", "restore"))
    p_bk.add_argument("--file", default="")
    p_bk.add_argument("--dry-run", action="store_true")
    p_bk.add_argument("--json", action="store_true")

    p_pp = sub.add_parser("paper", help="Universal 0-to-Publish, Citation Shield, Figure Audit & LaTeX-Word Sync.")
    p_pp.add_argument("action", choices=("init", "check", "cite-audit", "fig-audit", "sync-check", "publish-docx"))
    p_pp.add_argument("--dir", default="")
    p_pp.add_argument("--track", default="A1")
    p_pp.add_argument("--title", default="")
    p_pp.add_argument("--lang", default="zh")
    p_pp.add_argument("--target-lang", default="en")
    p_pp.add_argument("--gate", default="gate1")
    p_pp.add_argument("--bib", default="")
    p_pp.add_argument("--png", default="")
    p_pp.add_argument("--ledger", default="")
    p_pp.add_argument("--doc", default="")
    p_pp.add_argument("--tex", default="")
    p_pp.add_argument("--out", default="")
    p_pp.add_argument("--write-sidecar", action="store_true")
    p_pp.add_argument("--dry-run", action="store_true")
    p_pp.add_argument("--json", action="store_true")

    args = parser.parse_args(argv)
    if args.data_dir:
        os.environ["LUMEN_DATA_DIR"] = args.data_dir
    if args.cmd == "status":
        return _cmd_status(args)
    if args.cmd == "tasks":
        return _cmd_tasks(args)
    if args.cmd == "backup":
        return _cmd_backup(args)
    return _cmd_paper(args)


if __name__ == "__main__":
    raise SystemExit(main())
