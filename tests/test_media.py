"""核心逻辑测试：命令拼装、配置迁移、真实转码流程。"""
from __future__ import annotations

import os
import subprocess
import tempfile
import unittest
from pathlib import Path

from app import media
from app.config import migrate

try:
    import imageio_ffmpeg
    FFMPEG = imageio_ffmpeg.get_ffmpeg_exe()
except ImportError:  # pragma: no cover
    FFMPEG = ""

needs_ffmpeg = unittest.skipUnless(FFMPEG and media.tool_version(FFMPEG),
                                   "需要 FFmpeg 才能运行端到端测试")


def make_video(path: Path, audio_tracks: int = 1, seconds: int = 2) -> None:
    cmd = [FFMPEG, "-hide_banner", "-loglevel", "error", "-y",
           "-f", "lavfi", "-i", "testsrc2=size=320x240:rate=25"]
    for index in range(audio_tracks):
        cmd += ["-f", "lavfi", "-i", f"sine=frequency={440 + index * 220}"]
    cmd += ["-map", "0:v"]
    for index in range(audio_tracks):
        cmd += ["-map", f"{index + 1}:a"]
    cmd += ["-t", str(seconds), "-c:v", "libx264", "-preset", "ultrafast",
            "-pix_fmt", "yuv420p", "-c:a", "aac", str(path)]
    subprocess.run(cmd, check=True, capture_output=True)


def base_profile(**overrides):
    profile = {
        "video": True, "map_video": "0:v:0", "audio_tracks": [1],
        "merge_audio": False, "ext": "mp4", "encoder": "libx264",
        "resolution": "source", "quality": 28, "preset": "veryfast",
        "extra_args": [], "ffmpeg_args": [],
    }
    profile.update(overrides)
    return profile


class CommandTests(unittest.TestCase):
    def test_video_and_audio_mapping(self):
        cmd = media.build_command("ffmpeg", base_profile(), Path("in.mp4"), Path("out.mp4"))
        self.assertIn("-map", cmd)
        self.assertIn("0:v:0", cmd)
        self.assertIn("0:a:0", cmd)
        self.assertIn("libx264", cmd)
        self.assertNotIn("-vf", cmd)
        self.assertEqual(cmd[-1], "out.mp4")

    def test_audio_only_copy(self):
        profile = base_profile(video=False, map_video=None, ext="m4a", audio_tracks=[4])
        cmd = media.build_command("ffmpeg", profile, Path("in.mp4"), Path("out.m4a"))
        self.assertNotIn("0:v:0", cmd)
        self.assertIn("0:a:3", cmd)
        self.assertEqual(cmd[cmd.index("-c:a") + 1], "copy")

    def test_merge_audio_filter(self):
        profile = base_profile(audio_tracks=[2, 4, 5], merge_audio=True)
        cmd = media.build_command("ffmpeg", profile, Path("in.mp4"), Path("out.mp4"))
        filter_graph = cmd[cmd.index("-filter_complex") + 1]
        self.assertIn("[0:a:1][0:a:3][0:a:4]", filter_graph)
        self.assertIn("amix=inputs=3", filter_graph)
        self.assertEqual(cmd[cmd.index("-b:a") + 1], "192k")

    def test_resolution_scaling(self):
        profile = base_profile(resolution="1080p")
        cmd = media.build_command("ffmpeg", profile, Path("in.mp4"), Path("out.mp4"),
                                  {"width": 3840})
        self.assertIn("scale=1920:-2", cmd)
        cmd_small = media.build_command("ffmpeg", profile, Path("in.mp4"), Path("out.mp4"),
                                        {"width": 1280})
        self.assertNotIn("-vf", cmd_small)

    def test_hevc_tag(self):
        profile = base_profile(encoder="libx265")
        cmd = media.build_command("ffmpeg", profile, Path("in.mp4"), Path("out.mp4"))
        self.assertIn("hvc1", cmd)

    def test_extra_args_are_appended(self):
        profile = base_profile(extra_args=["-movflags", "+faststart"])
        cmd = media.build_command("ffmpeg", profile, Path("in.mp4"), Path("out.mp4"))
        self.assertLess(cmd.index("-movflags"), cmd.index("-progress"))

    def test_output_path_unique(self):
        with tempfile.TemporaryDirectory() as tmp:
            out = Path(tmp)
            first = media.output_path(Path("clip.mp4"), "流程", base_profile(), out)
            first.write_bytes(b"x")
            second = media.output_path(Path("clip.mp4"), "流程", base_profile(), out)
            self.assertNotEqual(first, second)
            self.assertIn("(1)", second.name)
            self.assertNotIn("/", second.name)


class MigrationTests(unittest.TestCase):
    def test_legacy_profile_converted(self):
        raw = {
            "input_dir": "C:/Users/someone/Videos/HBin",
            "ffmpeg_path": "ffmpeg",
            "profiles": {
                "仅TS": {
                    "desc": "纯提取第四条音轨", "map_video": None,
                    "audio_tracks": [4], "merge_audio": False, "ext": "m4a",
                    "encoder": "Intel QSV (H.264)", "resolution": "原始分辨率",
                    "quality": 23, "preset": "veryfast",
                    "ffmpeg_args": ["-c:a", "copy"],
                }
            },
        }
        config = migrate(raw)
        profile = config["profiles"]["仅TS"]
        self.assertEqual(profile["encoder"], "qsv_h264")
        self.assertEqual(profile["resolution"], "source")
        self.assertFalse(profile["video"])
        self.assertEqual(profile["audio_tracks"], [4])
        if os.name != "nt":
            self.assertNotEqual(config["input_dir"], raw["input_dir"])

    def test_invalid_values_fall_back(self):
        raw = {"profiles": {"x": {"encoder": "外星编码器", "resolution": "8k",
                                  "quality": 999, "preset": "turbo"}}}
        profile = migrate(raw)["profiles"]["x"]
        self.assertEqual(profile["encoder"], "qsv_hevc")
        self.assertEqual(profile["resolution"], "source")
        self.assertEqual(profile["quality"], 35)
        self.assertEqual(profile["preset"], "veryfast")


@needs_ffmpeg
class TranscodeTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory(prefix="vt-test-")
        self.root = Path(self.tmp.name)
        self.sources = self.root / "in"
        self.outputs = self.root / "out"
        self.sources.mkdir()
        self.outputs.mkdir()

    def tearDown(self):
        self.tmp.cleanup()

    def _run(self, jobs, delete=False):
        events = {"started": [], "progress": [], "done": [], "all": []}
        worker = media.TranscodeWorker(jobs, FFMPEG, "ffprobe-not-installed", delete)
        worker.jobStarted.connect(lambda i, t, n: events["started"].append((i, t, n)))
        worker.progress.connect(lambda p, s, e: events["progress"].append(p))
        worker.jobFinished.connect(lambda i, ok, msg, out: events["done"].append((i, ok, msg)))
        worker.allFinished.connect(lambda ok, fail, deleted: events["all"].append((ok, fail, deleted)))
        worker.run()
        return events

    def test_transcode_and_keep_source(self):
        src = self.sources / "clip.mp4"
        make_video(src)
        dst = self.outputs / "clip_out.mp4"
        events = self._run([(src, dst, base_profile())])
        self.assertTrue(dst.exists() and dst.stat().st_size > 0)
        self.assertTrue(src.exists())
        self.assertEqual(events["all"], [(1, 0, 0)])
        self.assertGreaterEqual(max(events["progress"]), 99)
        info = media.probe_video("ffprobe-not-installed", dst, FFMPEG)
        self.assertIsNotNone(info)
        self.assertAlmostEqual(info["duration"], 2.0, delta=0.6)
        self.assertEqual(info["audio_count"], 1)

    def test_delete_only_on_success(self):
        good = self.sources / "good.mp4"
        bad = self.sources / "bad.mp4"
        make_video(good)
        bad.write_bytes(b"not a video")
        jobs = [
            (good, self.outputs / "good.mp4", base_profile()),
            (bad, self.outputs / "bad.mp4", base_profile()),
        ]
        events = self._run(jobs, delete=True)
        self.assertFalse(good.exists(), "成功的源文件应被删除")
        self.assertTrue(bad.exists(), "失败的源文件必须保留")
        self.assertTrue((self.outputs / "good.mp4").exists())
        self.assertFalse((self.outputs / "bad.mp4").exists())
        self.assertEqual(events["all"], [(1, 1, 1)])

    def test_merge_audio(self):
        src = self.sources / "multi.mp4"
        make_video(src, audio_tracks=2)
        dst = self.outputs / "merged.mp4"
        profile = base_profile(audio_tracks=[1, 2], merge_audio=True)
        self._run([(src, dst, profile)])
        info = media.probe_video("ffprobe-not-installed", dst, FFMPEG)
        self.assertEqual(info["audio_count"], 1)

    def test_audio_only(self):
        src = self.sources / "audio.mp4"
        make_video(src)
        dst = self.outputs / "audio.m4a"
        profile = base_profile(video=False, map_video=None, ext="m4a",
                               encoder="qsv_h264")
        self._run([(src, dst, profile)])
        self.assertTrue(dst.exists() and dst.stat().st_size > 0)
        info = media.probe_video("ffprobe-not-installed", dst, FFMPEG)
        self.assertEqual(info["audio_count"], 1)
        self.assertEqual(info["width"], 0)


if __name__ == "__main__":
    unittest.main(verbosity=2)
