#!/usr/bin/env python3
"""Cross-platform deterministic verification gate for Lumen (Windows / macOS / Linux / CI)."""
from __future__ import annotations

import os
from pathlib import Path
import re
import shutil
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[1]
MAX_LINES = 400

CDN_RE = re.compile(
    r"unpkg\.com|cdn\.jsdelivr|cdnjs\.cloudflare\.com|cdn\.tailwindcss\.com|"
    r"fonts\.googleapis|fonts\.gstatic\.com|ajax\.googleapis\.com|cdn\.bootcdn\.net|esm\.sh",
    re.IGNORECASE,
)
EXT_LOAD_RE = re.compile(
    r"<script[^>]+src=[\"']https?://|<link[^>]+href=[\"']https?://|@import\s+url\([\"']?https?://",
    re.IGNORECASE,
)
PERSONAL_PATH_RE = re.compile(
    r"[A-Za-z]:\\Workspace\\|C:\\Users\\Administrator\\|(?<![A-Za-z0-9_])\.dsh(?![A-Za-z0-9_-])|\u7834\u7532",
    re.IGNORECASE,
)
PRIVATE_TERMS_RE = re.compile(
    r"mechanics-studio-v4|00_\u5de5\u4f5c\u53f0|PA12|MatchID|SHTB|\u8bba\u65873B|nbu-academic"
)
STALE_CONSORT_RE = re.compile(r"CONSORT\s*2010", re.IGNORECASE)


def _iter_files(dirs: tuple[str, ...], exts: set[str], include_root_exts: set[str] | None = None) -> list[Path]:
    out: list[Path] = []
    for d in dirs:
        base = ROOT / d
        if not base.is_dir():
            continue
        for p in base.rglob("*"):
            if not p.is_file() or "vendor" in p.parts or "__pycache__" in p.parts or ".git" in p.parts:
                continue
            if p.suffix.lower() in exts:
                out.append(p)
    if include_root_exts:
        for p in ROOT.iterdir():
            if p.is_file() and p.suffix.lower() in include_root_exts:
                out.append(p)
    return sorted(set(out))


def _step_pytest() -> None:
    print("[1/6] Running unit + acceptance + security pytest suites...")
    rc = subprocess.call([sys.executable, "-B", "-m", "pytest", "-p", "no:cacheprovider", "tests", "-q"], cwd=str(ROOT))
    if rc != 0:
        sys.exit(rc)


def _step_line_ceiling() -> None:
    print(f"[2/6] Checking <= {MAX_LINES}-line ceiling...")
    files = _iter_files(("backend", "frontend", "tests", "scripts"), {".py", ".js", ".css", ".html", ".ps1"}, {".py", ".pyw"})
    over = []
    for p in files:
        n = len(p.read_text(encoding="utf-8", errors="replace").splitlines())
        if n > MAX_LINES:
            over.append(f"{p.relative_to(ROOT).as_posix()} ({n})")
    if over:
        print(f"[FAIL] Line limit >{MAX_LINES} exceeded: {', '.join(over)}")
        sys.exit(1)
    print(f"      PASS ({len(files)} source/test/script files <= {MAX_LINES} lines)")


def _step_offline_and_hygiene() -> None:
    print("[3/6] Checking zero external CDN, zero personal path/private leaks & docs integrity...")
    cdn_files = _iter_files(("backend", "frontend", "design-system", "docs"), {".py", ".js", ".html", ".htm", ".css", ".md"}, {".py", ".pyw"})
    for p in cdn_files:
        txt = p.read_text(encoding="utf-8", errors="replace")
        if CDN_RE.search(txt):
            print(f"[FAIL] Forbidden external CDN in {p.relative_to(ROOT).as_posix()}")
            sys.exit(1)

    fe_assets = _iter_files(("frontend",), {".html", ".htm", ".js", ".css"})
    for p in fe_assets:
        if EXT_LOAD_RE.search(p.read_text(encoding="utf-8", errors="replace")):
            print(f"[FAIL] External HTTP(S) asset load in {p.relative_to(ROOT).as_posix()}")
            sys.exit(1)

    # Personal path & private term scan (exempt self-definition & negative test fixture)
    exempt_private = {"scripts/check.py", "tests/acceptance/test_universal_workflow_bridge.py"}
    scan_files = _iter_files(
        ("backend", "frontend", "design-system", "docs", "KNOWLEDGE", "skills", "scripts", ".agents"),
        {".py", ".js", ".html", ".htm", ".css", ".md", ".ps1"},
        {".py", ".pyw", ".md"},
    )
    for p in scan_files:
        rel = p.relative_to(ROOT).as_posix()
        txt = p.read_text(encoding="utf-8", errors="replace")
        if rel != "scripts/check.py" and PERSONAL_PATH_RE.search(txt):
            print(f"[FAIL] Personal local path or private bridge token leaked in {rel}")
            sys.exit(1)
        if rel not in exempt_private and PRIVATE_TERMS_RE.search(txt):
            print(f"[FAIL] Cross-project private term leaked in {rel}")
            sys.exit(1)

    for req_dir in (ROOT / "docs", ROOT / "docs" / "writing_base", ROOT / "docs" / "writing_base" / "journals"):
        if not req_dir.is_dir():
            print(f"[FAIL] Missing required directory: {req_dir.relative_to(ROOT).as_posix()}")
            sys.exit(1)

    for req_file in ("LICENSE", "SECURITY.md", "CONTRIBUTING.md", "CODE_OF_CONDUCT.md", "README.md", "README_ZH.md", "pyproject.toml"):
        if not (ROOT / req_file).is_file():
            print(f"[FAIL] Missing open-source governance file: {req_file}")
            sys.exit(1)

    consort_files = _iter_files(("backend", "frontend", "docs"), {".py", ".js", ".html", ".htm", ".css", ".md"})
    for p in consort_files:
        if STALE_CONSORT_RE.search(p.read_text(encoding="utf-8", errors="replace")):
            print(f"[FAIL] Outdated CONSORT 2010 reference in {p.relative_to(ROOT).as_posix()}")
            sys.exit(1)
    print("      PASS (0 external CDN, 0 personal/private leaks, open-source files & docs verified)")


def _step_js_syntax() -> None:
    print("[4/6] Checking frontend ES-module JS syntax (node --check)...")
    node = shutil.which("node")
    if not node:
        print("      [WARN] node not found; skipping JS syntax check.")
        return
    js_files = _iter_files(("frontend",), {".js"})
    for p in js_files:
        rc = subprocess.call([node, "--check", str(p)], cwd=str(ROOT))
        if rc != 0:
            print(f"[FAIL] JS syntax error in {p.relative_to(ROOT).as_posix()}")
            sys.exit(rc)
    print(f"      PASS ({len(js_files)} JS modules verified)")


def _step_optional_project_kit() -> None:
    print("[5/6] Checking optional project-kit archive health...")
    pk = os.environ.get("PROJECT_KIT_SCRIPT", "").strip()
    if pk and Path(pk).is_file():
        ps = shutil.which("pwsh") or shutil.which("powershell")
        if ps:
            rc = subprocess.call([ps, "-NoProfile", "-File", pk, "check", str(ROOT)])
            if rc != 0:
                sys.exit(rc)
            return
    required = ("AGENTS.md", "PROJECT.md", "TASKS.md", "DECISIONS.md", "HANDOFF.md", "CHANGELOG.md", "VISION.md")
    missing = [f for f in required if not (ROOT / f).is_file()]
    if missing:
        print(f"[FAIL] Missing maintenance governance docs: {', '.join(missing)}")
        sys.exit(1)
    print("      PASS (all core maintenance docs present)")


def _step_cleanup() -> None:
    print("[6/6] Cleaning temporary pytest cache...")
    for p in ROOT.rglob(".pytest_cache"):
        if p.is_dir():
            shutil.rmtree(p, ignore_errors=True)


def main() -> int:
    _step_pytest()
    _step_line_ceiling()
    _step_offline_and_hygiene()
    _step_js_syntax()
    _step_optional_project_kit()
    _step_cleanup()
    print("ALL LUMEN ENGINEERING GATES PASSED (exit 0)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
