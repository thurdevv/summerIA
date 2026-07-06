from __future__ import annotations

import os
import shutil
import socket
import subprocess
import sys
import threading
import time
import webbrowser
from pathlib import Path

import uvicorn

from src.server.app import app

HOST = "127.0.0.1"

EDGE_PATHS = [
    r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe",
    r"C:\Program Files\Microsoft\Edge\Application\msedge.exe",
]


def _find_free_port() -> int:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
        s.bind((HOST, 0))
        return s.getsockname()[1]


def _wait_until_up(port: int, timeout: float = 8.0) -> bool:
    deadline = time.time() + timeout
    while time.time() < deadline:
        try:
            with socket.create_connection((HOST, port), timeout=0.3):
                return True
        except OSError:
            time.sleep(0.1)
    return False


def _open_edge_app(url: str) -> bool:
    """Abre o app numa janela do Edge sem chrome/menus (modo --app).
    Retorna True se conseguiu, False caso contrário."""
    edge = shutil.which("msedge")
    if not edge:
        for candidate in EDGE_PATHS:
            if Path(candidate).exists():
                edge = candidate
                break
    if not edge:
        return False
    try:
        user_data = Path(os.getenv("LOCALAPPDATA", str(Path.home()))) / "Summer" / "edge_profile"
        user_data.mkdir(parents=True, exist_ok=True)
        subprocess.Popen(
            [
                edge,
                f"--app={url}",
                f"--user-data-dir={user_data}",
                "--no-first-run",
                "--no-default-browser-check",
                "--window-size=1400,900",
            ],
            creationflags=getattr(subprocess, "CREATE_NEW_PROCESS_GROUP", 0),
        )
        return True
    except Exception:
        return False


def _start_uvicorn(port: int) -> threading.Thread:
    def run():
        config = uvicorn.Config(
            app,
            host=HOST,
            port=port,
            log_level="warning",
            access_log=False,
            ws_ping_interval=None,
        )
        server = uvicorn.Server(config)
        server.run()

    thread = threading.Thread(target=run, daemon=True)
    thread.start()
    return thread


def main() -> None:
    port = _find_free_port()
    url = f"http://{HOST}:{port}/"

    print(f"[summer] iniciando servidor em {url}")
    _start_uvicorn(port)

    if not _wait_until_up(port):
        print("[summer] servidor não respondeu a tempo", file=sys.stderr)
        sys.exit(1)

    if not _open_edge_app(url):
        print("[summer] Edge não encontrado — abrindo no navegador padrão.")
        webbrowser.open(url)

    print("[summer] janela aberta. Feche o app para encerrar.")
    try:
        while True:
            time.sleep(1)
    except KeyboardInterrupt:
        print("\n[summer] encerrando.")


if __name__ == "__main__":
    main()
