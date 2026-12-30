"""Cross-platform browser/console launcher for Lumen (Windows / macOS / Linux, IPv4 & IPv6)."""
from __future__ import annotations

import argparse
import os
import socket
import sys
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


def main() -> None:
    parser = argparse.ArgumentParser(description="Launch Lumen personal research & learning studio.")
    parser.add_argument("--host", default=os.environ.get("LUMEN_HOST", "127.0.0.1"))
    parser.add_argument("--port", type=int, default=int(os.environ.get("LUMEN_PORT", "8766")))
    parser.add_argument("--data-dir", default="", help="Override SQLite & backup storage directory.")
    parser.add_argument("--open-browser", action="store_true", help="Open default browser automatically.")
    args = parser.parse_args()

    if args.data_dir:
        os.environ["LUMEN_DATA_DIR"] = args.data_dir
    from backend import config, security
    from backend.main import app

    if not security.is_loopback_host(args.host):
        print(f"[ERROR] Refusing non-loopback --host {args.host!r}: Lumen is a local-first loopback studio.", file=sys.stderr)
        raise SystemExit(2)

    port = _pick_port(args.host, args.port)
    url = _format_url(args.host, port)
    print(f"Starting {config.APP_TITLE} v{config.APP_VERSION} at {url}")
    if args.open_browser:
        threading.Thread(target=lambda: (time.sleep(0.8), webbrowser.open(url)), daemon=True).start()
    uvicorn.run(app, host=args.host, port=port, log_level="info")


if __name__ == "__main__":
    main()
