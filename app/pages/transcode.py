from __future__ import annotations

import tempfile
from datetime import datetime
from pathlib import Path

from PySide6.QtCore import Qt, QTimer, QUrl
from PySide6.QtGui import QDesktopServices, QImage
from PySide6.QtWidgets import (
    QCheckBox,
    QComboBox,
    QFileDialog,
    QFrame,
    QGridLayout,
    QHBoxLayout,
    QLabel,
    QMessageBox,
    QScrollArea,
    QVBoxLayout,
    QWidget,
)

from .. import media
from ..config import APP_DIR, ENCODERS, RESOLUTIONS, Config
from ..log import log
from ..notifications import notify
from ..theme import DIM, TEXT, icon
from ..widgets import (
    Card,
    ElideLabel,
    ProgressCard,
    VideoRow,
    button,
    chip,
    divider,
    label,
)


def relative_time(timestamp: float) -> str:
    moment = datetime.fromtimestamp(timestamp)
    now = datetime.now()
    delta = now - moment
    if delta.days == 0:
        return f"今天 {moment:%H:%M}"
    if delta.days == 1:
        return f"昨天 {moment:%H:%M}"
    if delta.days < 7:
        return f"{delta.days} 天前"
    if moment.year == now.year:
        return f"{moment:%m-%d %H:%M}"
    return f"{moment:%Y-%m-%d}"


class TranscodePage(QWidget):
    def __init__(self, config: Config, toast, parent: QWidget | None = None):
        super().__init__(parent)
        self.config = config
        self.toast = toast
        self.videos: list[media.VideoFile] = []
        self.rows: dict[str, VideoRow] = {}
        self.infos: dict[str, dict | None] = {}
        self.worker: media.TranscodeWorker | None = None
        self._thumbs: list[media.ThumbnailWorker] = []

        self._build()
        self.rebuild_profiles()
        self.refresh()

    # ------------------------------------------------------------ 构建界面
    def _build(self) -> None:
        root = QVBoxLayout(self)
        root.setContentsMargins(26, 22, 26, 22)
        root.setSpacing(16)

        header = QHBoxLayout()
        titles = QVBoxLayout()
        titles.setSpacing(3)
        titles.addWidget(label("转码", "pageTitle"))
        titles.addWidget(label(
            "扫描监控文件夹，勾选视频，按输出流程一键压制", "pageSubtitle"))
        header.addLayout(titles)
        header.addStretch(1)
        self.open_dir_btn = button("打开目录", icon_name="folder", role="ghost")
        self.open_dir_btn.clicked.connect(self._open_input_dir)
        self.refresh_btn = button("刷新", icon_name="refresh", role="ghost")
        self.refresh_btn.clicked.connect(self.refresh)
        header.addWidget(self.open_dir_btn)
        header.addWidget(self.refresh_btn)
        root.addLayout(header)

        body = QHBoxLayout()
        body.setSpacing(16)
        body.addWidget(self._build_list_card(), 1)
        body.addWidget(self._build_side_column())
        root.addLayout(body, 1)

        self.progress_card = ProgressCard()
        root.addWidget(self.progress_card)

    def _build_list_card(self) -> Card:
        card = Card(padding=16, spacing=12)

        top = QHBoxLayout()
        top.setSpacing(10)
        top.addWidget(label("视频文件", "cardTitle"))
        self.count_chip = chip("0 个视频")
        top.addWidget(self.count_chip)
        top.addStretch(1)
        self.select_all_btn = button("全选", role="ghost")
        self.select_all_btn.clicked.connect(lambda: self._set_all(True))
        self.clear_btn = button("清空", role="ghost")
        self.clear_btn.clicked.connect(lambda: self._set_all(False))
        top.addWidget(self.select_all_btn)
        top.addWidget(self.clear_btn)
        card.body().addLayout(top)

        path_row = QHBoxLayout()
        path_row.setSpacing(8)
        folder_icon = QLabel()
        folder_icon.setPixmap(icon("folder", DIM, 14).pixmap(14, 14))
        self.path_label = ElideLabel("", Qt.ElideMiddle)
        self.path_label.setObjectName("mono")
        change_btn = button("更改目录", role="ghost")
        change_btn.clicked.connect(self._pick_input_dir)
        path_row.addWidget(folder_icon)
        path_row.addWidget(self.path_label, 1)
        path_row.addWidget(change_btn)
        card.body().addLayout(path_row)

        self.scroll = QScrollArea()
        self.scroll.setWidgetResizable(True)
        self.scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self.scroll.setFrameShape(QFrame.NoFrame)
        self.list_host = QWidget()
        self.list_layout = QVBoxLayout(self.list_host)
        self.list_layout.setContentsMargins(0, 0, 6, 0)
        self.list_layout.setSpacing(8)
        self.list_layout.addStretch(1)
        self.scroll.setWidget(self.list_host)
        card.body().addWidget(self.scroll, 1)

        self.empty = QWidget()
        empty_layout = QVBoxLayout(self.empty)
        empty_layout.setAlignment(Qt.AlignCenter)
        empty_layout.setSpacing(10)
        empty_icon = QLabel()
        empty_icon.setPixmap(icon("folder", DIM, 44).pixmap(44, 44))
        empty_icon.setAlignment(Qt.AlignCenter)
        empty_title = label("这个文件夹里没有可处理的视频", "section")
        empty_title.setAlignment(Qt.AlignCenter)
        empty_hint = label("支持 mp4 / mkv / mov / ts / flv / avi / webm 等格式", "muted")
        empty_hint.setAlignment(Qt.AlignCenter)
        pick_btn = button("选择文件夹", role="primary")
        pick_btn.clicked.connect(self._pick_input_dir)
        empty_layout.addWidget(empty_icon)
        empty_layout.addWidget(empty_title)
        empty_layout.addWidget(empty_hint)
        empty_layout.addSpacing(4)
        empty_layout.addWidget(pick_btn, 0, Qt.AlignHCenter)
        self.empty.hide()
        card.body().addWidget(self.empty, 1)

        return card

    def _build_side_column(self) -> QWidget:
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        scroll.setFrameShape(QFrame.NoFrame)
        scroll.setFixedWidth(362)
        inner = QWidget()
        layout = QVBoxLayout(inner)
        layout.setContentsMargins(0, 0, 14, 0)
        layout.setSpacing(16)
        layout.addWidget(self._build_flow_card())
        layout.addStretch(1)
        scroll.setWidget(inner)
        return scroll

    def _build_flow_card(self) -> Card:
        card = Card(padding=18, spacing=14)

        card.body().addWidget(label("输出流程", "cardTitle"))
        self.profile_box = QComboBox()
        self.profile_box.currentIndexChanged.connect(self._on_profile_changed)
        card.body().addWidget(self.profile_box)

        self.flow_desc = label("", "muted", wrap=True)
        card.body().addWidget(self.flow_desc)

        self.info_grid = QGridLayout()
        self.info_grid.setHorizontalSpacing(12)
        self.info_grid.setVerticalSpacing(7)
        self.info_grid.setColumnStretch(1, 1)
        card.body().addLayout(self.info_grid)
        self._info_values: dict[str, QLabel] = {}
        for row, (key, title) in enumerate((
            ("encoder", "编码器"), ("resolution", "分辨率"),
            ("audio", "音轨"), ("ext", "输出格式"),
        )):
            key_label = label(title, "muted")
            value = ElideLabel("—", Qt.ElideRight)
            value.setStyleSheet(f"font-size: 12px; color: {TEXT};")
            value.setAlignment(Qt.AlignRight | Qt.AlignVCenter)
            self.info_grid.addWidget(key_label, row, 0)
            self.info_grid.addWidget(value, row, 1)
            self._info_values[key] = value

        card.body().addWidget(divider())

        output_row = QHBoxLayout()
        output_row.setSpacing(8)
        self.output_label = ElideLabel("", Qt.ElideMiddle)
        self.output_label.setObjectName("mono")
        open_output = button("打开", role="ghost")
        open_output.clicked.connect(self._open_output_dir)
        output_row.addWidget(label("输出", "muted"))
        output_row.addWidget(self.output_label, 1)
        output_row.addWidget(open_output)
        card.body().addLayout(output_row)

        card.body().addWidget(divider())

        self.delete_box = QCheckBox("完成后删除源文件")
        self.delete_box.setToolTip("只删除已经成功转码的源文件，不会动其他视频")
        card.body().addWidget(self.delete_box)
        card.body().addWidget(label("仅清理本次转码成功的文件", "dim"))

        self.start_btn = button("开始转码", icon_name="play", role="primary")
        self.start_btn.setMinimumHeight(44)
        self.start_btn.clicked.connect(self.start_transcode)
        card.body().addWidget(self.start_btn)

        self.selection_label = label("已选 0 个视频", "muted")
        self.selection_label.setAlignment(Qt.AlignCenter)
        card.body().addWidget(self.selection_label)
        return card

    # ------------------------------------------------------------ 数据刷新
    def rebuild_profiles(self) -> None:
        current = self.profile_box.currentData()
        self.profile_box.blockSignals(True)
        self.profile_box.clear()
        for name, data in self.config.profiles.items():
            self.profile_box.addItem(name, name)
            self.profile_box.setItemData(
                self.profile_box.count() - 1, data.get("desc", ""), Qt.ToolTipRole)
        self.profile_box.blockSignals(False)
        if current in self.config.profiles:
            self.profile_box.setCurrentIndex(self.profile_box.findData(current))
        self._on_profile_changed()

    def refresh(self) -> None:
        self._stop_thumbnails()
        self.rows.clear()
        self.infos.clear()

        while self.list_layout.count() > 1:
            item = self.list_layout.takeAt(0)
            widget = item.widget()
            if widget is not None:
                widget.deleteLater()

        folder = self.config.data.get("input_dir", "")
        self.path_label.setText(folder)
        self.path_label.setToolTip(folder)
        self.output_label.setText(self.config.data.get("output_dir", ""))
        self.output_label.setToolTip(self.config.data.get("output_dir", ""))

        self.videos = media.scan_videos(folder)
        total_size = sum(v.size for v in self.videos)
        if self.videos:
            self.count_chip.setText(
                f"{len(self.videos)} 个视频 · {media.format_size(total_size)}")
        else:
            self.count_chip.setText("0 个视频")

        for index, video in enumerate(self.videos):
            meta = media.format_size(video.size)
            row = VideoRow(str(video.path), video.name, f"{meta} · {relative_time(video.mtime)}")
            row.toggled.connect(self._update_selection)
            self.list_layout.insertWidget(index, row)
            self.rows[str(video.path)] = row

        has_videos = bool(self.videos)
        self.scroll.setVisible(has_videos)
        self.empty.setVisible(not has_videos)
        self._update_selection()
        if has_videos and self.worker is None:
            self._start_thumbnails()

    def _start_thumbnails(self) -> None:
        cache = Path(tempfile.gettempdir()) / "video-transfer-cache" / "thumbs"
        try:
            cache.mkdir(parents=True, exist_ok=True)
        except OSError:
            cache = APP_DIR / ".cache" / "thumbs"
            cache.mkdir(parents=True, exist_ok=True)
        try:
            cached = sorted(cache.glob("thumb_*.jpg"), key=lambda p: p.stat().st_mtime)
            for stale in cached[:-300]:
                stale.unlink(missing_ok=True)
        except OSError:
            pass
        ffmpeg = media.resolve_tool(self.config.data.get("ffmpeg_path", ""), "ffmpeg")
        ffprobe = media.resolve_tool(self.config.data.get("ffprobe_path", ""), "ffprobe")
        worker = media.ThumbnailWorker(ffmpeg, ffprobe, self.videos, cache, self)
        worker.ready.connect(self._on_thumb_ready)
        worker.infoReady.connect(self._on_info_ready)
        worker.finished.connect(self._on_thumb_finished)
        self._thumbs.append(worker)
        worker.start()

    def _on_thumb_finished(self) -> None:
        worker = self.sender()
        if isinstance(worker, media.ThumbnailWorker):
            if worker in self._thumbs:
                self._thumbs.remove(worker)
            worker.deleteLater()

    def _stop_thumbnails(self) -> None:
        for worker in list(self._thumbs):
            worker.cancel()

    def _on_thumb_ready(self, path: str, image: QImage) -> None:
        row = self.rows.get(path)
        if row:
            row.thumb.set_image(image)

    def _on_info_ready(self, path: str, info: dict | None) -> None:
        self.infos[path] = info
        row = self.rows.get(path)
        if not row or not info:
            return
        video = next((v for v in self.videos if str(v.path) == path), None)
        if not video:
            return
        parts = [media.format_size(video.size), relative_time(video.mtime)]
        if info.get("width") and info.get("height"):
            parts.insert(0, f"{info['width']}×{info['height']}")
        if info.get("audio_count"):
            parts.append(f"{info['audio_count']} 条音轨")
        row.meta_label.setText(" · ".join(parts))
        row.thumb.set_duration(float(info.get("duration") or 0))

    # ------------------------------------------------------------ 选择
    def _set_all(self, checked: bool) -> None:
        for row in self.rows.values():
            row.set_checked(checked)

    def _checked_rows(self) -> list[VideoRow]:
        return [row for row in self.rows.values() if row.is_checked()]

    def _update_selection(self, *_args) -> None:
        count = len(self._checked_rows())
        self.selection_label.setText(f"已选 {count} 个视频")
        self.start_btn.setEnabled(count > 0 and self.worker is None)
        self.start_btn.setText(f"开始转码 {count} 个" if count else "开始转码")

    # ------------------------------------------------------------ 流程信息
    def _current_profile_name(self) -> str:
        return self.profile_box.currentData() or ""

    def _on_profile_changed(self, *_args) -> None:
        name = self._current_profile_name()
        profile = self.config.profile(name)
        self.flow_desc.setText(profile.get("desc", "") or "暂无描述")
        enc = ENCODERS.get(profile.get("encoder", ""), {})
        self._info_values["encoder"].setText(enc.get("label", "—"))
        self._info_values["resolution"].setText(
            RESOLUTIONS.get(profile.get("resolution", "source"), {}).get("label", "—"))
        tracks = [int(t) for t in profile.get("audio_tracks") or []]
        if tracks:
            names = [f"T{t} {self.config.track_label(t)}" for t in tracks]
            if profile.get("merge_audio") and len(tracks) > 1:
                names.append("混音")
            audio_text = " + ".join(names)
        else:
            audio_text = "无音轨"
        self._info_values["audio"].setText(audio_text)
        self._info_values["audio"].setToolTip(audio_text)
        self._info_values["ext"].setText(f".{profile.get('ext', 'mp4')}")

    # ------------------------------------------------------------ 目录
    def _pick_input_dir(self) -> None:
        folder = QFileDialog.getExistingDirectory(
            self, "选择监控文件夹", self.config.data.get("input_dir", ""))
        if folder:
            self.config.data["input_dir"] = folder
            try:
                self.config.save()
            except OSError as exc:
                self.toast.show_message(f"配置保存失败: {exc}", "error")
            self.refresh()

    def _open_input_dir(self) -> None:
        self._open_path(self.config.data.get("input_dir", ""))

    def _open_output_dir(self) -> None:
        folder = self.config.data.get("output_dir", "")
        Path(folder).expanduser().mkdir(parents=True, exist_ok=True)
        self._open_path(folder)

    @staticmethod
    def _open_path(path: str) -> None:
        if path:
            QDesktopServices.openUrl(QUrl.fromLocalFile(path))

    # ------------------------------------------------------------ 转码
    def start_transcode(self) -> None:
        if self.worker is not None:
            return
        rows = self._checked_rows()
        if not rows:
            self.toast.show_message("请先勾选要转码的视频", "error")
            return
        profile_name = self._current_profile_name()
        profile = self.config.profile(profile_name)
        if not profile:
            self.toast.show_message("请选择一个输出流程", "error")
            return
        if not profile.get("video") and not profile.get("audio_tracks"):
            self.toast.show_message("该流程既没有视频也没有音轨", "error")
            return

        delete_source = self.delete_box.isChecked()
        if delete_source:
            answer = QMessageBox.question(
                self, "确认清理源文件",
                f"转码成功后会删除已完成的 {len(rows)} 个源文件。\n"
                "失败或取消的任务不会删除源文件。是否继续？",
                QMessageBox.Yes | QMessageBox.No, QMessageBox.No,
            )
            if answer != QMessageBox.Yes:
                return

        out_dir = Path(self.config.data.get("output_dir", "")).expanduser()
        if not str(self.config.data.get("output_dir") or "").strip():
            self.toast.show_message("请先在「设置」里选择输出目录", "error")
            return
        try:
            out_dir.mkdir(parents=True, exist_ok=True)
        except OSError as exc:
            self.toast.show_message(f"无法创建输出目录: {exc}", "error")
            return

        jobs = []
        for row in rows:
            src = Path(row.path)
            dst = media.output_path(src, profile_name, profile, out_dir)
            jobs.append((src, dst, profile))

        ffmpeg = media.resolve_tool(self.config.data.get("ffmpeg_path", ""), "ffmpeg")
        ffprobe = media.resolve_tool(self.config.data.get("ffprobe_path", ""), "ffprobe")
        version = media.tool_version(ffmpeg)
        if not version:
            self.toast.show_message("找不到 FFmpeg，请到「设置」检查路径", "error")
            return

        self.progress_card.reset()
        self._stop_thumbnails()
        self.worker = media.TranscodeWorker(jobs, ffmpeg, ffprobe, delete_source)
        self.worker.jobStarted.connect(self._on_job_started)
        self.worker.progress.connect(self.progress_card.update_progress)
        self.worker.logLine.connect(self._on_log)
        self.worker.jobFinished.connect(self._on_job_finished)
        self.worker.allFinished.connect(self._on_all_finished)
        self._set_running(True)
        log(f"开始转码: {len(jobs)} 个任务, 流程 {profile_name}, FFmpeg {version}")
        self.worker.start()

    def _set_running(self, running: bool) -> None:
        self.start_btn.setEnabled(not running and bool(self._checked_rows()))
        self.start_btn.setText("正在转码…" if running else
                               f"开始转码 {len(self._checked_rows())} 个"
                               if self._checked_rows() else "开始转码")
        self.profile_box.setEnabled(not running)
        self.refresh_btn.setEnabled(not running)
        self.select_all_btn.setEnabled(not running)
        self.clear_btn.setEnabled(not running)
        self.delete_box.setEnabled(not running)
        for row in self.rows.values():
            row.setEnabled(not running)

    def _on_job_started(self, index: int, total: int, name: str) -> None:
        self.progress_card.begin(name, index, total)
        log(f"[{index}/{total}] {name}")

    def _on_log(self, line: str) -> None:
        self.progress_card.append_log(line)

    def _on_job_finished(self, index: int, ok: bool, message: str, output: str) -> None:
        if ok:
            log(f"完成 -> {output}")
        else:
            log(f"失败: {message}")

    def _on_all_finished(self, ok: int, failed: int, deleted: int) -> None:
        self.worker = None
        self.progress_card.finish(ok, failed, deleted)
        self._set_running(False)
        if ok and self.delete_box.isChecked():
            QTimer.singleShot(300, self.refresh)
        if failed:
            self.toast.show_message(f"完成 {ok} 个，失败 {failed} 个", "error", 4000)
        else:
            self.toast.show_message(f"转码完成，共 {ok} 个", "success", 3200)
        if self.config.data.get("notifications", True):
            summary = f"成功 {ok} 个" + (f"，失败 {failed} 个" if failed else "")
            notify("VideoTransfer · 转码完成", summary)

    # ------------------------------------------------------------ 关闭
    def shutdown(self) -> bool:
        if self.worker is not None:
            answer = QMessageBox.question(
                self, "任务进行中", "转码尚未完成，确定要退出吗？\n未完成的任务会被中断。",
                QMessageBox.Yes | QMessageBox.No, QMessageBox.No,
            )
            if answer != QMessageBox.Yes:
                return False
            self.worker.cancel()
            self.worker.wait(3000)
            self.worker = None
        self._stop_thumbnails()
        for worker in list(self._thumbs):
            worker.wait(1500)
        return True
