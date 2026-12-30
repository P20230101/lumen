"""Native Windows Desktop Launcher for Lumen v1.0.0 (Main Window + Always-On-Top Mini Sticky Note)."""
from __future__ import annotations

import ctypes
import json
import os
import socket
import subprocess
import sys
import threading
import time
import urllib.request
from pathlib import Path

if sys.stdout is None:
    sys.stdout = open(os.devnull, "w", encoding="utf-8")
if sys.stderr is None:
    sys.stderr = open(os.devnull, "w", encoding="utf-8")

HOST = "127.0.0.1"
PREFERRED_PORT = 8766
ROOT = Path(__file__).resolve().parent
ICON_PATH = ROOT / "assets" / "research-hub-v2.ico"
_NO_PROXY = urllib.request.build_opener(urllib.request.ProxyHandler({}))


def _set_app_id() -> None:
    if sys.platform == "win32":
        try:
            ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID("Lumen.Desktop.v2")
        except Exception:
            pass


def _is_alive(port: int) -> bool:
    try:
        with _NO_PROXY.open(f"http://{HOST}:{port}/api/health", timeout=0.2) as resp:
            if resp.status != 200:
                return False
            data = json.loads(resp.read().decode("utf-8"))
            return data.get("app") == "research-hub-studio"
    except Exception:
        return False


def _pick_free_port() -> int:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
        s.bind((HOST, 0))
        return int(s.getsockname()[1])


def _start_server(port: int):
    if str(ROOT) not in sys.path:
        sys.path.insert(0, str(ROOT))
    import uvicorn
    from backend.main import app

    cfg = uvicorn.Config(app, host=HOST, port=port, log_level="warning", log_config=None)
    server = uvicorn.Server(cfg)
    threading.Thread(target=server.run, daemon=True).start()
    for _ in range(40):
        if _is_alive(port):
            return server
        time.sleep(0.15)
    return server


def _open_edge_fallback(url: str) -> None:
    profile_dir = ROOT / "data" / "edge_app_profile"
    profile_dir.mkdir(parents=True, exist_ok=True)
    for cand in (
        Path(r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe"),
        Path(r"C:\Program Files\Microsoft\Edge\Application\msedge.exe"),
    ):
        if cand.is_file():
            subprocess.Popen([str(cand), f"--app={url}", f"--user-data-dir={profile_dir}", "--window-size=1360,860"]).wait()
            return
    import webbrowser
    webbrowser.open(url)


def _apply_native_window_icon(title: str) -> None:
    """Bind custom .ico to Win32 titlebar and taskbar (replaces default Python icon)."""
    if sys.platform != "win32" or not ICON_PATH.is_file():
        return
    user32 = ctypes.windll.user32
    wm_seticon, image_icon, lr_load = 0x0080, 1, 0x0010
    h_big = user32.LoadImageW(None, str(ICON_PATH), image_icon, 48, 48, lr_load)
    h_small = user32.LoadImageW(None, str(ICON_PATH), image_icon, 16, 16, lr_load) or h_big
    for _ in range(30):
        hwnd = user32.FindWindowW(None, title)
        if hwnd:
            if h_small:
                user32.SendMessageW(hwnd, wm_seticon, 0, h_small)
            if h_big:
                user32.SendMessageW(hwnd, wm_seticon, 1, h_big)
            return
        time.sleep(0.15)


class _WindowBridge:
    def __init__(self, base_url: str):
        self._base_url = base_url
        self._mini_win = None

    def open_mini_note(self) -> dict[str, bool]:
        import webview

        if self._mini_win is not None:
            try:
                self._mini_win.restore()
                return {"ok": True}
            except Exception:
                self._mini_win = None
        mini_title = "Lumen · 便签"
        win = webview.create_window(
            title=mini_title,
            url=f"{self._base_url}?mode=mini",
            width=360,
            height=500,
            min_size=(300, 360),
            on_top=True,
            resizable=True,
        )
        def _on_closed():
            self._mini_win = None
        try:
            win.events.closed += _on_closed
        except Exception:
            pass
        self._mini_win = win
        threading.Thread(target=_apply_native_window_icon, args=(mini_title,), daemon=True).start()
        return {"ok": True}


def main() -> None:
    _set_app_id()
    mini_only = "--mini" in sys.argv
    port = PREFERRED_PORT
    server = None
    if not _is_alive(port):
        with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
            s.settimeout(0.2)
            if s.connect_ex((HOST, port)) == 0:
                port = _pick_free_port()
        server = _start_server(port)

    from backend.config import APP_TITLE

    base_url = f"http://{HOST}:{port}/"
    win_title = "Lumen · 便签" if mini_only else APP_TITLE
    try:
        import webview

        if mini_only:
            webview.create_window(
                title=win_title,
                url=f"{base_url}?mode=mini",
                width=360, height=500, min_size=(300, 360), on_top=True, resizable=True,
            )
        else:
            bridge = _WindowBridge(base_url)
            webview.create_window(
                title=win_title,
                url=base_url,
                width=1380, height=880, min_size=(960, 640), resizable=True, text_select=True,
                js_api=bridge,
            )
        start_kwargs = {"func": _apply_native_window_icon, "args": (win_title,)}
        if sys.platform == "win32":
            start_kwargs["gui"] = "edgechromium"
        webview.start(**start_kwargs)
    except Exception as exc:
        try:
            log_path = ROOT / "data" / "desktop_launch.log"
            log_path.parent.mkdir(parents=True, exist_ok=True)
            log_path.write_text(f"{exc!r}\n", encoding="utf-8")
        except OSError:
            pass
        _open_edge_fallback(f"{base_url}?mode=mini" if mini_only else base_url)
    finally:
        if server is not None:
            server.should_exit = True


if __name__ == "__main__":
    main()
