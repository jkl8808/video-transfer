"""配置读写、默认值与旧版 config.json 迁移。"""
from __future__ import annotations

import copy
import json
import os
import re
import sys
from pathlib import Path
from typing import Any

if getattr(sys, "frozen", False):
    # PyInstaller 打包后，配置和日志放在 exe 所在目录
    APP_DIR = Path(sys.executable).resolve().parent
else:
    APP_DIR = Path(__file__).resolve().parents[1]
CONFIG_PATH = APP_DIR / "config.json"

# ---------------------------------------------------------------- 编码器 / 分辨率

ENCODERS: dict[str, dict[str, str]] = {
    "qsv_h264": {"label": "Intel QSV · H.264", "codec": "h264_qsv", "kind": "qsv"},
    "qsv_hevc": {"label": "Intel QSV · HEVC", "codec": "hevc_qsv", "kind": "qsv"},
    "nvenc_h264": {"label": "NVIDIA NVENC · H.264", "codec": "h264_nvenc", "kind": "nvenc"},
    "nvenc_hevc": {"label": "NVIDIA NVENC · HEVC", "codec": "hevc_nvenc", "kind": "nvenc"},
    "libx264": {"label": "CPU 软压 · H.264 (x264)", "codec": "libx264", "kind": "cpu"},
    "libx265": {"label": "CPU 软压 · HEVC (x265)", "codec": "libx265", "kind": "cpu"},
}

RESOLUTIONS: dict[str, dict[str, Any]] = {
    "source": {"label": "原始分辨率", "width": None},
    "1080p": {"label": "1080p · 1920×1080", "width": 1920},
    "2k": {"label": "2K · 2560×1440", "width": 2560},
    "4k": {"label": "4K · 3840×2160", "width": 3840},
    "720p": {"label": "720p · 1280×720", "width": 1280},
}

PRESETS = ["veryfast", "fast", "medium", "slow"]

DEFAULT_TRACK_LABELS = {
    "1": "全局声音",
    "2": "游戏声音",
    "3": "通用声音",
    "4": "语音声音",
    "5": "麦克风",
    "6": "直播声音",
}

# 旧版把编码器/分辨率存成中文标签，这里做反向映射
_LEGACY_ENCODERS = {
    "Intel QSV (H.264)": "qsv_h264",
    "Intel QSV (HEVC/H.265)": "qsv_hevc",
    "NVIDIA NVENC (H.264)": "nvenc_h264",
    "NVIDIA NVENC (H.265)": "nvenc_hevc",
    "CPU x264 (软压)": "libx264",
    "CPU x265 (软压)": "libx265",
}
_LEGACY_RESOLUTIONS = {
    "原始分辨率": "source",
    "1080p (1920x1080)": "1080p",
    "2K (2560x1440)": "2k",
    "4K (3840x2160)": "4k",
    "720p (1280x720)": "720p",
}

VIDEO_EXTENSIONS = {".mp4", ".mkv", ".mov", ".ts", ".flv", ".avi", ".webm", ".m4v", ".wmv"}


def _profile(
    desc: str,
    *,
    video: bool = True,
    audio: list[int] | None = None,
    merge: bool = False,
    ext: str = "mp4",
    encoder: str = "qsv_hevc",
    resolution: str = "source",
    quality: int = 23,
    preset: str = "veryfast",
    extra: list[str] | None = None,
) -> dict[str, Any]:
    return {
        "desc": desc,
        "video": video,
        "map_video": "0:v:0" if video else None,
        "audio_tracks": list(audio or []),
        "merge_audio": merge,
        "ext": ext,
        "encoder": encoder,
        "resolution": resolution,
        "quality": quality,
        "preset": preset,
        "extra_args": list(extra or []),
        "ffmpeg_args": [],
    }


DEFAULT_PROFILES: dict[str, dict[str, Any]] = {
    "1080p 标准": _profile(
        "H.265 1080p，平衡画质与体积", audio=[1], encoder="qsv_hevc",
        resolution="1080p", quality=27, preset="veryfast",
    ),
    "1080p 省空间": _profile(
        "H.265 1080p，更高压缩率", audio=[1], encoder="qsv_hevc",
        resolution="1080p", quality=32, preset="veryfast",
    ),
    "2K 高画质": _profile(
        "原始分辨率，中等预设", audio=[1], encoder="qsv_hevc",
        resolution="source", quality=23, preset="medium",
    ),
    "仅提取语音轨": _profile(
        "只导出第 4 条音轨，不重新编码", video=False, audio=[4],
        ext="m4a", encoder="qsv_h264",
    ),
    "1080p 仅游戏声音": _profile(
        "混音 2/4/5 轨，1080p H.265", audio=[2, 4, 5], merge=True,
        encoder="qsv_hevc", resolution="1080p", quality=23,
    ),
}


def default_config() -> dict[str, Any]:
    videos = Path.home() / "Videos"
    return {
        "version": 2,
        "ffmpeg_path": "ffmpeg",
        "ffprobe_path": "ffprobe",
        "input_dir": str(videos),
        "output_dir": str(videos / "output"),
        "notifications": True,
        "quick_delete_source": True,
        "theme": "light",
        "audio_track_labels": dict(DEFAULT_TRACK_LABELS),
        "profiles": copy.deepcopy(DEFAULT_PROFILES),
    }


# ---------------------------------------------------------------- 迁移

def _clean_path(value: Any, fallback: str) -> str:
    """非 Windows 上丢弃形如 C:/... 的旧路径。"""
    path = str(value or "").strip()
    if not path:
        return fallback
    if os.name == "nt" and path.startswith("/") and not path.startswith("//"):
        # 在 Linux 上生成的配置拿到 Windows 会失效
        return fallback
    if os.name != "nt" and re.match(r"^[A-Za-z]:[\\/]", path):
        return fallback
    return path


def _migrate_profile(raw: dict[str, Any]) -> dict[str, Any]:
    encoder = str(raw.get("encoder") or "qsv_hevc")
    encoder = _LEGACY_ENCODERS.get(encoder, encoder)
    if encoder not in ENCODERS:
        encoder = "qsv_hevc"

    resolution = str(raw.get("resolution") or "source")
    resolution = _LEGACY_RESOLUTIONS.get(resolution, resolution)
    if resolution not in RESOLUTIONS:
        resolution = "source"

    video = raw.get("video")
    if video is None:
        video = raw.get("map_video") is not None
    audio = [int(t) for t in (raw.get("audio_tracks") or []) if str(t).isdigit()]

    try:
        quality = int(raw.get("quality", 23))
    except (TypeError, ValueError):
        quality = 23
    quality = min(35, max(15, quality))

    preset = str(raw.get("preset") or "veryfast")
    if preset not in PRESETS:
        preset = "veryfast"

    extra = raw.get("extra_args")
    if not isinstance(extra, list):
        extra = []

    return {
        "desc": str(raw.get("desc") or ""),
        "video": bool(video),
        "map_video": "0:v:0" if video else None,
        "audio_tracks": audio,
        "merge_audio": bool(raw.get("merge_audio", False)),
        "ext": str(raw.get("ext") or ("mp4" if video else "m4a")).lstrip("."),
        "encoder": encoder,
        "resolution": resolution,
        "quality": quality,
        "preset": preset,
        "extra_args": [str(a) for a in extra],
        "ffmpeg_args": [],
    }


def migrate(raw: dict[str, Any]) -> dict[str, Any]:
    base = default_config()
    if not isinstance(raw, dict):
        return base

    base["ffmpeg_path"] = str(raw.get("ffmpeg_path") or base["ffmpeg_path"])
    base["ffprobe_path"] = str(
        raw.get("ffprobe_path") or _guess_ffprobe(base["ffmpeg_path"]) or base["ffprobe_path"]
    )
    base["input_dir"] = _clean_path(raw.get("input_dir"), base["input_dir"])
    base["output_dir"] = _clean_path(raw.get("output_dir"), base["output_dir"])
    base["notifications"] = bool(raw.get("notifications", True))
    base["quick_delete_source"] = bool(raw.get("quick_delete_source", True))
    base["theme"] = "dark" if str(raw.get("theme", "light")).strip().lower() == "dark" else "light"

    labels = raw.get("audio_track_labels")
    if isinstance(labels, dict):
        for key in base["audio_track_labels"]:
            if key in labels:
                base["audio_track_labels"][key] = str(labels[key])

    profiles = raw.get("profiles")
    if isinstance(profiles, dict) and profiles:
        converted = {}
        for name, data in profiles.items():
            if isinstance(data, dict):
                converted[str(name)] = _migrate_profile(data)
        if converted:
            base["profiles"] = converted

    return base


def _guess_ffprobe(ffmpeg_path: str) -> str:
    name = Path(ffmpeg_path).name if ffmpeg_path else ""
    if name.startswith("ffmpeg"):
        return str(Path(ffmpeg_path).with_name(name.replace("ffmpeg", "ffprobe", 1)))
    return "ffprobe"


class Config:
    """薄薄一层 JSON 包装，保存时原子写入。"""

    def __init__(self, path: Path | str = CONFIG_PATH) -> None:
        self.path = Path(path)
        self.data: dict[str, Any] = default_config()
        self.load()

    # -- 读写 -------------------------------------------------
    def load(self) -> None:
        if not self.path.exists():
            try:
                self.save()
            except OSError:
                pass
            return
        try:
            raw = json.loads(self.path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError):
            raw = {}
        self.data = migrate(raw)
        try:
            self.save()
        except OSError:
            pass

    def save(self) -> None:
        payload = json.dumps(self.data, ensure_ascii=False, indent=2) + "\n"
        tmp = self.path.with_suffix(".json.tmp")
        tmp.write_text(payload, encoding="utf-8")
        os.replace(tmp, self.path)

    # -- 快捷访问 ---------------------------------------------
    @property
    def profiles(self) -> dict[str, dict[str, Any]]:
        return self.data.setdefault("profiles", {})

    def profile_names(self) -> list[str]:
        return list(self.profiles)

    def profile(self, name: str) -> dict[str, Any]:
        return self.profiles.get(name, {})

    def put_profile(self, name: str, data: dict[str, Any]) -> None:
        self.profiles[name] = data

    def delete_profile(self, name: str) -> None:
        self.profiles.pop(name, None)

    def rename_profile(self, old: str, new: str) -> bool:
        if old == new or new in self.profiles or old not in self.profiles:
            return old == new
        rebuilt: dict[str, Any] = {}
        for key, value in self.profiles.items():
            rebuilt[new if key == old else key] = value
        self.data["profiles"] = rebuilt
        return True

    def track_label(self, index: int) -> str:
        labels = self.data.get("audio_track_labels") or {}
        return str(labels.get(str(index)) or f"音轨 {index}")
