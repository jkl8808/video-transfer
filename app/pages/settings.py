from __future__ import annotations

from pathlib import Path

from PySide6.QtCore import Qt, QUrl, Signal
from PySide6.QtGui import QDesktopServices
from PySide6.QtWidgets import (
    QCheckBox,
    QComboBox,
    QFileDialog,
    QFrame,
    QGridLayout,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QScrollArea,
    QVBoxLayout,
    QWidget,
)

from .. import media, shortcuts, theme
from ..config import APP_DIR, Config
from ..log import LOG_PATH, log
from ..theme import DANGER, SUCCESS
from ..widgets import Card, button, divider, label


def _caption(text: str) -> QLabel:
    widget = QLabel(text)
    widget.setObjectName("muted")
    widget.setMinimumWidth(72)
    return widget


class SettingsPage(QWidget):
    settingsChanged = Signal()
    labelsChanged = Signal()

    def __init__(self, config: Config, toast, parent: QWidget | None = None):
        super().__init__(parent)
        self.config = config
        self.toast = toast
        self._loading = False
        self._dirty = False
        self._build()
        self.load()
        self._detect_tools(notify=False)

    # ------------------------------------------------------------ 构建
    def _build(self) -> None:
        root = QVBoxLayout(self)
        root.setContentsMargins(26, 22, 26, 22)
        root.setSpacing(16)

        header = QVBoxLayout()
        header.setSpacing(3)
        header.addWidget(label("设置", "pageTitle"))
        header.addWidget(label("工具路径、监控目录、音轨命名与通知", "pageSubtitle"))
        root.addLayout(header)

        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        scroll.setFrameShape(QFrame.NoFrame)
        content = QWidget()
        columns = QHBoxLayout(content)
        columns.setContentsMargins(0, 0, 8, 0)
        columns.setSpacing(16)

        left = QVBoxLayout()
        left.setSpacing(16)
        left.addWidget(self._build_tools_card())
        left.addWidget(self._build_dirs_card())
        left.addStretch(1)
        columns.addLayout(left, 2)

        right = QVBoxLayout()
        right.setSpacing(16)
        right.addWidget(self._build_labels_card())
        right.addWidget(self._build_misc_card())
        right.addWidget(self._build_about_card())
        right.addStretch(1)
        columns.addLayout(right, 3)

        scroll.setWidget(content)
        root.addWidget(scroll, 1)

        footer = QHBoxLayout()
        self.status = label("", "dim")
        footer.addWidget(self.status, 1)
        shortcut_btn = button("创建桌面快捷方式", icon_name="plus")
        shortcut_btn.clicked.connect(self._create_shortcuts)
        save_btn = button("保存设置", icon_name="save", role="primary")
        save_btn.clicked.connect(self.save)
        footer.addWidget(shortcut_btn)
        footer.addWidget(save_btn)
        root.addLayout(footer)

        for edit in (self.ffmpeg_edit, self.ffprobe_edit, self.input_edit,
                     self.output_edit, *self.label_edits):
            edit.textChanged.connect(self._touch)
        self.notify_box.toggled.connect(self._touch)
        self.quick_delete_box.toggled.connect(self._touch)
        self.theme_box.currentIndexChanged.connect(self._touch)

    def _touch(self, *_args) -> None:
        if self._loading:
            return
        self._dirty = True
        self.status.setText("有未保存的修改")

    def is_dirty(self) -> bool:
        return self._dirty

    def _build_tools_card(self) -> Card:
        card = Card(padding=16, spacing=10)
        card.body().addWidget(label("FFmpeg 工具", "cardTitle"))
        card.body().addWidget(label(
            "留空则使用系统 PATH 中的工具", "muted", wrap=True))

        self.ffmpeg_edit = QLineEdit()
        self.ffmpeg_edit.setPlaceholderText("ffmpeg")
        self.ffmpeg_edit.textChanged.connect(lambda t: self.ffmpeg_edit.setToolTip(t))
        self.ffmpeg_edit.editingFinished.connect(lambda: self._detect_tools(notify=False))
        ffmpeg_row = QHBoxLayout()
        ffmpeg_row.setSpacing(8)
        ffmpeg_row.addWidget(self.ffmpeg_edit, 1)
        ffmpeg_browse = button("浏览", role="ghost")
        ffmpeg_browse.clicked.connect(lambda: self._browse_file(self.ffmpeg_edit))
        ffmpeg_row.addWidget(ffmpeg_browse)
        card.body().addWidget(_caption("FFmpeg"))
        card.body().addLayout(ffmpeg_row)

        self.ffprobe_edit = QLineEdit()
        self.ffprobe_edit.setPlaceholderText("ffprobe")
        self.ffprobe_edit.textChanged.connect(lambda t: self.ffprobe_edit.setToolTip(t))
        self.ffprobe_edit.editingFinished.connect(lambda: self._detect_tools(notify=False))
        ffprobe_row = QHBoxLayout()
        ffprobe_row.setSpacing(8)
        ffprobe_row.addWidget(self.ffprobe_edit, 1)
        ffprobe_browse = button("浏览", role="ghost")
        ffprobe_browse.clicked.connect(lambda: self._browse_file(self.ffprobe_edit))
        ffprobe_row.addWidget(ffprobe_browse)
        card.body().addWidget(_caption("FFprobe"))
        card.body().addLayout(ffprobe_row)

        status_row = QHBoxLayout()
        self.tool_status = label("正在检测…", "muted")
        check_btn = button("重新检测", icon_name="refresh", role="ghost")
        check_btn.clicked.connect(lambda: self._detect_tools(notify=True))
        status_row.addWidget(self.tool_status, 1)
        status_row.addWidget(check_btn)
        card.body().addWidget(divider())
        card.body().addLayout(status_row)
        return card

    def _build_dirs_card(self) -> Card:
        card = Card(padding=16, spacing=10)
        card.body().addWidget(label("目录", "cardTitle"))

        self.input_edit = QLineEdit()
        self.output_edit = QLineEdit()
        for title, edit in (("监控目录", self.input_edit), ("输出目录", self.output_edit)):
            edit.textChanged.connect(lambda text, e=edit: e.setToolTip(text))
            row = QHBoxLayout()
            row.setSpacing(8)
            row.addWidget(edit, 1)
            browse = button("选择", role="ghost")
            browse.clicked.connect(lambda _=False, e=edit: self._browse_dir(e))
            open_btn = button("打开", role="ghost")
            open_btn.clicked.connect(lambda _=False, e=edit: self._open_dir(e.text()))
            row.addWidget(browse)
            row.addWidget(open_btn)
            card.body().addWidget(_caption(title))
            card.body().addLayout(row)
        return card

    def _build_labels_card(self) -> Card:
        card = Card()
        card.body().addWidget(label("音轨名称", "cardTitle"))
        card.body().addWidget(label(
            "这些名称会显示在流程配置和转码页，方便识别录像里的各条音轨", "muted", wrap=True))

        grid = QGridLayout()
        grid.setHorizontalSpacing(12)
        grid.setVerticalSpacing(10)
        self.label_edits: list[QLineEdit] = []
        for index in range(6):
            edit = QLineEdit()
            edit.setMaxLength(12)
            edit.setMinimumWidth(96)
            self.label_edits.append(edit)
            caption = QLabel(f"T{index + 1}")
            caption.setObjectName("muted")
            caption.setFixedWidth(22)
            grid.addWidget(caption, index // 3, (index % 3) * 2)
            grid.addWidget(edit, index // 3, (index % 3) * 2 + 1)
        for column in (1, 3, 5):
            grid.setColumnStretch(column, 1)
        card.body().addLayout(grid)
        return card

    def _build_misc_card(self) -> Card:
        card = Card()
        card.body().addWidget(label("其他", "cardTitle"))
        theme_row = QHBoxLayout()
        theme_row.setSpacing(10)
        theme_row.addWidget(_caption("外观"))
        self.theme_box = QComboBox()
        self.theme_box.addItem("浅色", "light")
        self.theme_box.addItem("深色", "dark")
        self.theme_box.setFixedWidth(120)
        theme_row.addWidget(self.theme_box)
        theme_row.addWidget(label("切换后重启程序生效", "dim"))
        theme_row.addStretch(1)
        card.body().addLayout(theme_row)
        self.notify_box = QCheckBox("转码完成后发送系统通知")
        card.body().addWidget(self.notify_box)
        self.quick_delete_box = QCheckBox("快捷方式启动时，成功转码后删除源文件")
        self.quick_delete_box.setToolTip("只删除本次成功处理的文件，失败或取消的会保留")
        card.body().addWidget(self.quick_delete_box)
        card.body().addWidget(divider())

        row = QHBoxLayout()
        row.setSpacing(8)
        open_config = button("打开 config.json", icon_name="folder", role="ghost")
        open_config.clicked.connect(lambda: self._open_path(str(APP_DIR / "config.json")))
        open_log = button("查看日志", icon_name="chart", role="ghost")
        open_log.clicked.connect(lambda: self._open_path(str(LOG_PATH)))
        row.addWidget(open_config)
        row.addWidget(open_log)
        row.addStretch(1)
        card.body().addLayout(row)
        card.body().addWidget(label(
            "快捷方式会为每个流程生成一个图标；单个视频时启动即转码", "dim", wrap=True))
        return card

    def _build_about_card(self) -> Card:
        card = Card()
        card.body().addWidget(label("关于", "cardTitle"))
        card.body().addWidget(label("VideoTransfer v2.1", "section"))
        card.body().addWidget(label(
            "基于 PySide6 与 FFmpeg 的跨平台转码工作台，支持 Windows、Linux 与 macOS。",
            "muted", wrap=True))
        path = label("配置文件：config.json（与程序同目录）", "mono")
        path.setWordWrap(True)
        path.setToolTip(str(APP_DIR / "config.json"))
        card.body().addWidget(path)
        return card

    # ------------------------------------------------------------ 交互
    def load(self) -> None:
        self._loading = True
        data = self.config.data
        self.ffmpeg_edit.setText(str(data.get("ffmpeg_path", "")))
        self.ffmpeg_edit.setCursorPosition(0)
        self.ffprobe_edit.setText(str(data.get("ffprobe_path", "")))
        self.ffprobe_edit.setCursorPosition(0)
        self.input_edit.setText(str(data.get("input_dir", "")))
        self.input_edit.setCursorPosition(0)
        self.output_edit.setText(str(data.get("output_dir", "")))
        self.output_edit.setCursorPosition(0)
        self.notify_box.setChecked(bool(data.get("notifications", True)))
        self.quick_delete_box.setChecked(bool(data.get("quick_delete_source", True)))
        theme_index = self.theme_box.findData(str(data.get("theme", "light")))
        if theme_index >= 0:
            self.theme_box.setCurrentIndex(theme_index)
        labels = data.get("audio_track_labels") or {}
        for index, edit in enumerate(self.label_edits):
            edit.setText(str(labels.get(str(index + 1), "")))
        self._loading = False
        self._dirty = False
        self.status.setText("")

    def save(self) -> None:
        input_dir = self.input_edit.text().strip()
        output_dir = self.output_edit.text().strip()
        if not input_dir or not output_dir:
            self.toast.show_message("监控目录和输出目录不能为空", "error")
            return
        data = self.config.data
        data["ffmpeg_path"] = self.ffmpeg_edit.text().strip() or "ffmpeg"
        data["ffprobe_path"] = self.ffprobe_edit.text().strip() or "ffprobe"
        data["input_dir"] = self.input_edit.text().strip()
        data["output_dir"] = self.output_edit.text().strip()
        data["notifications"] = self.notify_box.isChecked()
        data["quick_delete_source"] = self.quick_delete_box.isChecked()
        data["theme"] = self.theme_box.currentData() or "light"
        theme_changed = data["theme"] != theme.CURRENT
        data["audio_track_labels"] = {
            str(index + 1): edit.text().strip() or f"音轨 {index + 1}"
            for index, edit in enumerate(self.label_edits)
        }
        try:
            self.config.save()
        except OSError as exc:
            self.toast.show_message(f"保存失败: {exc}", "error")
            return
        self.status.setText("设置已保存")
        self._dirty = False
        log("设置已保存")
        self._detect_tools(notify=False)
        self.labelsChanged.emit()
        self.settingsChanged.emit()
        if theme_changed:
            self.status.setText("主题已保存，重启程序后生效")
            self.toast.show_message("主题将在下次启动生效", "success")
        else:
            self.toast.show_message("设置已保存", "success")

    def _browse_dir(self, target: QLineEdit) -> None:
        folder = QFileDialog.getExistingDirectory(self, "选择目录", target.text())
        if folder:
            target.setText(folder)

    def _browse_file(self, target: QLineEdit) -> None:
        start = target.text() or str(Path.home())
        filename, _ = QFileDialog.getOpenFileName(self, "选择可执行文件", start)
        if filename:
            target.setText(filename)
            self._detect_tools(notify=False)

    def _detect_tools(self, notify: bool = True) -> None:
        ffmpeg = media.resolve_tool(self.ffmpeg_edit.text(), "ffmpeg")
        ffprobe = media.resolve_tool(self.ffprobe_edit.text(), "ffprobe")
        ffmpeg_version = media.tool_version(ffmpeg)
        ffprobe_version = media.tool_version(ffprobe)
        if ffmpeg_version:
            text = f"FFmpeg {ffmpeg_version}"
            if ffprobe_version:
                text += f" · FFprobe {ffprobe_version}"
            self.tool_status.setText(text)
            self.tool_status.setStyleSheet(f"color: {SUCCESS}; font-size: 11px;")
        else:
            self.tool_status.setText("未检测到 FFmpeg，请检查路径或安装后重试")
            self.tool_status.setStyleSheet(f"color: {DANGER}; font-size: 11px;")
        if notify:
            if ffmpeg_version:
                self.toast.show_message("FFmpeg 可用", "success")
            else:
                self.toast.show_message("没有找到 FFmpeg", "error")

    def _create_shortcuts(self) -> None:
        self.save()
        try:
            created = shortcuts.create_shortcuts(self.config)
        except Exception as exc:  # noqa: BLE001 - 快捷方式失败不应中断程序
            self.toast.show_message(f"创建快捷方式失败: {exc}", "error")
            return
        if created:
            self.toast.show_message(f"已创建 {len(created)} 个快捷方式", "success", 3200)
        else:
            self.toast.show_message("没有创建任何快捷方式，请检查目录权限", "error")

    @staticmethod
    def _open_dir(path: str) -> None:
        if path:
            Path(path).expanduser().mkdir(parents=True, exist_ok=True)
            QDesktopServices.openUrl(QUrl.fromLocalFile(path))

    @staticmethod
    def _open_path(path: str) -> None:
        QDesktopServices.openUrl(QUrl.fromLocalFile(path))
