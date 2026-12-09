"""FFmpeg 调用、探测、缩略图与转码线程。"""
from __future__ import annotations

import hashlib
import json
import os
import re
import shlex
import shutil
import subprocess
import time
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from PySide6.QtCore import QThread, Signal

from .config import ENCODERS, RESOLUTIONS, VIDEO_EXTENSIONS

IS_WINDOWS = os.name == "nt"


def no_window_flags() -> int:
    """Windows 下隐藏控制台窗口，其他平台返回 0。"""
    return getattr(subprocess, "CREATE_NO_WINDOW", 0) if IS_WINDOWS else 0


def resolve_tool(value: str, fallback: str) -> str:
    value = (value or "").strip()
    if value and (Path(value).exists() or shutil.which(value)):
        return value
    found = shutil.which(fallback)
    return found or fallback


def tool_version(tool: str) -> str | None:
    try:
        proc = subprocess.run(
            [tool, "-version"],
            capture_output=True, text=True, timeout=8, check=False,
            creationflags=no_window_flags(),
        )
    except (OSError, subprocess.SubprocessError):
        return None
    if proc.returncode != 0 or not proc.stdout:
        return None
    first = proc.stdout.splitlines()[0].strip()
    match = re.search(r"(\d+\.\d+(?:\.\d+)?)", first)
    return match.group(1) if match else first


@dataclass
class VideoFile:
    path: Path
    size: int
    mtime: float

    @property
    def name(self) -> str:
        return self.path.name


def scan_videos(folder: str | Path) -> list[VideoFile]:
    if not str(folder or "").strip():
        return []
    directory = Path(folder).expanduser()
    if not directory.is_dir():
        return []
    videos: list[VideoFile] = []
    try:
        entries = list(directory.iterdir())
    except OSError:
        return []
    for entry in entries:
        try:
            if not entry.is_file() or entry.suffix.lower() not in VIDEO_EXTENSIONS:
                continue
            stat = entry.stat()
        except OSError:
            continue
        videos.append(VideoFile(entry, stat.st_size, stat.st_mtime))
    videos.sort(key=lambda v: v.mtime, reverse=True)
    return videos


# ---------------------------------------------------------------- 探测

_probe_cache: dict[tuple[str, float, int], dict[str, Any] | None] = {}


_DURATION_RE = re.compile(r"Duration:\s*(\d+):(\d+):(\d+(?:\.\d+)?)")
_RESOLUTION_RE = re.compile(r"Video:.*?(\d{2,5})x(\d{2,5})")
_AUDIO_RE = re.compile(r"^\s*Stream #\d+:\d+.*?: Audio:", re.MULTILINE)
_AUDIO_CODEC_RE = re.compile(r"Audio:\s*([A-Za-z0-9_]+)")


def _probe_with_ffmpeg(ffmpeg: str, path: Path) -> dict[str, Any] | None:
    """没有 ffprobe 时，从 `ffmpeg -i` 的 stderr 里解析基本信息。"""
    try:
        proc = subprocess.run(
            [ffmpeg, "-hide_banner", "-i", str(path)],
            capture_output=True, text=True, timeout=20, check=False,
            creationflags=no_window_flags(),
        )
    except (OSError, subprocess.SubprocessError):
        return None
    output = proc.stderr or ""
    match = _DURATION_RE.search(output)
    duration = 0.0
    if match:
        duration = int(match.group(1)) * 3600 + int(match.group(2)) * 60 + float(match.group(3))
    width = height = 0
    resolution = _RESOLUTION_RE.search(output)
    if resolution:
        width, height = int(resolution.group(1)), int(resolution.group(2))
    audio_codecs = _AUDIO_CODEC_RE.findall(output)
    if not duration and not width:
        return None
    return {
        "duration": duration,
        "width": width,
        "height": height,
        "audio_count": len(audio_codecs),
        "audio_codecs": audio_codecs,
    }


def probe_video(ffprobe: str, path: Path, ffmpeg: str = "") -> dict[str, Any] | None:
    try:
        stat = path.stat()
    except OSError:
        return None
    key = (str(path), stat.st_mtime, stat.st_size)
    if key in _probe_cache:
        return _probe_cache[key]

    info: dict[str, Any] | None = None
    try:
        proc = subprocess.run(
            [ffprobe, "-v", "error", "-print_format", "json",
             "-show_format", "-show_streams", str(path)],
            capture_output=True, text=True, timeout=20, check=False,
            creationflags=no_window_flags(),
        )
        if proc.returncode == 0 and proc.stdout.strip():
            data = json.loads(proc.stdout)
            streams = data.get("streams") or []
            video_streams = [s for s in streams if s.get("codec_type") == "video"]
            audio_streams = [s for s in streams if s.get("codec_type") == "audio"]
            duration = 0.0
            try:
                duration = float((data.get("format") or {}).get("duration") or 0.0)
            except (TypeError, ValueError):
                duration = 0.0
            if duration <= 0 and video_streams:
                try:
                    duration = float(video_streams[0].get("duration") or 0.0)
                except (TypeError, ValueError):
                    duration = 0.0
            width = int(video_streams[0].get("width") or 0) if video_streams else 0
            height = int(video_streams[0].get("height") or 0) if video_streams else 0
            info = {
                "duration": duration,
                "width": width,
                "height": height,
                "audio_count": len(audio_streams),
                "audio_codecs": [s.get("codec_name") for s in audio_streams],
            }
    except (OSError, subprocess.SubprocessError, json.JSONDecodeError):
        info = None

    if info is None and ffmpeg:
        info = _probe_with_ffmpeg(ffmpeg, path)

    _probe_cache[key] = info
    return info


def make_thumbnail(ffmpeg: str, src: Path, dst: Path, duration: float = 0.0,
                   proc_holder: list | None = None) -> bool:
    seek = 0.5 if duration <= 0 else min(max(duration * 0.15, 0.5), 5.0)
    cmd = [
        ffmpeg, "-hide_banner", "-loglevel", "error", "-y",
        "-ss", f"{seek:.3f}", "-i", str(src),
        "-frames:v", "1", "-vf", "scale=320:-2", "-q:v", "4", str(dst),
    ]
    try:
        proc = subprocess.Popen(
            cmd, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
            creationflags=no_window_flags(),
        )
    except OSError:
        return False
    if proc_holder is not None:
        proc_holder[0] = proc
    try:
        code = proc.wait(timeout=25)
    except subprocess.TimeoutExpired:
        proc.kill()
        proc.wait()
        return False
    finally:
        if proc_holder is not None:
            proc_holder[0] = None
    return code == 0 and dst.exists() and dst.stat().st_size > 0


# ---------------------------------------------------------------- 命令拼装

_NVENC_PRESETS = {"veryfast": "p1", "fast": "p2", "medium": "p4", "slow": "p6"}


def sanitize_filename(text: str) -> str:
    cleaned = re.sub(r'[\\/:*?"<>|\x00-\x1f]', "_", text).strip(" .")
    return cleaned or "output"


def build_encoder_args(profile: dict[str, Any], source_width: int = 0) -> list[str]:
    if not profile.get("video"):
        return []

    enc_id = profile.get("encoder", "qsv_hevc")
    enc = ENCODERS.get(enc_id) or ENCODERS["qsv_hevc"]
    quality = str(int(profile.get("quality", 23)))
    preset = profile.get("preset", "veryfast")
    kind = enc["kind"]

    args: list[str] = []
    if kind == "qsv":
        args += ["-init_hw_device", "qsv=hw", "-c:v", enc["codec"],
                 "-global_quality", quality, "-preset", preset]
    elif kind == "nvenc":
        args += ["-c:v", enc["codec"], "-rc", "vbr", "-cq", quality,
                 "-preset", _NVENC_PRESETS.get(preset, "p4")]
    else:
        args += ["-c:v", enc["codec"], "-crf", quality, "-preset", preset]

    width = (RESOLUTIONS.get(profile.get("resolution", "source")) or {}).get("width")
    if width and (source_width <= 0 or source_width > width):
        args += ["-vf", f"scale={width}:-2"]
    return args


def build_command(
    ffmpeg: str,
    profile: dict[str, Any],
    src: Path,
    dst: Path,
    info: dict[str, Any] | None = None,
) -> list[str]:
    info = info or {}
    audio_tracks = [int(t) for t in profile.get("audio_tracks") or []]
    merge = bool(profile.get("merge_audio")) and len(audio_tracks) > 1

    cmd = [ffmpeg, "-hide_banner", "-y", "-i", str(src)]

    if profile.get("video"):
        cmd += ["-map", "0:v:0"]

    if merge:
        inputs = "".join(f"[0:a:{t - 1}]" for t in audio_tracks)
        cmd += [
            "-filter_complex",
            f"{inputs}amix=inputs={len(audio_tracks)}:duration=first:dropout_transition=2[aout]",
            "-map", "[aout]",
        ]
    else:
        for track in audio_tracks:
            cmd += ["-map", f"0:a:{track - 1}"]

    cmd += build_encoder_args(profile, int(info.get("width") or 0))

    if audio_tracks:
        if not merge and not profile.get("video") and len(audio_tracks) == 1:
            cmd += ["-c:a", "copy"]
        else:
            cmd += ["-c:a", "aac", "-b:a", "192k"]

    if dst.suffix.lower() in {".mp4", ".mov"} and \
            (profile.get("encoder") in {"qsv_hevc", "nvenc_hevc", "libx265"}):
        cmd += ["-tag:v", "hvc1"]

    cmd += [str(a) for a in profile.get("extra_args") or []]
    cmd += ["-progress", "pipe:1", "-nostats", str(dst)]
    return cmd


def output_path(src: Path, profile_name: str, profile: dict[str, Any], out_dir: Path) -> Path:
    ext = sanitize_filename(str(profile.get("ext") or "mp4")).lstrip(".")
    candidate = out_dir / f"{src.stem}_{sanitize_filename(profile_name)}.{ext}"
    if not candidate.exists():
        return candidate
    for index in range(1, 1000):
        alt = candidate.with_name(f"{candidate.stem} ({index}){candidate.suffix}")
        if not alt.exists():
            return alt
    return candidate


# ---------------------------------------------------------------- 格式化

def format_duration(seconds: float) -> str:
    if not seconds or seconds <= 0:
        return "--:--"
    seconds = round(seconds)
    hours, rest = divmod(seconds, 3600)
    minutes, secs = divmod(rest, 60)
    if hours:
        return f"{hours}:{minutes:02d}:{secs:02d}"
    return f"{minutes:02d}:{secs:02d}"


def format_size(num: int) -> str:
    value = float(num)
    for unit in ("B", "KB", "MB", "GB", "TB"):
        if value < 1024 or unit == "TB":
            return f"{value:.0f} {unit}" if unit == "B" else f"{value:.1f} {unit}"
        value /= 1024
    return f"{value:.1f} TB"


def format_command(cmd: list[str]) -> str:
    return subprocess.list2cmdline(cmd) if IS_WINDOWS else shlex.join(cmd)


# ---------------------------------------------------------------- 转码线程

class TranscodeWorker(QThread):
    jobStarted = Signal(int, int, str)
    progress = Signal(float, str, str)
    logLine = Signal(str)
    jobFinished = Signal(int, bool, str, str)
    allFinished = Signal(int, int, int)

    def __init__(
        self,
        job_list: list[tuple[Path, Path, dict[str, Any]]],
        ffmpeg: str,
        ffprobe: str,
        delete_source: bool,
        parent=None,
    ) -> None:
        super().__init__(parent)
        self.jobs = job_list
        self.ffmpeg = ffmpeg
        self.ffprobe = ffprobe
        self.delete_source = delete_source
        self._cancel = False
        self._proc: subprocess.Popen | None = None

    def cancel(self) -> None:
        self._cancel = True
        proc = self._proc
        if proc and proc.poll() is None:
            try:
                proc.terminate()
            except OSError:
                pass

    # -- 主循环 ------------------------------------------------
    def run(self) -> None:
        ok = failed = deleted = 0
        total = len(self.jobs)

        for index, (src, dst, profile) in enumerate(self.jobs):
            if self._cancel:
                self.logLine.emit("已取消剩余任务")
                break
            self.jobStarted.emit(index + 1, total, src.name)
            success, message = self._transcode(src, dst, profile, index + 1)

            if success:
                ok += 1
                if self.delete_source:
                    try:
                        src.unlink()
                        deleted += 1
                        self.logLine.emit(f"已删除源文件: {src.name}")
                    except OSError as exc:
                        self.logLine.emit(f"删除源文件失败: {exc}")
            else:
                failed += 1
            self.jobFinished.emit(index + 1, success, message, str(dst))

        self.allFinished.emit(ok, failed, deleted)

    # -- 单个任务 ----------------------------------------------
    def _transcode(
        self, src: Path, dst: Path, profile: dict[str, Any], index: int
    ) -> tuple[bool, str]:
        info = probe_video(self.ffprobe, src, self.ffmpeg)
        duration = float((info or {}).get("duration") or 0.0)
        cmd = build_command(self.ffmpeg, profile, src, dst, info)

        self.logLine.emit(f"执行: {format_command(cmd)}")
        try:
            self._proc = subprocess.Popen(
                cmd,
                stdout=subprocess.PIPE,
                stderr=subprocess.STDOUT,
                text=True,
                encoding="utf-8",
                errors="replace",
                bufsize=1,
                creationflags=no_window_flags(),
            )
        except OSError as exc:
            self.logLine.emit(f"无法启动 FFmpeg: {exc}")
            return False, str(exc)

        tail: list[str] = []
        speed = ""
        last_emit = 0.0
        cancelled = False

        stdout = self._proc.stdout
        if stdout is not None:
            for raw in stdout:
                if self._cancel:
                    cancelled = True
                    self.cancel()
                line = raw.strip()
                if not line:
                    continue
                if line.startswith(("frame=", "fps=", "bitrate=", "total_size=",
                                    "out_time", "dup_frames=", "drop_frames=",
                                    "stream_", "packet=", "progress=")):
                    if line.startswith("speed="):
                        speed = line.split("=", 1)[1].strip()
                    elif line.startswith(("out_time_us=", "out_time_ms=")) and duration > 0:
                        value = line.split("=", 1)[1].strip()
                        if value.isdigit():
                            done = int(value) / 1_000_000.0
                            percent = min(max(done / duration * 100.0, 0.0), 100.0)
                            now = time.monotonic()
                            if now - last_emit > 0.12 or percent >= 100:
                                last_emit = now
                                eta = "--"
                                try:
                                    factor = float(speed.rstrip("x")) if speed else 0.0
                                except ValueError:
                                    factor = 0.0
                                if factor > 0:
                                    eta = format_duration(max(duration - done, 0) / factor)
                                self.progress.emit(percent, speed or "--", eta)
                    continue

                tail.append(line)
                if len(tail) > 30:
                    tail.pop(0)
                self.logLine.emit(line)
            stdout.close()

        code = self._proc.wait()
        self._proc = None

        if cancelled or self._cancel:
            self.logLine.emit(f"任务已取消: {src.name}")
            _remove_partial(dst)
            return False, "已取消"

        if code != 0:
            detail = tail[-1] if tail else f"FFmpeg 退出码 {code}"
            self.logLine.emit(f"转码失败: {detail}")
            _remove_partial(dst)
            return False, detail

        self.progress.emit(100.0, speed or "--", "00:00")
        try:
            stat = src.stat()
            os.utime(dst, (stat.st_atime, stat.st_mtime))
        except OSError:
            pass
        self.logLine.emit(f"完成: {dst.name} ({format_size(dst.stat().st_size)})")
        return True, str(dst)


def _remove_partial(path: Path) -> None:
    try:
        if path.exists() and path.stat().st_size >= 0:
            path.unlink()
    except OSError:
        pass


class ThumbnailWorker(QThread):
    """后台顺序生成缩略图并探测信息，避免阻塞界面。"""

    ready = Signal(str, object)  # path, QImage
    infoReady = Signal(str, object)  # path, dict | None

    def __init__(self, ffmpeg: str, ffprobe: str, items: list[VideoFile], cache_dir: Path, parent=None):
        super().__init__(parent)
        self.ffmpeg = ffmpeg
        self.ffprobe = ffprobe
        self.items = list(items)
        self.cache_dir = cache_dir
        self._cancel = False
        self._proc_holder: list = [None]

    def cancel(self) -> None:
        self._cancel = True
        proc = self._proc_holder[0]
        if proc is not None and proc.poll() is None:
            try:
                proc.terminate()
            except OSError:
                pass

    def run(self) -> None:
        from PySide6.QtGui import QImage

        for item in self.items:
            if self._cancel:
                return
            info = probe_video(self.ffprobe, item.path, self.ffmpeg)
            self.infoReady.emit(str(item.path), info)
            if self._cancel:
                return

            duration = float((info or {}).get("duration") or 0.0)
            digest = hashlib.md5(
                f"{item.path}|{item.mtime}|{item.size}".encode()).hexdigest()[:12]
            target = self.cache_dir / f"thumb_{digest}.jpg"
            if not target.exists() and not make_thumbnail(
                    self.ffmpeg, item.path, target, duration, self._proc_holder):
                continue
            image = QImage(str(target))
            if not image.isNull():
                self.ready.emit(str(item.path), image)
