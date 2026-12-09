"""跨平台桌面通知：Windows 气泡 / Linux notify-send / macOS osascript。"""
from __future__ import annotations

import contextlib
import os
import shutil
import subprocess

from .media import no_window_flags


def notify(title: str, message: str) -> None:
    with contextlib.suppress(Exception):
        # 通知永远不该影响主流程
        if os.name == "nt":
            _notify_windows(title, message)
        elif os.uname().sysname == "Darwin":
            _notify_macos(title, message)
        else:
            _notify_linux(title, message)


def _notify_linux(title: str, message: str) -> None:
    tool = shutil.which("notify-send")
    if not tool:
        return
    subprocess.run(
        [tool, "-a", "VideoTransfer", "-t", "5000", title, message],
        stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=5, check=False,
    )


def _notify_macos(title: str, message: str) -> None:
    script = f'display notification {message!r} with title {title!r}'
    subprocess.run(["osascript", "-e", script], stdout=subprocess.DEVNULL,
                   stderr=subprocess.DEVNULL, timeout=5, check=False)


def _notify_windows(title: str, message: str) -> None:
    def esc(text: str) -> str:
        return text.replace("'", "''")
    ps = f"""
    Add-Type -AssemblyName System.Windows.Forms
    $n = New-Object System.Windows.Forms.NotifyIcon
    $n.Icon = [System.Drawing.SystemIcons]::Information
    $n.BalloonTipTitle = '{esc(title)}'
    $n.BalloonTipText = '{esc(message)}'
    $n.Visible = $true
    $n.ShowBalloonTip(5000)
    Start-Sleep -Milliseconds 500
    $n.Dispose()
    """
    subprocess.run(
        ["powershell", "-NoProfile", "-Command", ps],
        stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
        timeout=10, creationflags=no_window_flags(), check=False,
    )
