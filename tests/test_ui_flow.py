"""通过真实界面点击「开始转码」的端到端测试。"""
from __future__ import annotations

import os
import subprocess
import tempfile
import time
import unittest
from pathlib import Path

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtWidgets import QApplication

from app.config import Config
from app.main_window import MainWindow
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


@unittest.skipUnless(FFMPEG and Path(FFMPEG).exists(), "需要 FFmpeg")
class UiFlowTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])
        apply_theme(cls.app)

    def test_transcode_through_ui(self):
        with tempfile.TemporaryDirectory(prefix="vt-flow-") as tmp:
            root = Path(tmp)
            source_dir = root / "in"
            output_dir = root / "out"
            source_dir.mkdir()
            output_dir.mkdir()
            make_video(source_dir / "clip.mp4")

            config = Config(root / "config.json")
            config.data["ffmpeg_path"] = FFMPEG
            config.data["ffprobe_path"] = "ffprobe-not-installed"
            config.data["input_dir"] = str(source_dir)
            config.data["output_dir"] = str(output_dir)
            config.data["notifications"] = False
            config.put_profile("测试流程", {
                "desc": "测试", "video": True, "map_video": "0:v:0",
                "audio_tracks": [1], "merge_audio": False, "ext": "mp4",
                "encoder": "libx264", "resolution": "source", "quality": 30,
                "preset": "ultrafast", "extra_args": [], "ffmpeg_args": [],
            })
            config.save()

            window = MainWindow(config)
            window.show()
            self.app.processEvents()

            page = window.transcode_page
            page.refresh()
            index = page.profile_box.findData("测试流程")
            self.assertGreaterEqual(index, 0)
            page.profile_box.setCurrentIndex(index)
            self.assertEqual(len(page.rows), 1)
            row = next(iter(page.rows.values()))
            row.set_checked(True)
            page.delete_box.setChecked(False)
            page.start_transcode()

            deadline = time.monotonic() + 60
            while page.worker is not None and time.monotonic() < deadline:
                self.app.processEvents()
                time.sleep(0.02)
            self.app.processEvents()

            self.assertIsNone(page.worker, "转码线程应在超时前结束")
            outputs = list(output_dir.glob("*.mp4"))
            self.assertEqual(len(outputs), 1,
                             f"应生成一个输出文件: {[p.name for p in output_dir.iterdir()]}")
            self.assertGreater(outputs[0].stat().st_size, 0)
            self.assertTrue((source_dir / "clip.mp4").exists(), "未勾选删除时源文件应保留")
            self.assertEqual(page.progress_card.status_text.text(), "全部完成")
            self.assertIn("成功 1", page.progress_card.detail.text())

            window.close()
            self.app.processEvents()


if __name__ == "__main__":
    unittest.main(verbosity=2)
