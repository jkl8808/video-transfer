"""界面冒烟测试：构建主窗口、切换页面、保存流程。"""
from __future__ import annotations

import os
import tempfile
import unittest
from pathlib import Path

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtWidgets import QApplication

from app.config import Config
from app.main_window import MainWindow
from app.theme import apply_theme


class WindowTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])
        apply_theme(cls.app)

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory(prefix="vt-ui-")
        self.config = Config(Path(self.tmp.name) / "config.json")
        self.window = MainWindow(self.config)
        self.window.show()
        self.app.processEvents()

    def tearDown(self):
        self.window.close()
        self.app.processEvents()
        self.tmp.cleanup()

    def test_pages_and_profiles(self):
        page = self.window.transcode_page
        self.assertEqual(page.profile_box.count(), len(self.config.profiles))
        self.assertEqual(page.start_btn.isEnabled(), False)

        self.window.switch_page(1)
        profiles = self.window.profiles_page
        profiles.video_box.setChecked(False)
        self.assertTrue(profiles._dirty)
        profiles.name_edit.setText("测试流程")
        self.assertTrue(profiles._save_current())
        self.assertIn("测试流程", self.config.profiles)
        self.assertFalse(self.config.profile("测试流程")["video"])

        self.window.switch_page(2)
        settings = self.window.settings_page
        settings.label_edits[0].setText("主轨")
        settings.save()
        self.assertEqual(self.config.data["audio_track_labels"]["1"], "主轨")
        self.assertIn("主轨", profiles.audio_boxes[0].text())

    def test_initial_profile_selection(self):
        name = self.config.profile_names()[2]
        window = MainWindow(self.config, initial_profile=name)
        try:
            self.assertEqual(window.transcode_page.profile_box.currentData(), name)
        finally:
            window.close()
            self.app.processEvents()

    def test_shortcut_command_uses_quick_mode(self):
        from app import shortcuts

        command = shortcuts._launch_command("测试流程")
        self.assertIn("--profile", command)
        self.assertIn("测试流程", command)
        self.assertIn("--quick", command)


if __name__ == "__main__":
    unittest.main(verbosity=2)
