"""Allowlisted desktop launches for the explicitly configured local bridge."""

import os
from pathlib import Path
import re
import subprocess
from time import perf_counter, time


APP_NAMES = {
    "notepad": "Notepad",
    "calculator": "Calculator",
    "paint": "Paint",
    "explorer": "File Explorer",
    "cmd": "Command Prompt",
    "powershell": "PowerShell",
    "taskmgr": "Task Manager",
}
APP_EXECUTABLES = {
    "notepad": "notepad.exe",
    "calculator": "calc.exe",
    "paint": "mspaint.exe",
    "explorer": "explorer.exe",
    "cmd": "cmd.exe",
    "powershell": "WindowsPowerShell\\v1.0\\powershell.exe",
    "taskmgr": "taskmgr.exe",
}
APP_ALIASES = {
    "calc": "calculator",
    "कैलकुलेटर": "calculator",
    "नोटपैड": "notepad",
    "पेंट": "paint",
    "file explorer": "explorer",
    "command prompt": "cmd",
    "task manager": "taskmgr",
}
APP_PATTERN = r"notepad|calculator|calc|paint|explorer|file\s+explorer|cmd|command\s+prompt|powershell|taskmgr|task\s+manager|नोटपैड|कैलकुलेटर|पेंट"
OPEN_REQUEST = re.compile(
    rf"(?:(?:open|launch|start|खोलो|खोलें|खोलिए|kholo|khol)\s+(?P<app>{APP_PATTERN})|(?P<app_after>{APP_PATTERN})\s+(?:open|launch|kholo|खोलो|खोलें|खोलिए))",
    re.I,
)


def desktop_action(message: str) -> dict | None:
    text = re.sub(r"^\s*(?:sarala|sarla|सरला)[,\s]+", "", message, flags=re.IGNORECASE)
    match = OPEN_REQUEST.fullmatch(text.strip().rstrip(".!?।"))
    if not match:
        return None
    raw_app = " ".join((match["app"] or match["app_after"]).lower().split())
    app = APP_ALIASES.get(raw_app, raw_app)
    if app not in APP_NAMES:
        return None
    return {
        "kind": "desktop_launch",
        "app": app,
        "name": f"Open {APP_NAMES[app]}",
        "status": "awaiting_permission",
        "created_at": int(time() * 1000),
    }


def launch_desktop_app(app: str) -> dict:
    start = perf_counter()
    executable = APP_EXECUTABLES.get(app)
    if os.name != "nt" or not executable:
        raise ValueError("This application is unavailable on this computer.")
    system_root = os.environ.get("SystemRoot")
    if not system_root:
        raise OSError("Windows system directory is unavailable.")
    path = Path(system_root) / "System32" / executable
    if not path.exists():
        path = Path(system_root) / executable
    child = subprocess.Popen([str(path)], cwd=str(path.parent), close_fds=True)
    try:
        exit_code = child.wait(timeout=0.5)
    except subprocess.TimeoutExpired:
        exit_code = None
    if exit_code not in (None, 0):
        raise OSError(f"The app launcher exited with code {exit_code}.")
    return {
        "status": "launched",
        "message": f"Windows {'started the process' if exit_code is None else 'accepted the launch request'} for {APP_NAMES[app]}.",
        "duration_ms": round((perf_counter() - start) * 1000),
    }
