"""跨平台快捷方式 / 启动器生成。"""
from __future__ import annotations

import base64
import os
import shlex
import subprocess
import sys
import tempfile
from pathlib import Path

from PySide6.QtCore import QStandardPaths

from .config import APP_DIR, Config
from .media import no_window_flags, sanitize_filename
from .theme import app_icon


def _desktop_dir() -> Path:
    location = QStandardPaths.writableLocation(QStandardPaths.DesktopLocation)
    if location:
        return Path(location)
    config = Path.home() / ".config" / "user-dirs.dirs"
    if config.exists():
        try:
            for line in config.read_text(encoding="utf-8").splitlines():
                if line.startswith("XDG_DESKTOP_DIR="):
                    value = line.split("=", 1)[1].strip().strip('"')
                    value = value.replace("$HOME", str(Path.home()))
                    if value:
                        return Path(value)
        except OSError:
            pass
    for name in ("Desktop", "桌面"):
        candidate = Path.home() / name
        if candidate.is_dir():
            return candidate
    return Path.home()


def _icon_path() -> Path:
    suffix = "ico" if os.name == "nt" else "png"
    image_format = "ICO" if os.name == "nt" else "PNG"
    candidates = [APP_DIR / ".cache", Path(tempfile.gettempdir()) / "video-transfer-cache"]
    for base in candidates:
        try:
            base.mkdir(parents=True, exist_ok=True)
            target = base / f"video-transfer.{suffix}"
            if not target.exists() and not app_icon().pixmap(256, 256).save(
                    str(target), image_format):
                continue
            return target
        except OSError:
            continue
    return Path(tempfile.gettempdir()) / f"video-transfer.{suffix}"


def _python_launcher() -> Path:
    executable = Path(sys.executable)
    if os.name == "nt":
        pythonw = executable.with_name("pythonw.exe")
        if pythonw.exists():
            return pythonw
    return executable


def _launch_command(profile: str) -> list[str]:
    if getattr(sys, "frozen", False):
        return [str(Path(sys.executable).resolve()), "--profile", profile, "--quick"]
    return [str(_python_launcher()), str(APP_DIR / "main.py"),
            "--profile", profile, "--quick"]


def create_shortcuts(config: Config) -> list[Path]:
    created: list[Path] = []
    for name, data in config.profiles.items():
        desc = data.get("desc") or f"运行「{name}」流程"
        created.extend(_create_one(name, desc))
    return created


def _create_one(name: str, desc: str) -> list[Path]:
    if os.name == "nt":
        return _create_windows(name, desc)
    if sys.platform == "darwin":
        return _create_macos(name, desc)
    return _create_linux(name, desc)


def _create_linux(name: str, desc: str) -> list[Path]:
    exec_parts = _launch_command(name)
    exec_line = " ".join(shlex.quote(part) for part in exec_parts)
    entry = (
        "[Desktop Entry]\n"
        "Type=Application\n"
        f"Name=VideoTransfer · {name}\n"
        f"Comment={desc}\n"
        f"Exec={exec_line}\n"
        f"Path={APP_DIR}\n"
        f"Icon={_icon_path()}\n"
        "Terminal=false\n"
        "Categories=AudioVideo;Video;\n"
        "StartupWMClass=VideoTransfer\n"
    )
    slug = "".join(ch if ch.isalnum() or ch in "-_" else "_" for ch in name)
    targets = [Path.home() / ".local" / "share" / "applications" / f"video-transfer-{slug}.desktop"]
    desktop = _desktop_dir()
    if desktop != Path.home():
        targets.append(desktop / f"VideoTransfer - {sanitize_filename(name)}.desktop")
    created = []
    for target in targets:
        try:
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_text(entry, encoding="utf-8")
            target.chmod(0o755)
            created.append(target)
        except OSError:
            continue
    return created


def _create_macos(name: str, desc: str) -> list[Path]:
    exec_line = " ".join(shlex.quote(part) for part in _launch_command(name))
    command = (
        "#!/bin/bash\n"
        f"cd {shlex.quote(str(APP_DIR))}\n"
        f"exec {exec_line}\n"
    )
    target = _desktop_dir() / f"VideoTransfer - {sanitize_filename(name)}.command"
    try:
        target.write_text(command, encoding="utf-8")
        target.chmod(0o755)
        return [target]
    except OSError:
        return []


def _create_windows(name: str, desc: str) -> list[Path]:
    desktop = _desktop_dir()
    target = desktop / f"VideoTransfer - {sanitize_filename(name)}.lnk"
    if getattr(sys, "frozen", False):
        executable = Path(sys.executable).resolve()
        args = f'--profile "{name}" --quick'
    else:
        executable = _python_launcher()
        args = f'"{APP_DIR / "main.py"}" --profile "{name}" --quick'

    def b64(text: str) -> str:
        return base64.b64encode(text.encode("utf-8")).decode("utf-8")

    ps = f"""
    $shell = New-Object -ComObject WScript.Shell
    $sc = $shell.CreateShortcut([Text.Encoding]::UTF8.GetString([Convert]::FromBase64String('{b64(str(target))}')))
    $sc.TargetPath = [Text.Encoding]::UTF8.GetString([Convert]::FromBase64String('{b64(str(executable))}'))
    $sc.Arguments = [Text.Encoding]::UTF8.GetString([Convert]::FromBase64String('{b64(args)}'))
    $sc.WorkingDirectory = [Text.Encoding]::UTF8.GetString([Convert]::FromBase64String('{b64(str(APP_DIR))}'))
    $sc.Description = [Text.Encoding]::UTF8.GetString([Convert]::FromBase64String('{b64(desc)}'))
    $sc.IconLocation = [Text.Encoding]::UTF8.GetString([Convert]::FromBase64String('{b64(str(_icon_path()))}'))
    $sc.Save()
    """
    try:
        proc = subprocess.run(
            ["powershell", "-NoProfile", "-ExecutionPolicy", "Bypass", "-Command", ps],
            capture_output=True, timeout=30, creationflags=no_window_flags(), check=False,
        )
    except (OSError, subprocess.SubprocessError):
        return []
    return [target] if proc.returncode == 0 and target.exists() else []
