# -*- mode: python ; coding: utf-8 -*-
"""PyInstaller --onedir build spec for Lumen standalone portable releases (Windows / macOS / Linux)."""
from pathlib import Path
import sys

ROOT = Path(SPECPATH).resolve().parent
icon_file = ROOT / "assets" / "research-hub.ico"
exe_icon = str(icon_file) if (sys.platform == "win32" and icon_file.is_file()) else None

datas = [
    (str(ROOT / "frontend"), "frontend"),
    (str(ROOT / "docs" / "writing_base"), "docs/writing_base"),
    (str(ROOT / "scripts" / "paper_gates"), "scripts/paper_gates"),
    (str(ROOT / "assets"), "assets"),
]

hiddenimports = [
    "uvicorn.logging",
    "uvicorn.loops",
    "uvicorn.loops.auto",
    "uvicorn.protocols",
    "uvicorn.protocols.http",
    "uvicorn.protocols.http.auto",
    "uvicorn.protocols.websockets",
    "uvicorn.protocols.websockets.auto",
    "uvicorn.lifespan",
    "uvicorn.lifespan.on",
    "backend",
    "backend.main",
    "backend.config",
    "backend.db_core",
    "backend.security",
    "backend.tasks_routes",
    "backend.plans_routes",
    "backend.feed_routes",
    "backend.search_routes",
    "backend.prefs_routes",
    "backend.backup_routes",
    "backend.demo_seed",
    "backend.workflow_routes",
    "backend.workflow_catalog",
]

a = Analysis(
    [str(ROOT / "run_hub.py")],
    pathex=[str(ROOT)],
    binaries=[],
    datas=datas,
    hiddenimports=hiddenimports,
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    excludes=["pytest", "tkinter", "matplotlib", "numpy", "scipy", "PIL"],
    noarchive=False,
)
pyz = PYZ(a.pure)
exe = EXE(
    pyz,
    a.scripts,
    [],
    exclude_binaries=True,
    name="Lumen",
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=False,
    console=True,
    icon=exe_icon,
)
coll = COLLECT(
    exe,
    a.binaries,
    a.datas,
    strip=False,
    upx=False,
    name="Lumen",
)
