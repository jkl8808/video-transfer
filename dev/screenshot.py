#!/usr/bin/env python3
"""离屏渲染界面截图，用于开发时检查视觉效果。"""
from __future__ import annotations

import json
import os
import sys
import time
from pathlib import Path

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

APP_DIR = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(APP_DIR))

from PySide6.QtWidgets import QApplication

from app.config import Config
from app.main_window import MainWindow
from app.theme import apply_theme

SHOT_DIR = Path("/tmp/opencode/vt-shots")
DEMO_DIR = Path("/tmp/opencode/vt-demo")
CONFIG_PATH = Path("/tmp/opencode/vt-demo-config.json")


def pump(app: QApplication, seconds: float) -> None:
    end = time.monotonic() + seconds
    while time.monotonic() < end:
        app.processEvents()
        time.sleep(0.02)


def main() -> None:
    import imageio_ffmpeg

    SHOT_DIR.mkdir(parents=True, exist_ok=True)
    base = Config(APP_DIR / "config.json")
    config = Config(CONFIG_PATH)
    config.data = json.loads(json.dumps(base.data))
    config.data["ffmpeg_path"] = "/tmp/opencode/bin/ffmpeg"
    config.data["ffprobe_path"] = "ffprobe"
    config.data["input_dir"] = str(DEMO_DIR)
    config.data["output_dir"] = "/tmp/opencode/vt-output"
    config.save()

    app = QApplication([sys.argv[0]])
    apply_theme(app)
    window = MainWindow(config)
    window.show()

    pump(app, 6.0)

    page = window.transcode_page
    profile_index = page.profile_box.findData("1080p正常画质")
    if profile_index >= 0:
        page.profile_box.setCurrentIndex(profile_index)
    rows = list(page.rows.values())
    for row in rows[:3]:
        row.set_checked(True)
    page._update_selection()
    pump(app, 0.4)
    window.switch_page(0)
    pump(app, 0.3)
    window.grab().save(str(SHOT_DIR / "1-transcode.png"))

    page.progress_card.begin("R- 2026年12月07日19时02分-120.4-158.2.mp4", 2, 3)
    page.progress_card.update_progress(47.0, "3.2x", "00:18")
    page.progress_card.append_log("Stream mapping:")
    page.progress_card.append_log("  Stream #0:0 -> #0:0 (h264 (native) -> hevc (hevc_qsv))")
    pump(app, 0.3)
    window.grab().save(str(SHOT_DIR / "2-transcode-running.png"))

    window.switch_page(1)
    pump(app, 0.4)
    window.grab().save(str(SHOT_DIR / "3-profiles.png"))

    window.switch_page(2)
    pump(app, 0.4)
    window.grab().save(str(SHOT_DIR / "4-settings.png"))

    window.close()
    pump(app, 0.3)
    print("截图已保存到", SHOT_DIR)


if __name__ == "__main__":
    main()
