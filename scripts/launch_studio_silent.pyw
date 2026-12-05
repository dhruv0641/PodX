"""Launch the local PodX Studio from a desktop shortcut without a console."""

import ctypes
import os
import subprocess
import sys
import time
import webbrowser
from pathlib import Path

from launch_studio import URL, is_server_ready


ROOT = Path(__file__).resolve().parent.parent
LOG_FILE = ROOT / "logs" / "podx-server.log"


def show_error(message: str) -> None:
    ctypes.windll.user32.MessageBoxW(None, message, "PodX Studio", 0x10)


def open_studio() -> None:
    if not webbrowser.open(URL, new=2):
        os.startfile(URL)


def main() -> None:
    if is_server_ready():
        open_studio()
        return

    LOG_FILE.parent.mkdir(parents=True, exist_ok=True)
    env = os.environ.copy()
    env["PYTHONPATH"] = str(ROOT)
    with LOG_FILE.open("a", encoding="utf-8") as log:
        server = subprocess.Popen(
            [
                sys.executable, "-m", "uvicorn", "backend.main:app",
                "--host", "127.0.0.1", "--port", "8001",
            ],
            cwd=ROOT,
            env=env,
            stdin=subprocess.DEVNULL,
            stdout=log,
            stderr=subprocess.STDOUT,
            creationflags=subprocess.CREATE_NO_WINDOW,
        )

    for _ in range(60):
        if is_server_ready():
            open_studio()
            return
        if server.poll() is not None:
            break
        time.sleep(0.5)

    show_error(f"PodX did not start. See the log at:\n{LOG_FILE}")


if __name__ == "__main__":
    try:
        main()
    except Exception as exc:
        show_error(f"PodX could not launch:\n{exc}\n\nLog: {LOG_FILE}")
