from __future__ import annotations

from PySide6.QtCore import QSize, Qt
from PySide6.QtGui import QKeySequence, QShortcut
from PySide6.QtWidgets import (
    QButtonGroup,
    QFrame,
    QHBoxLayout,
    QLabel,
    QMainWindow,
    QPushButton,
    QSizePolicy,
    QStackedWidget,
    QVBoxLayout,
    QWidget,
)

from . import media
from .config import Config
from .pages.profiles import ProfilesPage
from .pages.settings import SettingsPage
from .pages.transcode import TranscodePage
from .theme import (
    DANGER,
    DIM,
    MUTED,
    SUCCESS,
    TEXT,
    apply_native_titlebar,
    brand_pixmap,
    icon,
)
from .widgets import Toast, label


class NavButton(QPushButton):
    def __init__(self, text: str, icon_name: str, parent: QWidget | None = None):
        super().__init__(text, parent)
        self.setObjectName("nav")
        self.setCheckable(True)
        self.setCursor(Qt.PointingHandCursor)
        self.setIconSize(QSize(18, 18))
        self._icon_name = icon_name
        self.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Fixed)
        self._apply_icon(False)

    def _apply_icon(self, active: bool) -> None:
        self.setIcon(icon(self._icon_name, TEXT if active else MUTED, 18))

    def set_active(self, active: bool) -> None:
        self.setChecked(active)
        self.setProperty("active", "true" if active else "false")
        self._apply_icon(active)
        self.style().unpolish(self)
        self.style().polish(self)


class MainWindow(QMainWindow):
    def __init__(self, config: Config, initial_profile: str = ""):
        super().__init__()
        self.config = config
        self._titlebar_applied = False
        self.setWindowTitle("VideoTransfer")
        self.resize(1180, 790)
        self.setMinimumSize(1020, 740)

        central = QWidget()
        central.setObjectName("contentRoot")
        self.setCentralWidget(central)
        layout = QHBoxLayout(central)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(0)

        self.toast = Toast(central)
        self._build_sidebar()

        self.stack = QStackedWidget()
        self.transcode_page = TranscodePage(config, self.toast)
        self.profiles_page = ProfilesPage(config, self.toast)
        self.settings_page = SettingsPage(config, self.toast)
        self.stack.addWidget(self.transcode_page)
        self.stack.addWidget(self.profiles_page)
        self.stack.addWidget(self.settings_page)

        layout.addWidget(self.sidebar)
        layout.addWidget(self.stack, 1)

        self._wire()
        self._install_shortcuts()
        self.switch_page(0)
        self.refresh_status()

        if initial_profile:
            index = self.transcode_page.profile_box.findData(initial_profile)
            if index >= 0:
                self.transcode_page.profile_box.setCurrentIndex(index)
            else:
                self.toast.show_message(f"未找到流程「{initial_profile}」", "error")

    # ------------------------------------------------------------ 侧边栏
    def _build_sidebar(self) -> None:
        self.sidebar = QFrame()
        self.sidebar.setObjectName("sidebar")
        self.sidebar.setFixedWidth(238)
        layout = QVBoxLayout(self.sidebar)
        layout.setContentsMargins(16, 20, 16, 18)
        layout.setSpacing(6)

        brand_row = QHBoxLayout()
        brand_row.setSpacing(11)
        logo = QLabel()
        logo.setPixmap(brand_pixmap(38))
        logo.setFixedSize(38, 38)
        names = QVBoxLayout()
        names.setSpacing(0)
        names.addWidget(label("VideoTransfer", "brand"))
        names.addWidget(label("FFmpeg 转码工作台", "brandSub"))
        brand_row.addWidget(logo)
        brand_row.addLayout(names, 1)
        layout.addLayout(brand_row)
        layout.addSpacing(22)

        layout.addWidget(label("工作区", "dim"))
        layout.addSpacing(6)

        self.nav_buttons = [
            NavButton("转码", "play"),
            NavButton("输出流程", "sliders"),
            NavButton("设置", "gear"),
        ]
        self.nav_group = QButtonGroup(self)
        self.nav_group.setExclusive(True)
        for index, button in enumerate(self.nav_buttons):
            self.nav_group.addButton(button, index)
            layout.addWidget(button)
        self.nav_group.idClicked.connect(self.switch_page)

        layout.addStretch(1)

        tip = QFrame()
        tip.setObjectName("card")
        tip_layout = QVBoxLayout(tip)
        tip_layout.setContentsMargins(12, 10, 12, 10)
        tip_layout.setSpacing(3)
        tip_layout.addWidget(label("小提示", "muted"))
        tip_layout.addWidget(label(
            "勾选多个视频会依次排队转码\nCtrl + 1 / 2 / 3 切换页面", "dim", wrap=True))
        layout.addWidget(tip)
        layout.addSpacing(12)

        status_row = QHBoxLayout()
        status_row.setSpacing(7)
        self.ffmpeg_dot = QLabel("●")
        self.ffmpeg_dot.setStyleSheet(f"color: {DIM}; font-size: 10px;")
        self.ffmpeg_status = label("正在检测 FFmpeg", "muted")
        status_row.addWidget(self.ffmpeg_dot)
        status_row.addWidget(self.ffmpeg_status, 1)
        layout.addLayout(status_row)
        layout.addWidget(label("v2.0 · 跨平台", "dim"))

    # ------------------------------------------------------------ 联动
    def _wire(self) -> None:
        self.profiles_page.profilesChanged.connect(self._on_profiles_changed)
        self.settings_page.settingsChanged.connect(self._on_settings_changed)
        self.settings_page.labelsChanged.connect(self._on_labels_changed)

    def _on_profiles_changed(self) -> None:
        self.transcode_page.rebuild_profiles()
        self.refresh_status()

    def _on_settings_changed(self) -> None:
        self.transcode_page.refresh()
        self.refresh_status()

    def _on_labels_changed(self) -> None:
        self.profiles_page.refresh_labels()
        self.transcode_page.rebuild_profiles()

    def refresh_status(self) -> None:
        ffmpeg = media.resolve_tool(self.config.data.get("ffmpeg_path", ""), "ffmpeg")
        version = media.tool_version(ffmpeg)
        if version:
            self.ffmpeg_status.setText(f"FFmpeg {version}")
            self.ffmpeg_status.setStyleSheet(f"color: {MUTED}; font-size: 11px;")
            self.ffmpeg_dot.setStyleSheet(f"color: {SUCCESS}; font-size: 10px;")
        else:
            self.ffmpeg_status.setText("未找到 FFmpeg")
            self.ffmpeg_status.setStyleSheet(f"color: {MUTED}; font-size: 11px;")
            self.ffmpeg_dot.setStyleSheet(f"color: {DANGER}; font-size: 10px;")

    # ------------------------------------------------------------ 导航
    def switch_page(self, index: int) -> None:
        if index < 0 or index >= len(self.nav_buttons):
            return
        self.stack.setCurrentIndex(index)
        for i, button in enumerate(self.nav_buttons):
            button.set_active(i == index)
        if index == 0:
            self.transcode_page._update_selection()
        elif index == 1:
            self.profiles_page.refresh_labels()
        elif index == 2 and not self.settings_page.is_dirty():
            self.settings_page.load()

    def _install_shortcuts(self) -> None:
        for index in range(3):
            shortcut = QShortcut(QKeySequence(f"Ctrl+{index + 1}"), self)
            shortcut.activated.connect(lambda i=index: self.switch_page(i))
        refresh = QShortcut(QKeySequence("F5"), self)
        refresh.activated.connect(self.transcode_page.refresh)

    # ------------------------------------------------------------ 关闭
    def showEvent(self, event) -> None:
        super().showEvent(event)
        if not self._titlebar_applied:
            apply_native_titlebar(self)
            self._titlebar_applied = True

    def closeEvent(self, event) -> None:
        if not self.profiles_page.maybe_save_on_close():
            event.ignore()
            return
        if not self.transcode_page.shutdown():
            event.ignore()
            return
        event.accept()
