"""Cross-platform browser/console launcher for Lumen (source + PyInstaller portable binary)."""
from __future__ import annotations

import argparse
import multiprocessing
import os
from pathlib import Path
import socket
import sys
import tempfile
import threading
import time
import webbrowser

import uvicorn


def _pick_port(host: str, preferred: int) -> int:
    infos = socket.getaddrinfo(host, preferred, type=socket.SOCK_STREAM)
    af = infos[0][0]
    with socket.socket(af, socket.SOCK_STREAM) as s:
        s.settimeout(0.2)
        if s.connect_ex(infos[0][4]) != 0:
            return preferred
    bind_infos = socket.getaddrinfo(host, 0, af, socket.SOCK_STREAM)
    with socket.socket(af, socket.SOCK_STREAM) as s:
        s.bind(bind_infos[0][4])
        return int(s.getsockname()[1])


def _format_url(host: str, port: int) -> str:
    display_host = f"[{host}]" if ":" in host and not host.startswith("[") else host
    return f"http://{display_host}:{port}/"


def _run_smoke_test() -> int:
    with tempfile.TemporaryDirectory(prefix="lumen_smoke_") as td:
        os.environ["LUMEN_DATA_DIR"] = td
        from backend import config, demo_seed
        from backend.main import api_health, app
        assert api_health()["ok"] is True
        assert (config.FRONTEND_DIR / "index.html").is_file(), "index.html missing"
        assert (config.FRONTEND_DIR / "vendor" / "vue.global.prod.js").is_file(), "offline vue missing"
        assert (config.HUB_ROOT / "scripts" / "paper_gates" / "universal_gate_check.py").is_file(), "paper_gates missing"
        seeded = demo_seed.seed_demo_workspace(lang="en", only_if_empty=True)
        assert seeded.get("seeded") is True, "demo seed failed"
        route_paths = {getattr(r, "path", "") for r in app.routes}
        assert {"/api/health", "/vendor/vue.global.prod.js", "/", "/static"}.issubset(route_paths), f"missing core routes: {route_paths}"
        assert len(app.routes) >= 10, f"expected >=10 routes/routers, got {len(app.routes)}"
        print(f"SMOKE_TEST_OK Lumen v{config.APP_VERSION} frozen={config.IS_FROZEN} hub_root={config.HUB_ROOT}")
        return 0


def main(argv: list[str] | None = None) -> None:
    multiprocessing.freeze_support()
    for _stream in (sys.stdout, sys.stderr):
        if hasattr(_stream, "reconfigure"):
            try:
                _stream.reconfigure(encoding="utf-8", errors="replace")
            except Exception:
                pass
    is_frozen = bool(getattr(sys, "frozen", False))
    parser = argparse.ArgumentParser(description="Launch Lumen personal research & learning studio.")
    parser.add_argument("--host", default=os.environ.get("LUMEN_HOST", "127.0.0.1"))
    parser.add_argument("--port", type=int, default=int(os.environ.get("LUMEN_PORT", "8766")))
    parser.add_argument("--data-dir", default="", help="Override SQLite & backup storage directory.")
    parser.add_argument("--demo", action="store_true", help="Launch in isolated demo mode pre-populated with sample data.")
    parser.add_argument("--demo-lang", default="en", choices=("en", "zh"), help="Language for --demo sample data.")
    parser.add_argument("--open-browser", action="store_true", help="Open default browser automatically.")
    parser.add_argument("--no-browser", action="store_true", help="Do not auto-open browser (even in frozen portable mode).")
    parser.add_argument("--smoke-test", action="store_true", help="Run self-contained startup & asset smoke test and exit.")
    args = parser.parse_args(argv)

    if args.smoke_test:
        raise SystemExit(_run_smoke_test())

    base_dir = Path(sys.executable).resolve().parent if is_frozen else Path(__file__).resolve().parent
    if args.demo and not args.data_dir:
        os.environ["LUMEN_DATA_DIR"] = str(base_dir / "data" / "demo_sandbox")
    elif args.data_dir:
        os.environ["LUMEN_DATA_DIR"] = args.data_dir

    from backend import config, demo_seed, security
    from backend.main import app

    if not security.is_loopback_host(args.host):
        print(f"[ERROR] Refusing non-loopback --host {args.host!r}: Lumen is a local-first loopback studio.", file=sys.stderr)
        raise SystemExit(2)

    if args.demo:
        res = demo_seed.seed_demo_workspace(lang=args.demo_lang, only_if_empty=True)
        tag = "seeded fresh demo workspace" if res.get("seeded") else "reusing existing demo sandbox"
        print(f"[DEMO] {tag} at {config.DATA_DIR}")

    port = _pick_port(args.host, args.port)
    url = _format_url(args.host, port)
    print(f"Starting {config.APP_TITLE} v{config.APP_VERSION} at {url}")
    print(f"Data directory: {config.DATA_DIR}")
    print("Press Ctrl+C or close this window to stop Lumen safely.")
    should_open = (args.open_browser or is_frozen) and not args.no_browser
    if should_open:
        threading.Thread(target=lambda: (time.sleep(0.8), webbrowser.open(url)), daemon=True).start()
    uvicorn.run(app, host=args.host, port=port, log_level="info")


if __name__ == "__main__":
    main()
