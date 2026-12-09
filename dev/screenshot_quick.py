#!/usr/bin/env python3
"""离屏渲染快捷模式：小选择框 + 紧凑进度窗。"""
from __future__ import annotations

import json
import os
import shutil
import sys
import time
from pathlib import Path

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

APP_DIR = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(APP_DIR))

from PySide6.QtWidgets import QApplication

from app import media
from app.config import Config
from app.quick import QuickProgressDialog, QuickSelectDialog
from app.theme import apply_theme

SHOT_DIR = Path("/tmp/opencode/vt-shots")
CONFIG_PATH = Path("/tmp/opencode/vt-quick2-config.json")
DEMO = Path("/tmp/opencode/vt-demo")
PROFILE = "CPU 慢速演示"


def pump(app: QApplication, seconds: float) -> None:
    end = time.monotonic() + seconds
    while time.monotonic() < end:
        app.processEvents()
        time.sleep(0.02)


def prepare_inputs() -> tuple[Path, Path]:
    multi = Path("/tmp/opencode/vt-quick-multi")
    single = Path("/tmp/opencode/vt-quick-single")
    for folder in (multi, single):
        shutil.rmtree(folder, ignore_errors=True)
        folder.mkdir(parents=True)
    videos = sorted((p for p in DEMO.glob("*.mp4")),
                    key=lambda p: p.stat().st_size)
    for video in videos[:3]:
        shutil.copy2(video, multi / video.name)
        time.sleep(0.02)
    largest = videos[-1]
    shutil.copy2(largest, single / largest.name)
    return multi, single


def make_config() -> Config:
    base = Config(APP_DIR / "config.json")
    config = Config(CONFIG_PATH)
    config.data = json.loads(json.dumps(base.data))
    config.data["ffmpeg_path"] = __import__("imageio_ffmpeg").get_ffmpeg_exe()
    config.data["ffprobe_path"] = "ffprobe"
    config.data["output_dir"] = "/tmp/opencode/vt-quick-out"
    config.data["notifications"] = False
    config.data["quick_delete_source"] = True
    config.data["profiles"][PROFILE] = {
        "desc": "libx265 slow，用于演示进度",
        "video": True, "map_video": "0:v:0", "audio_tracks": [1],
        "merge_audio": False, "ext": "mp4", "encoder": "libx265",
        "resolution": "source", "quality": 23, "preset": "slow",
        "extra_args": [], "ffmpeg_args": [],
    }
    config.save()
    return config


def main() -> None:
    SHOT_DIR.mkdir(parents=True, exist_ok=True)
    shutil.rmtree("/tmp/opencode/vt-quick-out", ignore_errors=True)
    Path("/tmp/opencode/vt-quick-out").mkdir(parents=True, exist_ok=True)
    multi, single = prepare_inputs()
    config = make_config()

    app = QApplication([sys.argv[0]])
    apply_theme(app)
    ffmpeg = config.data["ffmpeg_path"]
    ffprobe = "ffprobe"

    # 1. 多个视频：小选择框
    config.data["input_dir"] = str(multi)
    config.save()
    videos = media.scan_videos(multi)
    dialog = QuickSelectDialog(config, PROFILE, videos, ffmpeg, ffprobe)
    dialog.show()
    pump(app, 5.0)
    dialog.grab().save(str(SHOT_DIR / "quick-select.png"))
    dialog.close()
    pump(app, 0.3)

    # 2. 单个视频：紧凑进度窗（真实转码，抓进行中的状态）
    config.data["input_dir"] = str(single)
    config.save()
    videos = media.scan_videos(single)
    target = videos[0]
    output_dir = Path(config.data["output_dir"])
    profile = config.profile(PROFILE)
    target_path = media.output_path(target.path, PROFILE, profile, output_dir)
    worker = media.TranscodeWorker(
        [(target.path, target_path, profile)], ffmpeg, ffprobe, False)
    progress = QuickProgressDialog(PROFILE)
    progress.cancel_callback = worker.cancel
    worker.jobStarted.connect(progress.begin)
    worker.progress.connect(progress.update_progress)

    def on_all(ok: int, failed: int, deleted: int) -> None:
        progress.finish(ok, failed, deleted, str(target_path))

    worker.allFinished.connect(on_all)
    worker.start()
    progress.show()

    deadline = time.monotonic() + 20
    while time.monotonic() < deadline:
        pump(app, 0.25)
        if progress.bar.value() >= 8:
            break
        if not worker.isRunning():
            break
    pump(app, 0.3)
    progress.grab().save(str(SHOT_DIR / "quick-progress.png"))

    worker.cancel()
    worker.wait(5000)
    progress.close()
    pump(app, 0.3)
    print("saved", SHOT_DIR / "quick-select.png", SHOT_DIR / "quick-progress.png")


if __name__ == "__main__":
    main()
