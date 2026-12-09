"""快捷模式：不打开主界面，单个视频直接转码，多个视频弹小选择框。"""
from __future__ import annotations

import tempfile
from datetime import datetime
from pathlib import Path

from PySide6.QtCore import Qt, QTimer, Signal
from PySide6.QtWidgets import (
    QButtonGroup,
    QCheckBox,
    QDialog,
    QFrame,
    QHBoxLayout,
    QLabel,
    QMessageBox,
    QProgressBar,
    QRadioButton,
    QScrollArea,
    QVBoxLayout,
    QWidget,
)

from . import media
from .config import APP_DIR, ENCODERS, RESOLUTIONS, Config
from .log import log
from .notifications import notify
from .theme import ACCENT, MUTED, TEXT, app_icon, icon
from .widgets import Card, ElideLabel, ThumbnailLabel, TitleBar, button, divider, label


def _mtime_text(timestamp: float) -> str:
    return datetime.fromtimestamp(timestamp).strftime("%Y-%m-%d %H:%M")


class QuickVideoRow(QFrame):
    activated = Signal()

    def __init__(self, video: media.VideoFile, parent: QWidget | None = None):
        super().__init__(parent)
        self.setObjectName("videoRow")
        self.setCursor(Qt.PointingHandCursor)
        self.setFixedHeight(136)
        self.video = video

        layout = QHBoxLayout(self)
        layout.setContentsMargins(12, 11, 14, 11)
        layout.setSpacing(13)

        self.radio = QRadioButton()
        self.radio.setCursor(Qt.PointingHandCursor)
        self.radio.toggled.connect(self._sync_state)

        self.thumb = ThumbnailLabel(200, 112)
        self.thumb.setCursor(Qt.PointingHandCursor)

        info = QVBoxLayout()
        info.setSpacing(5)
        info.setContentsMargins(0, 0, 0, 0)
        self.name_label = ElideLabel(video.name, Qt.ElideRight)
        self.name_label.setStyleSheet(
            f"font-size: 13px; font-weight: 600; color: {TEXT};")
        self.meta_label = ElideLabel(
            f"{media.format_size(video.size)} · {_mtime_text(video.mtime)}",
            Qt.ElideRight)
        self.meta_label.setStyleSheet(f"font-size: 11px; color: {MUTED};")
        info.addStretch(1)
        info.addWidget(self.name_label)
        info.addWidget(self.meta_label)
        info.addStretch(1)

        layout.addWidget(self.radio)
        layout.addWidget(self.thumb)
        layout.addLayout(info, 1)
        self._sync_state(False)

    def _sync_state(self, _checked: bool) -> None:
        selected = self.radio.isChecked()
        self.setProperty("selected", "true" if selected else "false")
        self.style().unpolish(self)
        self.style().polish(self)
        self.update()

    def set_image(self, image) -> None:
        self.thumb.set_image(image)

    def set_info(self, info: dict | None) -> None:
        if not info:
            return
        parts = []
        if info.get("width") and info.get("height"):
            parts.append(f"{info['width']}×{info['height']}")
        parts.append(media.format_size(self.video.size))
        parts.append(_mtime_text(self.video.mtime))
        if info.get("audio_count"):
            parts.append(f"{info['audio_count']} 条音轨")
        self.meta_label.setText(" · ".join(parts))
        self.thumb.set_duration(float(info.get("duration") or 0))

    def mousePressEvent(self, event) -> None:
        if event.button() == Qt.LeftButton:
            self.radio.setChecked(True)
            event.accept()
            return
        super().mousePressEvent(event)

    def mouseDoubleClickEvent(self, event) -> None:
        if event.button() == Qt.LeftButton:
            self.radio.setChecked(True)
            self.activated.emit()
            event.accept()
            return
        super().mouseDoubleClickEvent(event)


class QuickSelectDialog(QDialog):
    def __init__(
        self,
        config: Config,
        profile_name: str,
        videos: list[media.VideoFile],
        ffmpeg: str,
        ffprobe: str,
        parent: QWidget | None = None,
        load_thumbnails: bool = True,
    ):
        super().__init__(parent)
        self.config = config
        self.profile_name = profile_name
        self.videos = videos
        self.ffmpeg = ffmpeg
        self.ffprobe = ffprobe
        self.rows: list[QuickVideoRow] = []
        self.group = QButtonGroup(self)
        self.group.setExclusive(True)
        self._selected: media.VideoFile | None = None
        self._thumb_worker: media.ThumbnailWorker | None = None

        profile = config.profile(profile_name)
        self.setObjectName("quickDialog")
        self.setWindowTitle("请选择要转码的视频")
        self.setWindowIcon(app_icon())
        self.setWindowFlag(Qt.WindowStaysOnTopHint, True)
        self.setWindowFlag(Qt.FramelessWindowHint, True)
        self.setModal(True)
        self._build(profile)
        if load_thumbnails:
            self._start_thumbs()

        if self.rows:
            self.rows[0].radio.setChecked(True)
        height = 340 + min(len(videos), 3) * 136
        self.resize(700, max(500, min(height, 720)))

    def _build(self, profile: dict) -> None:
        outer = QVBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)
        outer.setSpacing(0)
        outer.addWidget(TitleBar("VideoTransfer", dialog=True))

        content = QWidget()
        root = QVBoxLayout(content)
        root.setContentsMargins(22, 18, 22, 18)
        root.setSpacing(14)
        outer.addWidget(content, 1)

        header = QHBoxLayout()
        titles = QVBoxLayout()
        titles.setSpacing(3)
        titles.addWidget(label("请选择要转码的视频", "pageTitle"))
        titles.addWidget(label(
            f"监控文件夹中检测到 {len(self.videos)} 个视频，请选择需要转码的目标",
            "pageSubtitle"))
        header.addLayout(titles)
        header.addStretch(1)
        root.addLayout(header)

        info_row = QHBoxLayout()
        info_row.setSpacing(8)
        info_row.addWidget(label("当前流程", "muted"))
        flow = label(self.profile_name, "chipAccent")
        info_row.addWidget(flow)
        encoder = ENCODERS.get(profile.get("encoder", ""), {}).get("label", "")
        resolution = RESOLUTIONS.get(
            profile.get("resolution", "source"), {}).get("label", "")
        for text in (encoder, resolution):
            if text:
                info_row.addWidget(label(text, "chip"))
        info_row.addStretch(1)
        root.addLayout(info_row)

        card = Card(padding=12, spacing=8)
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        scroll.setFrameShape(QFrame.NoFrame)
        host = QWidget()
        list_layout = QVBoxLayout(host)
        list_layout.setContentsMargins(0, 0, 6, 0)
        list_layout.setSpacing(8)
        for video in self.videos:
            row = QuickVideoRow(video)
            self.group.addButton(row.radio)
            row.activated.connect(self._accept)
            self.rows.append(row)
            list_layout.addWidget(row)
        list_layout.addStretch(1)
        scroll.setWidget(host)
        card.body().addWidget(scroll, 1)
        root.addWidget(card, 1)

        delete_row = QHBoxLayout()
        delete_row.setSpacing(10)
        self.delete_box = QCheckBox("转码成功后删除源文件")
        self.delete_box.setChecked(
            bool(self.config.data.get("quick_delete_source", True)))
        delete_row.addWidget(self.delete_box)
        delete_row.addWidget(label("只删除本次成功处理的文件", "dim"))
        delete_row.addStretch(1)
        root.addLayout(delete_row)

        root.addWidget(divider())

        actions = QHBoxLayout()
        actions.setSpacing(10)
        actions.addStretch(1)
        cancel = button("取消")
        cancel.clicked.connect(self.reject)
        self.start_btn = button("开始转码", icon_name="play", role="primary")
        self.start_btn.setMinimumHeight(42)
        self.start_btn.setMinimumWidth(160)
        self.start_btn.clicked.connect(self._accept)
        actions.addWidget(cancel)
        actions.addWidget(self.start_btn)
        root.addLayout(actions)

    def _start_thumbs(self) -> None:
        cache = Path(tempfile.gettempdir()) / "video-transfer-cache" / "thumbs"
        try:
            cache.mkdir(parents=True, exist_ok=True)
        except OSError:
            cache = APP_DIR / ".cache" / "thumbs"
            cache.mkdir(parents=True, exist_ok=True)
        worker = media.ThumbnailWorker(
            self.ffmpeg, self.ffprobe, self.videos, cache, self)
        worker.ready.connect(self._on_thumb_ready)
        worker.infoReady.connect(self._on_info_ready)
        worker.finished.connect(self._on_thumbs_done)
        self._thumb_worker = worker
        worker.start()

    def _on_thumb_ready(self, path: str, image) -> None:
        for row in self.rows:
            if str(row.video.path) == path:
                row.set_image(image)
                break

    def _on_info_ready(self, path: str, info: dict | None) -> None:
        for row in self.rows:
            if str(row.video.path) == path:
                row.set_info(info)
                break

    def _on_thumbs_done(self) -> None:
        worker = self.sender()
        if isinstance(worker, media.ThumbnailWorker):
            worker.deleteLater()
        self._thumb_worker = None

    def _stop_thumbs(self) -> None:
        worker = self._thumb_worker
        if worker is not None:
            worker.cancel()
            worker.wait(2000)
            self._thumb_worker = None

    def _accept(self) -> None:
        for row in self.rows:
            if row.radio.isChecked():
                self._selected = row.video
                break
        if self._selected is None and self.rows:
            self._selected = self.rows[0].video
        self._stop_thumbs()
        self.accept()

    def selected_video(self) -> media.VideoFile | None:
        return self._selected

    def delete_source(self) -> bool:
        return self.delete_box.isChecked()

    def accept(self) -> None:
        self._stop_thumbs()
        super().accept()

    def reject(self) -> None:
        self._stop_thumbs()
        super().reject()


class QuickProgressDialog(QDialog):
    def __init__(self, profile_name: str, parent: QWidget | None = None):
        super().__init__(parent)
        self._finished = False
        self.cancel_callback = None

        self.setObjectName("quickDialog")
        self.setWindowTitle(f"转码 · {profile_name}")
        self.setWindowIcon(app_icon())
        self.setWindowFlag(Qt.WindowStaysOnTopHint, True)
        self.setWindowFlag(Qt.FramelessWindowHint, True)
        self.setModal(True)
        self.setFixedSize(520, 264)

        outer = QVBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)
        outer.setSpacing(0)
        outer.addWidget(TitleBar("VideoTransfer", dialog=True))

        content = QWidget()
        root = QVBoxLayout(content)
        root.setContentsMargins(16, 16, 16, 16)
        outer.addWidget(content, 1)

        card = Card(padding=16, spacing=10)
        root.addWidget(card)

        header = QHBoxLayout()
        header.setSpacing(9)
        icon_label = QLabel()
        icon_label.setPixmap(icon("play", ACCENT, 18).pixmap(18, 18))
        self.status = label("正在转码", "section")
        self.job = label("", "muted")
        header.addWidget(icon_label)
        header.addWidget(self.status)
        header.addStretch(1)
        header.addWidget(self.job)

        self.detail = ElideLabel("", Qt.ElideMiddle)
        self.detail.setObjectName("muted")

        bar_row = QHBoxLayout()
        bar_row.setSpacing(12)
        self.bar = QProgressBar()
        self.bar.setRange(0, 100)
        self.bar.setValue(0)
        self.bar.setTextVisible(False)
        self.percent = QLabel("0%")
        self.percent.setStyleSheet(
            f"font-size: 15px; font-weight: 700; color: {TEXT};")
        self.percent.setFixedWidth(48)
        self.percent.setAlignment(Qt.AlignRight | Qt.AlignVCenter)
        bar_row.addWidget(self.bar, 1)
        bar_row.addWidget(self.percent)

        self.stats = label("速度 --   剩余 --", "muted")

        actions = QHBoxLayout()
        actions.addStretch(1)
        self.cancel_btn = button("取消")
        self.cancel_btn.clicked.connect(self._on_cancel)
        actions.addWidget(self.cancel_btn)

        card.body().addLayout(header)
        card.body().addWidget(self.detail)
        card.body().addLayout(bar_row)
        card.body().addWidget(self.stats)
        card.body().addLayout(actions)

    def begin(self, index: int, total: int, name: str) -> None:
        self.status.setText("正在转码")
        self.detail.setText(name)
        self.job.setText(f"{index} / {total}")
        self.bar.setValue(0)
        self.percent.setText("0%")
        self.stats.setText("速度 --   剩余 --")

    def update_progress(self, percent: float, speed: str, eta: str) -> None:
        self.bar.setValue(int(percent))
        self.percent.setText(f"{percent:.0f}%")
        self.stats.setText(f"速度 {speed}   剩余 {eta}")

    def finish(self, ok: int, failed: int, deleted: int, message: str) -> None:
        if self._finished:
            return
        self._finished = True
        self.cancel_btn.setText("关闭")
        if failed:
            self.status.setText("转码失败")
            self.detail.setText(message or "未知错误")
            self.stats.setText("源文件已保留")
        elif ok:
            self.status.setText("转码完成")
            if message:
                self.detail.setText(Path(message).name)
            self.stats.setText("已删除源文件" if deleted else "源文件已保留")
            self.percent.setText("100%")
            self.bar.setValue(100)
            QTimer.singleShot(1500, self.accept)
        else:
            self.status.setText("已取消")
            self.stats.setText("")
            QTimer.singleShot(600, self.accept)

    def _on_cancel(self) -> None:
        if self._finished:
            self.accept()
            return
        if self.cancel_callback is not None:
            self.cancel_callback()
        self.status.setText("正在取消…")
        self.cancel_btn.setEnabled(False)

    def reject(self) -> None:
        if self._finished:
            super().reject()
            return
        self._on_cancel()


def _error(text: str, title: str = "VideoTransfer") -> None:
    QMessageBox.critical(None, title, text)


def run_quick(config: Config, profile_name: str) -> int:
    """快捷方式入口。返回 0 表示完成/取消，1 表示失败。"""
    profile = config.profile(profile_name)
    if not profile:
        _error(f"找不到流程「{profile_name}」。\n请先打开主程序确认流程名称。")
        return 2
    if not profile.get("video") and not profile.get("audio_tracks"):
        _error(f"流程「{profile_name}」既没有视频也没有音轨。")
        return 2

    ffmpeg = media.resolve_tool(config.data.get("ffmpeg_path", ""), "ffmpeg")
    ffprobe = media.resolve_tool(config.data.get("ffprobe_path", ""), "ffprobe")
    if not media.tool_version(ffmpeg):
        _error("找不到 FFmpeg。\n\n请先打开主程序，在「设置 → FFmpeg 工具」里"
               "配置 ffmpeg.exe 的完整路径。")
        return 2

    input_dir = str(config.data.get("input_dir") or "").strip()
    videos = media.scan_videos(input_dir)
    notifications = bool(config.data.get("notifications", True))
    if not videos:
        if notifications:
            notify("VideoTransfer · 没有视频", f"监控目录为空：{input_dir}")
        QMessageBox.information(
            None, "VideoTransfer",
            f"监控目录里没有可处理的视频。\n\n{input_dir}")
        return 0

    if len(videos) == 1:
        target = videos[0]
        delete_source = bool(config.data.get("quick_delete_source", True))
    else:
        dialog = QuickSelectDialog(config, profile_name, videos, ffmpeg, ffprobe)
        if dialog.exec() != QDialog.Accepted:
            return 0
        target = dialog.selected_video()
        delete_source = dialog.delete_source()
        if target is None:
            return 0

    output_text = str(config.data.get("output_dir") or "").strip()
    if not output_text:
        _error("还没有设置输出目录。\n请先打开主程序，在「设置」里选择输出目录。")
        return 2
    output_dir = Path(output_text).expanduser()
    try:
        output_dir.mkdir(parents=True, exist_ok=True)
    except OSError as exc:
        _error(f"无法创建输出目录：\n{exc}")
        return 2

    target_path = media.output_path(target.path, profile_name, profile, output_dir)
    log(f"快捷模式: 流程={profile_name}, 文件={target.path}, 输出={target_path}, "
        f"删除源文件={delete_source}")

    worker = media.TranscodeWorker(
        [(target.path, target_path, profile)], ffmpeg, ffprobe, delete_source)
    dialog = QuickProgressDialog(profile_name)
    dialog.cancel_callback = worker.cancel

    result = {"ok": 0, "failed": 0, "deleted": 0, "message": ""}

    def on_job(_index: int, _ok: bool, message: str, _output: str) -> None:
        result["message"] = message

    def on_all(ok: int, failed: int, deleted: int) -> None:
        result.update(ok=ok, failed=failed, deleted=deleted)
        dialog.finish(ok, failed, deleted, result["message"])

    worker.jobStarted.connect(dialog.begin)
    worker.progress.connect(dialog.update_progress)
    worker.jobFinished.connect(on_job)
    worker.allFinished.connect(on_all)
    worker.logLine.connect(log)
    worker.start()
    dialog.exec()

    if worker.isRunning():
        worker.cancel()
        worker.wait(5000)

    if result["failed"]:
        if notifications:
            notify("VideoTransfer · 转码失败", result["message"] or target.name)
        return 1
    if result["ok"] and notifications:
        suffix = "，已删除源文件" if result["deleted"] else ""
        notify(f"VideoTransfer · {profile_name}",
               f"已完成：{target_path.name}{suffix}")
    return 0
