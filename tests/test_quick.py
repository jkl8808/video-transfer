"""快捷模式测试：选择框默认值、单视频自动转码。"""
from __future__ import annotations

import os
import subprocess
import tempfile
import unittest
from pathlib import Path

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtWidgets import QApplication

from app import media
from app.config import Config
from app.quick import QuickSelectDialog, run_quick
from app.theme import apply_theme

try:
    import imageio_ffmpeg
    FFMPEG = imageio_ffmpeg.get_ffmpeg_exe()
except ImportError:  # pragma: no cover
    FFMPEG = ""


def make_video(path: Path) -> None:
    subprocess.run(
        [FFMPEG, "-hide_banner", "-loglevel", "error", "-y",
         "-f", "lavfi", "-i", "testsrc2=size=160x120:rate=25",
         "-f", "lavfi", "-i", "sine=frequency=440",
         "-map", "0:v", "-map", "1:a", "-t", "1",
         "-c:v", "libx264", "-preset", "ultrafast", "-pix_fmt", "yuv420p",
         "-c:a", "aac", str(path)],
        check=True, capture_output=True,
    )


class QuickModeTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])
        apply_theme(cls.app)

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory(prefix="vt-quick-")
        self.root = Path(self.tmp.name)
        self.config = Config(self.root / "config.json")
        self.config.data["notifications"] = False
        self.config.data["ffmpeg_path"] = FFMPEG or "ffmpeg"
        self.config.data["ffprobe_path"] = "ffprobe-not-installed"
        self.config.data["quick_delete_source"] = True
        self.config.save()

    def tearDown(self):
        self.tmp.cleanup()

    def test_selector_defaults(self):
        source = self.root / "in"
        source.mkdir()
        for index in range(3):
            (source / f"clip{index}.mp4").write_bytes(b"x")
        self.config.data["input_dir"] = str(source)
        self.config.save()

        videos = media.scan_videos(source)
        self.assertEqual(len(videos), 3)
        dialog = QuickSelectDialog(
            self.config, "1080p 标准", videos,
            FFMPEG or "ffmpeg", "ffprobe-not-installed",
            load_thumbnails=False)
        try:
            self.assertEqual(len(dialog.rows), 3)
            self.assertTrue(dialog.rows[0].radio.isChecked())
            self.assertTrue(dialog.delete_box.isChecked())
            self.assertIsNone(dialog.selected_video())

            dialog._accept()
            self.assertIsNotNone(dialog.selected_video())
            self.assertEqual(dialog.selected_video().name, videos[0].name)
        finally:
            dialog.close()

        self.config.data["quick_delete_source"] = False
        self.config.save()
        dialog = QuickSelectDialog(
            self.config, "1080p 标准", videos,
            FFMPEG or "ffmpeg", "ffprobe-not-installed",
            load_thumbnails=False)
        try:
            self.assertFalse(dialog.delete_box.isChecked())
        finally:
            dialog.close()

    @unittest.skipUnless(FFMPEG and Path(FFMPEG).exists(), "需要 FFmpeg")
    def test_single_video_quick_transcode(self):
        source = self.root / "in"
        output = self.root / "out"
        source.mkdir()
        output.mkdir()
        video = source / "clip.mp4"
        make_video(video)
        self.config.data["input_dir"] = str(source)
        self.config.data["output_dir"] = str(output)
        self.config.put_profile("quick", {
            "desc": "test", "video": True, "map_video": "0:v:0",
            "audio_tracks": [1], "merge_audio": False, "ext": "mp4",
            "encoder": "libx264", "resolution": "source", "quality": 30,
            "preset": "ultrafast", "extra_args": [], "ffmpeg_args": [],
        })
        self.config.save()

        code = run_quick(self.config, "quick")
        self.assertEqual(code, 0)
        outputs = list(output.glob("*.mp4"))
        self.assertEqual(len(outputs), 1)
        self.assertFalse(video.exists(), "快捷模式应删除已成功处理的源文件")
        info = media.probe_video("ffprobe-not-installed", outputs[0], FFMPEG)
        self.assertIsNotNone(info)
        self.assertGreater(info["duration"], 0.5)

    @unittest.skipUnless(FFMPEG and Path(FFMPEG).exists(), "需要 FFmpeg")
    def test_single_video_keeps_source_when_disabled(self):
        source = self.root / "in"
        output = self.root / "out"
        source.mkdir()
        output.mkdir()
        video = source / "clip.mp4"
        make_video(video)
        self.config.data["input_dir"] = str(source)
        self.config.data["output_dir"] = str(output)
        self.config.data["quick_delete_source"] = False
        self.config.put_profile("quick", {
            "desc": "test", "video": True, "map_video": "0:v:0",
            "audio_tracks": [1], "merge_audio": False, "ext": "mp4",
            "encoder": "libx264", "resolution": "source", "quality": 30,
            "preset": "ultrafast", "extra_args": [], "ffmpeg_args": [],
        })
        self.config.save()

        code = run_quick(self.config, "quick")
        self.assertEqual(code, 0)
        self.assertEqual(len(list(output.glob("*.mp4"))), 1)
        self.assertTrue(video.exists(), "未开启删除时源文件应保留")


if __name__ == "__main__":
    unittest.main(verbosity=2)
