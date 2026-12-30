#!/usr/bin/env python3
"""Headless Agent-First CLI for Lumen: deterministic, idempotent, --dry-run, --json & instant undo."""
from __future__ import annotations

import argparse
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
from typing import Any

ROOT = Path(__file__).resolve().parent
GATES_DIR = ROOT / "scripts" / "paper_gates"
for _stream in (sys.stdout, sys.stderr):
    if hasattr(_stream, "reconfigure"):
        try:
            _stream.reconfigure(encoding="utf-8", errors="replace")
        except Exception:
            pass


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


def _cmd_demo(args: argparse.Namespace) -> int:
    from backend import demo_seed
    if args.dry_run:
        return _emit({"ok": True, "dry_run": True, "lang": args.lang, "message": f"DRY-RUN: would seed sample workspace ({args.lang})"}, args.json)
    res = demo_seed.seed_demo_workspace(lang=args.lang, only_if_empty=not args.force)
    msg = f"Seeded demo workspace ({res.get('lang')})" if res.get("seeded") else "Skipped: workspace already contains tasks/plans (pass --force to add anyway)"
    return _emit({**res, "message": msg}, args.json)


def _cmd_tasks(args: argparse.Namespace) -> int:
    from fastapi import HTTPException
    from backend import db_core, tasks_routes
    if args.action == "list":
        with db_core._LOCK, db_core.connect() as conn:
            rows = [dict(r) for r in conn.execute("SELECT id, title, category, status, priority, due_at, repeat_rule FROM tasks ORDER BY id DESC LIMIT 50").fetchall()]
        return _emit({"ok": True, "count": len(rows), "items": rows, "message": f"Found {len(rows)} task(s)"}, args.json)
    if args.action == "add":
        title = (args.title or "").strip()
        if not title:
            return _err("MISSING_TITLE", "--title is required for tasks add", "Pass --title \"...\"", args.json, 2)
        if args.dry_run:
            return _emit({"ok": True, "dry_run": True, "would_create": {"title": title, "category": args.category, "priority": args.priority, "repeat_rule": args.repeat}, "message": f"DRY-RUN: would create task '{title}'"}, args.json)
        try:
            res = tasks_routes.api_create_task(tasks_routes.TaskCreateReq(
                title=title, category=args.category, priority=args.priority, due_at=args.due_at or "", repeat_rule=args.repeat or "",
            ))
        except (HTTPException, ValueError) as exc:
            detail = exc.detail if isinstance(exc, HTTPException) else str(exc)
            return _err("TASK_CREATE_FAILED", str(detail), "Check --title, --priority, and --repeat values.", args.json, 1)
        item = res["item"]
        return _emit({"ok": True, "id": item["id"], "item": item, "message": f"Created task #{item['id']}: {item['title']}"}, args.json)
    if args.action == "done":
        if not args.id:
            return _err("MISSING_ID", "--id is required for tasks done", "Pass --id <task_id>", args.json, 2)
        if args.dry_run:
            return _emit({"ok": True, "dry_run": True, "would_update": {"id": args.id, "status": "done"}, "message": f"DRY-RUN: would mark task #{args.id} done"}, args.json)
        try:
            res = tasks_routes.api_patch_task(args.id, tasks_routes.TaskPatchReq(status="done"))
        except HTTPException as exc:
            code = "NOT_FOUND" if exc.status_code == 404 else "TASK_UPDATE_FAILED"
            return _err(code, str(exc.detail), "Run `tasks list --json` to inspect IDs.", args.json, 1)
        return _emit({"ok": True, "id": args.id, "status": "done", "spawned": res.get("spawned"), "message": f"Marked task #{args.id} done"}, args.json)
    return _err("INVALID_ACTION", f"Unsupported tasks action: {args.action}", "", args.json, 2)


def _cmd_backup(args: argparse.Namespace) -> int:
    from fastapi import HTTPException
    from pydantic import ValidationError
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
        try:
            req = backup_routes.BackupRestoreReq(schema_version=raw.get("schema_version", 2), data=raw.get("data") or {})
            res = backup_routes.api_backup_import(req)
        except (HTTPException, ValidationError, ValueError) as exc:
            detail = exc.detail if isinstance(exc, HTTPException) else str(exc)
            return _err("BACKUP_RESTORE_FAILED", str(detail), "Verify backup schema_version, table keys, and foreign keys.", args.json, 1)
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
        return _run_tool("universal_gate_check.py", ["check", "--dir", args.dir, "--stage", args.gate], args.json, args.dry_run)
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
    if act == "fig-layout":
        if not args.png:
            return _err("MISSING_ARGS", "--png (image file or folder) is required for fig-layout", "", args.json, 2)
        return _run_tool("check_figure_layout.py", [args.png], args.json, args.dry_run)
    if act == "fig-refs":
        if not args.doc or not args.dir:
            return _err("MISSING_ARGS", "--doc (manuscript) and --dir (figures folder) are required for fig-refs", "", args.json, 2)
        return _run_tool("check_figure_ref_setdiff.py", ["--manuscript", args.doc, "--figures-dir", args.dir], args.json, args.dry_run)
    if act == "sync-check":
        if not args.ledger or not args.doc:
            return _err("MISSING_ARGS", "--ledger and --doc are required for sync-check", "", args.json, 2)
        return _run_tool("check_manuscript_consistency.py", ["--ledger", args.ledger, "--manuscript", args.doc], args.json, args.dry_run)
    if act == "publish-docx":
        if not args.tex or not args.out:
            return _err("MISSING_ARGS", "--tex and --out are required for publish-docx", "", args.json, 2)
        try:
            import docx  # noqa: F401
        except ImportError:
            return _err("MISSING_OPTIONAL_DEP", "python-docx is required for LaTeX -> Word sync", "Run: pip install -r requirements-publishing.txt", args.json, 2)
        if not args.dry_run and not shutil.which("pandoc"):
            return _err("MISSING_OPTIONAL_DEP", "pandoc binary is required for LaTeX -> Word sync", "Install Pandoc (https://pandoc.org/installing.html) and retry.", args.json, 2)
        cli_args = ["--tex", args.tex, "--out", args.out, "--lang", args.lang]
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

    p_sv = sub.add_parser("serve", help="Launch the local Lumen web studio (wrapper for run_hub.py).")
    p_sv.add_argument("--host", default=os.environ.get("LUMEN_HOST", "127.0.0.1"))
    p_sv.add_argument("--port", type=int, default=int(os.environ.get("LUMEN_PORT", "8766")))
    p_sv.add_argument("--demo", action="store_true", help="Launch in isolated demo mode with sample data.")
    p_sv.add_argument("--demo-lang", default="en", choices=("en", "zh"))
    p_sv.add_argument("--open-browser", action="store_true")

    p_dm = sub.add_parser("demo", help="Populate an idempotent sample workspace for instant evaluation.")
    p_dm.add_argument("action", choices=("seed",))
    p_dm.add_argument("--lang", default="en", choices=("en", "zh"))
    p_dm.add_argument("--force", action="store_true")
    p_dm.add_argument("--dry-run", action="store_true")
    p_dm.add_argument("--json", action="store_true")

    p_tk = sub.add_parser("tasks", help="List, add, or complete tasks headlessly.")
    p_tk.add_argument("action", choices=("list", "add", "done"))
    p_tk.add_argument("--title", default="")
    p_tk.add_argument("--category", default="Research")
    p_tk.add_argument("--priority", default="normal", choices=("low", "normal", "high", "urgent"))
    p_tk.add_argument("--due-at", default="")
    p_tk.add_argument("--repeat", default="", choices=("", "daily", "weekly", "monthly"))
    p_tk.add_argument("--id", type=int, default=0)
    p_tk.add_argument("--dry-run", action="store_true")
    p_tk.add_argument("--json", action="store_true")

    p_bk = sub.add_parser("backup", help="Export or restore lossless backups with automatic snapshot undo.")
    p_bk.add_argument("action", choices=("export", "restore"))
    p_bk.add_argument("--file", default="")
    p_bk.add_argument("--dry-run", action="store_true")
    p_bk.add_argument("--json", action="store_true")

    p_pp = sub.add_parser("paper", help="Universal 0-to-Publish, Citation Shield, Figure Audit & LaTeX-Word Sync.")
    p_pp.add_argument("action", choices=("init", "check", "cite-audit", "fig-audit", "fig-layout", "fig-refs", "sync-check", "publish-docx"))
    p_pp.add_argument("--dir", default="")
    p_pp.add_argument("--track", default="A1")
    p_pp.add_argument("--title", default="")
    p_pp.add_argument("--lang", default="en")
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
    if args.cmd == "serve":
        import run_hub
        sv_argv = ["--host", args.host, "--port", str(args.port)]
        if args.data_dir:
            sv_argv += ["--data-dir", args.data_dir]
        if args.demo:
            sv_argv += ["--demo", "--demo-lang", args.demo_lang]
        if args.open_browser:
            sv_argv.append("--open-browser")
        run_hub.main(sv_argv)
        return 0
    if args.cmd == "status":
        return _cmd_status(args)
    if args.cmd == "demo":
        return _cmd_demo(args)
    if args.cmd == "tasks":
        return _cmd_tasks(args)
    if args.cmd == "backup":
        return _cmd_backup(args)
    return _cmd_paper(args)


if __name__ == "__main__":
    raise SystemExit(main())
