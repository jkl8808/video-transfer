"""通用界面组件：卡片、缩略图、视频行、进度卡、Toast。"""
from __future__ import annotations

from PySide6.QtCore import (
    QPropertyAnimation,
    QRectF,
    QSize,
    Qt,
    QTimer,
    Signal,
)
from PySide6.QtGui import (
    QColor,
    QFontMetrics,
    QImage,
    QLinearGradient,
    QPainter,
    QPainterPath,
    QPixmap,
)
from PySide6.QtWidgets import (
    QCheckBox,
    QDialog,
    QFrame,
    QGraphicsOpacityEffect,
    QHBoxLayout,
    QLabel,
    QPlainTextEdit,
    QProgressBar,
    QPushButton,
    QSizePolicy,
    QToolButton,
    QVBoxLayout,
    QWidget,
)

from .media import format_duration
from .theme import (
    ACCENT,
    DANGER,
    DIM,
    MUTED,
    PRIMARY_TEXT,
    SUCCESS,
    SURFACE_2,
    SURFACE_3,
    TEXT,
    brand_pixmap,
    icon,
)

# ---------------------------------------------------------------- 基础

class Card(QFrame):
    def __init__(self, parent: QWidget | None = None, padding: int = 18, spacing: int = 12):
        super().__init__(parent)
        self.setObjectName("card")
        self._layout = QVBoxLayout(self)
        self._layout.setContentsMargins(padding, padding, padding, padding)
        self._layout.setSpacing(spacing)

    def body(self) -> QVBoxLayout:
        return self._layout

    def add(self, widget: QWidget) -> QWidget:
        self._layout.addWidget(widget)
        return widget


class ElideLabel(QLabel):
    """文本过长时按控件宽度省略，避免撑破布局。"""

    def __init__(self, text: str = "", mode: Qt.TextElideMode = Qt.ElideMiddle,
                 parent: QWidget | None = None):
        super().__init__(parent)
        self._full = ""
        self._mode = mode
        self.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Preferred)
        self.setText(text)

    def setText(self, text: str) -> None:
        self._full = text or ""
        self._apply()

    def fullText(self) -> str:
        return self._full

    def resizeEvent(self, event) -> None:
        super().resizeEvent(event)
        self._apply()

    def _apply(self) -> None:
        width = max(self.width() - 2, 24)
        super().setText(self.fontMetrics().elidedText(self._full, self._mode, width))


def chip(text: str, accent: bool = False) -> QLabel:
    label = QLabel(text)
    label.setObjectName("chipAccent" if accent else "chip")
    label.setSizePolicy(QSizePolicy.Maximum, QSizePolicy.Fixed)
    return label


def divider() -> QFrame:
    line = QFrame()
    line.setObjectName("divider")
    line.setFrameShape(QFrame.NoFrame)
    return line


def hspacer(width: int = 0) -> QWidget:
    spacer = QWidget()
    spacer.setFixedWidth(width)
    spacer.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Preferred)
    return spacer


def label(text: str, name: str = "", wrap: bool = False) -> QLabel:
    widget = QLabel(text)
    if name:
        widget.setObjectName(name)
    widget.setWordWrap(wrap)
    if wrap:
        # 中文长句没有空格，默认最小宽度会把布局撑开，这里允许自由换行
        widget.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Preferred)
        widget.setMinimumWidth(120)
    return widget


def button(text: str, *, icon_name: str = "", role: str = "", tip: str = "") -> QPushButton:
    widget = QPushButton(text)
    if role:
        widget.setObjectName(role)
    if icon_name:
        color = PRIMARY_TEXT if role == "primary" else MUTED
        widget.setIcon(icon(icon_name, color, 16))
        widget.setIconSize(QSize(16, 16))
    if tip:
        widget.setToolTip(tip)
    widget.setCursor(Qt.PointingHandCursor)
    return widget


# ---------------------------------------------------------------- 自绘标题栏

class TitleBar(QFrame):
    """无边框窗口的标题栏：拖动、最小化/最大化/关闭。"""

    def __init__(self, title: str = "VideoTransfer", subtitle: str = "",
                 dialog: bool = False, parent: QWidget | None = None):
        super().__init__(parent)
        self.setObjectName("titleBar")
        self.setFixedHeight(40 if dialog else 44)
        self._dialog = dialog
        self._drag_offset = None
        self.max_btn: QToolButton | None = None

        layout = QHBoxLayout(self)
        layout.setContentsMargins(12, 0, 8, 0)
        layout.setSpacing(9)

        logo = QLabel()
        logo.setPixmap(brand_pixmap(22))
        logo.setFixedSize(22, 22)
        logo.setAttribute(Qt.WA_TransparentForMouseEvents)

        name = QLabel(title)
        name.setObjectName("titleBarTitle")
        name.setAttribute(Qt.WA_TransparentForMouseEvents)
        layout.addWidget(logo)
        layout.addWidget(name)

        if subtitle:
            sub = QLabel(subtitle)
            sub.setObjectName("titleBarSub")
            sub.setAttribute(Qt.WA_TransparentForMouseEvents)
            layout.addWidget(sub)

        layout.addStretch(1)

        if not dialog:
            self.min_btn = self._window_button("minimize", "最小化", MUTED,
                                               self._minimize)
            self.max_btn = self._window_button("maximize", "最大化", MUTED,
                                               self._toggle_maximize)
            layout.addWidget(self.min_btn)
            layout.addWidget(self.max_btn)
        self.close_btn = self._window_button("close", "关闭", DANGER,
                                             self._close, close=True)
        layout.addWidget(self.close_btn)

    def _window_button(self, icon_name: str, tip: str, color: str,
                       slot, close: bool = False) -> QToolButton:
        btn = QToolButton()
        btn.setObjectName("winClose" if close else "winBtn")
        btn.setIcon(icon(icon_name, color, 14))
        btn.setIconSize(QSize(14, 14))
        btn.setFixedSize(30, 30)
        btn.setCursor(Qt.PointingHandCursor)
        btn.setToolTip(tip)
        btn.clicked.connect(slot)
        return btn

    def _minimize(self) -> None:
        self.window().showMinimized()

    def _toggle_maximize(self) -> None:
        window = self.window()
        if window.isMaximized():
            window.showNormal()
        else:
            window.showMaximized()
        self._sync_max_icon()

    def _sync_max_icon(self) -> None:
        if self.max_btn is None:
            return
        maximized = self.window().isMaximized()
        self.max_btn.setIcon(icon("restore" if maximized else "maximize", MUTED, 14))
        self.max_btn.setToolTip("还原" if maximized else "最大化")

    def _close(self) -> None:
        self.window().close()

    def mousePressEvent(self, event) -> None:
        if event.button() == Qt.LeftButton:
            handle = self.window().windowHandle()
            if handle is not None and handle.startSystemMove():
                event.accept()
                return
            self._drag_offset = (event.globalPosition().toPoint()
                                 - self.window().frameGeometry().topLeft())
            event.accept()
            return
        super().mousePressEvent(event)

    def mouseMoveEvent(self, event) -> None:
        if self._drag_offset is not None and event.buttons() & Qt.LeftButton:
            self.window().move(event.globalPosition().toPoint() - self._drag_offset)
            event.accept()
            return
        super().mouseMoveEvent(event)

    def mouseReleaseEvent(self, event) -> None:
        self._drag_offset = None
        super().mouseReleaseEvent(event)

    def mouseDoubleClickEvent(self, event) -> None:
        if event.button() == Qt.LeftButton and not self._dialog:
            self._toggle_maximize()
            event.accept()
            return
        super().mouseDoubleClickEvent(event)


# ---------------------------------------------------------------- 缩略图

class ThumbnailLabel(QWidget):
    def __init__(self, width: int = 148, height: int = 83, parent: QWidget | None = None):
        super().__init__(parent)
        self._width = width
        self._height = height
        self.setFixedSize(width, height)
        self._pixmap: QPixmap | None = None
        self._duration = ""

    def set_image(self, image: QImage) -> None:
        pixmap = QPixmap.fromImage(image)
        if not pixmap.isNull():
            self._pixmap = pixmap
            self.update()

    def set_duration(self, seconds: float) -> None:
        self._duration = format_duration(seconds) if seconds > 0 else ""
        self.update()

    def paintEvent(self, event) -> None:
        painter = QPainter(self)
        painter.setRenderHint(QPainter.Antialiasing)
        rect = QRectF(0.5, 0.5, self._width - 1, self._height - 1)
        path = QPainterPath()
        path.addRoundedRect(rect, 9, 9)
        painter.setClipPath(path)

        if self._pixmap is not None:
            scaled = self._pixmap.scaled(
                QSize(self._width, self._height),
                Qt.KeepAspectRatioByExpanding, Qt.SmoothTransformation,
            )
            x = (scaled.width() - self._width) // 2
            y = (scaled.height() - self._height) // 2
            painter.drawPixmap(-x, -y, scaled)
        else:
            gradient = QLinearGradient(0, 0, self._width, self._height)
            gradient.setColorAt(0, QColor(SURFACE_3))
            gradient.setColorAt(1, QColor(SURFACE_2))
            painter.fillRect(rect, gradient)
            painter.setPen(Qt.NoPen)
            circle_color = QColor(TEXT)
            circle_color.setAlpha(26)
            painter.setBrush(circle_color)
            painter.drawEllipse(QRectF(self._width / 2 - 15, self._height / 2 - 15, 30, 30))
            triangle = QPainterPath()
            cx, cy = self._width / 2, self._height / 2
            triangle.moveTo(cx - 4, cy - 7)
            triangle.lineTo(cx + 8, cy)
            triangle.lineTo(cx - 4, cy + 7)
            triangle.closeSubpath()
            triangle_color = QColor(TEXT)
            triangle_color.setAlpha(90)
            painter.setBrush(triangle_color)
            painter.drawPath(triangle)

        painter.setClipping(False)
        if self._duration:
            metrics = QFontMetrics(self.font())
            text_rect = metrics.boundingRect(self._duration).adjusted(-7, -3, 7, 3)
            x = self._width - text_rect.width() - 7
            y = self._height - text_rect.height() - 7
            painter.setPen(Qt.NoPen)
            painter.setBrush(QColor(6, 9, 15, 205))
            painter.drawRoundedRect(QRectF(x, y, text_rect.width(), text_rect.height()), 5, 5)
            painter.setPen(QColor("#e6ecf8"))
            painter.drawText(QRectF(x, y, text_rect.width(), text_rect.height()),
                             Qt.AlignCenter, self._duration)
        painter.end()


# ---------------------------------------------------------------- 视频行

class VideoRow(QFrame):
    toggled = Signal(str, bool)

    def __init__(self, path: str, name: str, meta: str, parent: QWidget | None = None):
        super().__init__(parent)
        self.setObjectName("videoRow")
        self.setCursor(Qt.PointingHandCursor)
        self.setFixedHeight(103)

        layout = QHBoxLayout(self)
        layout.setContentsMargins(12, 10, 14, 10)
        layout.setSpacing(12)

        self.check = QCheckBox()
        self.check.setFixedWidth(22)
        self.check.setCursor(Qt.PointingHandCursor)
        self.check.toggled.connect(self._on_toggle)

        self.thumb = ThumbnailLabel()
        self.thumb.setCursor(Qt.PointingHandCursor)

        info = QVBoxLayout()
        info.setSpacing(4)
        info.setContentsMargins(0, 0, 0, 0)
        self.name_label = ElideLabel(name, Qt.ElideRight)
        self.name_label.setStyleSheet(f"font-size: 13px; font-weight: 600; color: {TEXT};")
        self.meta_label = ElideLabel(meta, Qt.ElideRight)
        self.meta_label.setStyleSheet(f"font-size: 11px; color: {MUTED};")
        info.addStretch(1)
        info.addWidget(self.name_label)
        info.addWidget(self.meta_label)
        info.addStretch(1)

        layout.addWidget(self.check)
        layout.addWidget(self.thumb)
        layout.addLayout(info, 1)

        self.path = path
        self._selected = False

    def _on_toggle(self, checked: bool) -> None:
        self.set_selected(checked, emit=False)
        self.toggled.emit(self.path, checked)

    def set_checked(self, checked: bool) -> None:
        self.check.setChecked(checked)

    def is_checked(self) -> bool:
        return self.check.isChecked()

    def set_selected(self, selected: bool, emit: bool = True) -> None:
        self._selected = selected
        self.setProperty("selected", "true" if selected else "false")
        self.style().unpolish(self)
        self.style().polish(self)
        self.update()
        if emit and self.check.isChecked() != selected:
            self.check.setChecked(selected)

    def mousePressEvent(self, event) -> None:
        if event.button() == Qt.LeftButton:
            self.check.setChecked(not self.check.isChecked())
            event.accept()
            return
        super().mousePressEvent(event)


# ---------------------------------------------------------------- Toast

class Toast(QFrame):
    def __init__(self, parent: QWidget):
        super().__init__(parent)
        self.setObjectName("toast")
        self.setAttribute(Qt.WA_TransparentForMouseEvents)
        self._level = "info"
        self._effect = QGraphicsOpacityEffect(self)
        self.setGraphicsEffect(self._effect)
        self._effect.setOpacity(0.0)

        layout = QHBoxLayout(self)
        layout.setContentsMargins(14, 10, 16, 10)
        layout.setSpacing(9)
        self._icon = QLabel()
        self._icon.setFixedSize(16, 16)
        self._text = QLabel()
        self._text.setStyleSheet("font-size: 12px;")
        layout.addWidget(self._icon)
        layout.addWidget(self._text)

        self._anim = QPropertyAnimation(self._effect, b"opacity", self)
        self._anim.setDuration(180)
        self._timer = QTimer(self)
        self._timer.setSingleShot(True)
        self._timer.timeout.connect(self._fade_out)
        self.hide()

    def show_message(self, text: str, level: str = "info", msec: int = 2800) -> None:
        self._level = level
        self.setProperty("level", level)
        self.style().unpolish(self)
        self.style().polish(self)
        if level == "error":
            color, name = DANGER, "warning"
        elif level == "success":
            color, name = SUCCESS, "check"
        else:
            color, name = ACCENT, "folder"
        self._icon.setPixmap(icon(name, color, 16).pixmap(16, 16))
        self._text.setText(text)
        self._text.setStyleSheet(f"font-size: 12px; color: {TEXT};")
        self.adjustSize()
        self._reposition()
        self.show()
        self.raise_()
        self._anim.stop()
        self._anim.setStartValue(self._effect.opacity())
        self._anim.setEndValue(1.0)
        self._anim.start()
        self._timer.start(msec)

    def _fade_out(self) -> None:
        self._anim.stop()
        self._anim.setStartValue(self._effect.opacity())
        self._anim.setEndValue(0.0)
        self._anim.finished.connect(self._hide_once)
        self._anim.start()

    def _hide_once(self) -> None:
        try:
            self._anim.finished.disconnect(self._hide_once)
        except (RuntimeError, TypeError):
            pass
        if self._effect.opacity() <= 0.01:
            self.hide()

    def _reposition(self) -> None:
        parent = self.parentWidget()
        if not parent:
            return
        x = (parent.width() - self.width()) // 2
        y = parent.height() - self.height() - 28
        self.move(max(12, x), max(12, y))

    def resizeEvent(self, event) -> None:
        super().resizeEvent(event)
        self._reposition()


# ---------------------------------------------------------------- 日志窗口

class LogDialog(QDialog):
    def __init__(self, parent: QWidget | None = None):
        super().__init__(parent)
        self.setWindowTitle("转码日志")
        self.resize(700, 400)
        self.setModal(False)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(16, 16, 16, 14)
        layout.setSpacing(10)

        self.text = QPlainTextEdit()
        self.text.setReadOnly(True)
        self.text.setMaximumBlockCount(2000)
        layout.addWidget(self.text, 1)

        row = QHBoxLayout()
        row.addStretch(1)
        clear_btn = button("清空")
        clear_btn.clicked.connect(self.text.clear)
        close_btn = button("关闭", role="primary")
        close_btn.clicked.connect(self.close)
        row.addWidget(clear_btn)
        row.addWidget(close_btn)
        layout.addLayout(row)

    def set_lines(self, lines: list[str]) -> None:
        self.text.setPlainText("\n".join(lines))
        scrollbar = self.text.verticalScrollBar()
        scrollbar.setValue(scrollbar.maximum())

    def append(self, line: str) -> None:
        self.text.appendPlainText(line)


# ---------------------------------------------------------------- 进度卡

class ProgressCard(Card):
    def __init__(self, parent: QWidget | None = None):
        super().__init__(parent, padding=16, spacing=10)
        self._running = False
        self._history: list[str] = []
        self._dialog: LogDialog | None = None

        header = QHBoxLayout()
        header.setSpacing(10)
        self.status_dot = QLabel("●")
        self.status_dot.setObjectName("dim")
        self.status_dot.setStyleSheet(f"color: {DIM}; font-size: 11px;")
        self.status_text = QLabel("空闲")
        self.status_text.setObjectName("section")
        self.detail = ElideLabel("等待开始", Qt.ElideMiddle)
        self.detail.setObjectName("muted")
        self.job_label = QLabel("")
        self.job_label.setObjectName("muted")
        self.log_button = button("日志", icon_name="chart", role="ghost")
        self.log_button.setCheckable(True)
        self.log_button.toggled.connect(self._toggle_log)
        header.addWidget(self.status_dot)
        header.addWidget(self.status_text)
        header.addSpacing(4)
        header.addWidget(self.detail, 1)
        header.addWidget(self.job_label)
        header.addWidget(self.log_button)

        bar_row = QHBoxLayout()
        bar_row.setSpacing(14)
        self.bar = QProgressBar()
        self.bar.setRange(0, 100)
        self.bar.setValue(0)
        self.bar.setTextVisible(False)
        self.percent = QLabel("0%")
        self.percent.setStyleSheet(f"font-size: 15px; font-weight: 700; color: {TEXT};")
        self.percent.setFixedWidth(52)
        self.percent.setAlignment(Qt.AlignRight | Qt.AlignVCenter)
        bar_row.addWidget(self.bar, 1)
        bar_row.addWidget(self.percent)
        self.stats = QLabel("速度 --   剩余 --")
        self.stats.setObjectName("muted")

        self.body().addLayout(header)
        self.body().addLayout(bar_row)
        self.body().addWidget(self.stats)
        self.setFixedHeight(112)

    def _toggle_log(self, checked: bool) -> None:
        if checked:
            if self._dialog is None:
                self._dialog = LogDialog(self.window())
                self._dialog.finished.connect(
                    lambda: self.log_button.setChecked(False))
            self._dialog.set_lines(self._history)
            self._dialog.show()
            self._dialog.raise_()
        elif self._dialog is not None:
            self._dialog.hide()

    def reset(self) -> None:
        self._running = False
        self.status_dot.setStyleSheet(f"color: {DIM}; font-size: 11px;")
        self.status_text.setText("空闲")
        self.detail.setText("选择视频后即可开始")
        self.job_label.setText("")
        self.bar.setValue(0)
        self.percent.setText("0%")
        self.stats.setText("速度 --   剩余 --")

    def begin(self, name: str, index: int, total: int) -> None:
        self._running = True
        self.status_dot.setStyleSheet(f"color: {ACCENT}; font-size: 11px;")
        self.status_text.setText("正在转码")
        self.detail.setText(name)
        self.job_label.setText(f"{index} / {total}")
        self.bar.setValue(0)
        self.percent.setText("0%")
        self.stats.setText("速度 --   剩余 --")

    def update_progress(self, percent: float, speed: str, eta: str) -> None:
        self.bar.setValue(int(percent))
        self.percent.setText(f"{percent:.0f}%")
        self.stats.setText(f"速度 {speed}   剩余 {eta}")

    def finish(self, ok: int, failed: int, deleted: int) -> None:
        self._running = False
        if failed:
            self.status_dot.setStyleSheet(f"color: {DANGER}; font-size: 11px;")
            self.status_text.setText("部分失败")
        else:
            self.status_dot.setStyleSheet(f"color: {SUCCESS}; font-size: 11px;")
            self.status_text.setText("全部完成")
        parts = [f"成功 {ok}"]
        if failed:
            parts.append(f"失败 {failed}")
        if deleted:
            parts.append(f"已清理 {deleted} 个源文件")
        self.detail.setText(" · ".join(parts))
        self.job_label.setText("")

    def append_log(self, line: str) -> None:
        self._history.append(line)
        if len(self._history) > 1200:
            del self._history[:200]
        if self._dialog is not None and self._dialog.isVisible():
            self._dialog.append(line)
