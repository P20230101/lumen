"""Configuration and strict path-safety helpers for Research Hub Studio."""
from __future__ import annotations

from datetime import datetime, timezone
import os
from pathlib import Path
import stat
import sys

APP_VERSION = "1.1.1"
APP_TITLE = "Lumen"
DEFAULT_HOST = os.environ.get("LUMEN_HOST", "127.0.0.1").strip() or "127.0.0.1"
DEFAULT_PORT = int(os.environ.get("LUMEN_PORT", "8766") or "8766")
SERVER_BOOT_ID = datetime.now(timezone.utc).strftime("%Y%m%d%H%M%S")

IS_FROZEN = bool(getattr(sys, "frozen", False))
if IS_FROZEN:
    HUB_ROOT = Path(getattr(sys, "_MEIPASS", Path(sys.executable).resolve().parent)).resolve()
    APP_BASE_DIR = Path(sys.executable).resolve().parent
else:
    HUB_ROOT = Path(__file__).resolve().parents[1]
    APP_BASE_DIR = HUB_ROOT

_ENV_DATA_DIR = os.environ.get("LUMEN_DATA_DIR", "").strip()
_ENV_DB_PATH = os.environ.get("LUMEN_DB_PATH", "").strip()
DATA_DIR = Path(_ENV_DATA_DIR).expanduser().resolve() if _ENV_DATA_DIR else (APP_BASE_DIR / "data")
DB_PATH = Path(_ENV_DB_PATH).expanduser().resolve() if _ENV_DB_PATH else (DATA_DIR / "hub.sqlite3")
FRONTEND_DIR = HUB_ROOT / "frontend"

SENSITIVE_DIR_PARTS = frozenset({
    ".ssh", ".gnupg", ".aws", ".kube", ".azure", ".gcp",
})
_EXTRA_FORBIDDEN = frozenset(
    p.strip().lower() for p in os.environ.get("LUMEN_EXTRA_FORBIDDEN_DIRS", "").split(",") if p.strip()
)
FORBIDDEN_DIR_PARTS = SENSITIVE_DIR_PARTS | _EXTRA_FORBIDDEN

EXCLUDED_SCAN_DIRS = frozenset({
    ".git", "__pycache__", "node_modules", ".venv", "venv",
    ".pytest_cache", "dist", "build", "backups", ".backups",
})
ALLOWED_SEARCH_EXTS = frozenset({
    ".md", ".txt", ".pdf", ".docx", ".xlsx", ".csv", ".json", ".yaml", ".yml",
    ".tex", ".bib", ".py", ".r", ".m", ".ipynb", ".pptx", ".png", ".svg",
})
ATMOSPHERE_PRESETS = [
    {
        "id": "glacier", "label": "冰川蓝", "accent": "#2563eb",
        "dot_grad": "linear-gradient(135deg, #a78bfa 0%, #60a5fa 100%)",
        "light_mode": "mist", "atm_hue": 222, "atm_span": 26, "atm_sat": 58, "atm_alpha": 52, "light_angle": 315,
    },
    {
        "id": "aurora", "label": "极光青", "accent": "#0d9488",
        "dot_grad": "linear-gradient(135deg, #60a5fa 0%, #2dd4bf 100%)",
        "light_mode": "aurora", "atm_hue": 176, "atm_span": 28, "atm_sat": 56, "atm_alpha": 50, "light_angle": 295,
    },
    {
        "id": "nebula", "label": "星云紫", "accent": "#6d28d9",
        "dot_grad": "linear-gradient(135deg, #f472b6 0%, #8b5cf6 100%)",
        "light_mode": "mist", "atm_hue": 268, "atm_span": 32, "atm_sat": 54, "atm_alpha": 52, "light_angle": 330,
    },
    {
        "id": "dawn", "label": "晨曦暖", "accent": "#c25e1a",
        "dot_grad": "linear-gradient(135deg, #fb923c 0%, #86efac 100%)",
        "light_mode": "skylight", "atm_hue": 28, "atm_span": 28, "atm_sat": 58, "atm_alpha": 50, "light_angle": 40,
    },
    {
        "id": "sunset", "label": "日落海", "accent": "#c94a4a",
        "dot_grad": "linear-gradient(135deg, #fb7185 0%, #60a5fa 100%)",
        "light_mode": "aurora", "atm_hue": 8, "atm_span": 36, "atm_sat": 56, "atm_alpha": 50, "light_angle": 20,
    },
    {
        "id": "mint", "label": "薄荷晴湾", "accent": "#15803d",
        "dot_grad": "linear-gradient(135deg, #34d399 0%, #38bdf8 100%)",
        "light_mode": "skylight", "atm_hue": 152, "atm_span": 24, "atm_sat": 54, "atm_alpha": 48, "light_angle": 320,
    },
]


def is_safe_subpath(candidate: Path, base: Path) -> bool:
    """Return True iff `candidate` resolves within `base`."""
    try:
        c_res = candidate.resolve()
        b_res = base.resolve()
        return c_res == b_res or b_res in c_res.parents
    except OSError:
        return False


def is_link_or_junction(path: Path) -> bool:
    """Return True if path is a symlink, Windows directory junction, or reparse point."""
    try:
        if path.is_symlink():
            return True
        is_junc = getattr(os.path, "isjunction", None)
        if callable(is_junc) and is_junc(path):
            return True
        st = os.lstat(path)
        attrs = getattr(st, "st_file_attributes", 0)
        reparse = getattr(stat, "FILE_ATTRIBUTE_REPARSE_POINT", 0x0400)
        return bool(attrs & reparse)
    except OSError:
        return True


def has_symlink_component(path: Path, stop_at: Path) -> bool:
    """Walk every path component using lexical normalization (never resolve()) to catch symlinks/junctions."""
    if not path.is_absolute():
        return True
    cur = Path(os.path.abspath(str(path)))
    stop = Path(os.path.abspath(str(stop_at))) if stop_at.is_absolute() else Path(cur.anchor or "/")
    while True:
        if is_link_or_junction(cur):
            return True
        if cur == stop or cur.parent == cur:
            return False
        cur = cur.parent


def is_sensitive_or_os_root(path: Path) -> bool:
    """Reject OS root folders, system directories, and standard credential dot-directories."""
    try:
        res = path.resolve()
    except OSError:
        return True
    if res == res.parent:
        return True
    parts_low = {p.lower() for p in res.parts}
    if parts_low & FORBIDDEN_DIR_PARTS:
        return True
    posix_low = res.as_posix().lower().rstrip("/")
    if posix_low in {"/etc", "/private/etc", "/proc", "/sys", "/dev", "/root", "/var/run", "/private/var/run"}:
        return True
    if len(res.parts) >= 2 and res.parts[1].lower() in {
        "windows", "system32", "program files", "program files (x86)", "programdata",
    }:
        return True
    return False
