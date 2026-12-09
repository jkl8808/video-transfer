"""浅色 / 深色主题、图标与样式表。"""
from __future__ import annotations

import os
import tempfile
from pathlib import Path

from PySide6.QtCore import QByteArray, Qt
from PySide6.QtGui import (
    QColor,
    QFont,
    QIcon,
    QLinearGradient,
    QPainter,
    QPainterPath,
    QPalette,
    QPixmap,
)
from PySide6.QtSvg import QSvgRenderer

FONT_STACK = [
    "Segoe UI", "Microsoft YaHei UI", "PingFang SC",
    "Noto Sans CJK SC", "Source Han Sans SC", "sans-serif",
]
MONO_STACK = ["JetBrains Mono", "Cascadia Mono", "Consolas", "Menlo", "monospace"]

LIGHT = {
    "BG": "#f3f5f9",
    "SIDEBAR": "#ffffff",
    "SURFACE": "#ffffff",
    "SURFACE_2": "#f7f9fc",
    "SURFACE_3": "#eef2f8",
    "BORDER": "#e3e8f0",
    "BORDER_STRONG": "#d2dbe8",
    "TEXT": "#1b2434",
    "MUTED": "#5f6d84",
    "DIM": "#97a2b4",
    "ACCENT": "#3b82f6",
    "ACCENT_HOVER": "#2f6fe0",
    "ACCENT_SOFT": "rgba(59,130,246,0.10)",
    "ACCENT_BORDER": "rgba(59,130,246,0.30)",
    "ACCENT_TEXT": "#2f6fe0",
    "SUCCESS": "#16a34a",
    "DANGER": "#dc2626",
    "WARN": "#d97706",
    "PRIMARY_TEXT": "#ffffff",
    "PRIMARY_DISABLED_BG": "#c3d7f9",
    "PRIMARY_DISABLED_TEXT": "#ffffff",
    "BTN_HOVER_BG": "#f5f8fc",
    "BTN_HOVER_BORDER": "#c3d0e2",
    "BTN_PRESSED_BG": "#eef2f8",
    "BTN_DISABLED_BG": "#f2f5f9",
    "BTN_DISABLED_BORDER": "#e3e8f0",
    "BTN_DISABLED_TEXT": "#a7b1c1",
    "INPUT_BG": "#ffffff",
    "INPUT_BORDER": "#dce3ed",
    "INPUT_HOVER": "#c9d4e3",
    "INPUT_FOCUS": "#7aa7f0",
    "INPUT_DISABLED_BG": "#f1f4f8",
    "SELECTION_BG": "#dbe7ff",
    "SELECTION_TEXT": "#1b2434",
    "POPUP_BG": "#ffffff",
    "POPUP_BORDER": "#dce3ed",
    "POPUP_SELECT": "#eaf1ff",
    "CHECK_TEXT": "#2c3a4f",
    "CHECK_BG": "#ffffff",
    "CHECK_BORDER": "#c6d0de",
    "CHECK_HOVER": "#8fa3bf",
    "CHECK_DISABLED_BG": "#f0f3f7",
    "CHECK_DISABLED_BORDER": "#e2e7ef",
    "CHECK_ICON": "#ffffff",
    "CHEVRON": "#5f6d84",
    "SLIDER_GROOVE": "#e5eaf2",
    "SLIDER_HANDLE": "#ffffff",
    "SLIDER_FROM": "#3b82f6",
    "SLIDER_TO": "#60a5fa",
    "PROGRESS_BG": "#e9eef5",
    "PROGRESS_FROM": "#3b82f6",
    "PROGRESS_TO": "#10b981",
    "ROW_BG": "#ffffff",
    "ROW_BORDER": "#e6ebf2",
    "ROW_HOVER": "#f7fafe",
    "ROW_HOVER_BORDER": "#cdd9e9",
    "ROW_SELECTED": "#eef4ff",
    "ROW_SELECTED_BORDER": "#7aa7f0",
    "NAV_ACTIVE_BG": "rgba(59,130,246,0.10)",
    "NAV_ACTIVE_BORDER": "rgba(59,130,246,0.22)",
    "GHOST_HOVER_BG": "#f1f4f9",
    "CHIP_BG": "#f3f6fb",
    "CHIP_BORDER": "#e0e7f1",
    "CHIP_TEXT": "#4a5b74",
    "DANGER_SOFT": "rgba(220,38,38,0.08)",
    "DANGER_BORDER": "rgba(220,38,38,0.30)",
    "LOG_BG": "#f8fafc",
    "LOG_BORDER": "#e3e8f0",
    "LOG_TEXT": "#4b5a72",
    "SCROLL": "#c9d3e2",
    "SCROLL_HOVER": "#aebbd0",
    "TOAST_BG": "#ffffff",
    "TOAST_BORDER": "#dce3ed",
    "TOAST_ERROR_BG": "#fff1f2",
    "TOAST_ERROR_BORDER": "rgba(220,38,38,0.35)",
    "TOAST_SUCCESS_BG": "#f0fdf4",
    "TOAST_SUCCESS_BORDER": "rgba(22,163,74,0.35)",
    "TOOLTIP_BG": "#ffffff",
    "TOOLTIP_BORDER": "#d2dbe8",
    "THUMB_FROM": "#eef2f8",
    "THUMB_TO": "#dfe6f0",
}

DARK = {
    "BG": "#0b0e14",
    "SIDEBAR": "#0d1119",
    "SURFACE": "#121722",
    "SURFACE_2": "#171d2b",
    "SURFACE_3": "#1d2536",
    "BORDER": "#202a3c",
    "BORDER_STRONG": "#2f3c56",
    "TEXT": "#e8edf7",
    "MUTED": "#8b95ab",
    "DIM": "#5d6a80",
    "ACCENT": "#5b8cff",
    "ACCENT_HOVER": "#7aa3ff",
    "ACCENT_SOFT": "rgba(91,140,255,0.14)",
    "ACCENT_BORDER": "rgba(91,140,255,0.35)",
    "ACCENT_TEXT": "#9dbcff",
    "SUCCESS": "#35d39a",
    "DANGER": "#ff6b7a",
    "WARN": "#f2b45c",
    "PRIMARY_TEXT": "#08101f",
    "PRIMARY_DISABLED_BG": "#24304a",
    "PRIMARY_DISABLED_TEXT": "#5f6d8a",
    "BTN_HOVER_BG": "#242e43",
    "BTN_HOVER_BORDER": "#3b4a68",
    "BTN_PRESSED_BG": "#1a2233",
    "BTN_DISABLED_BG": "#141a25",
    "BTN_DISABLED_BORDER": "#1e2636",
    "BTN_DISABLED_TEXT": "#5a6478",
    "INPUT_BG": "#0e131d",
    "INPUT_BORDER": "#232d40",
    "INPUT_HOVER": "#2e3b55",
    "INPUT_FOCUS": "#4a6ea8",
    "INPUT_DISABLED_BG": "#10151f",
    "SELECTION_BG": "#2b4a8f",
    "SELECTION_TEXT": "#ffffff",
    "POPUP_BG": "#131a26",
    "POPUP_BORDER": "#263149",
    "POPUP_SELECT": "#1e2c47",
    "CHECK_TEXT": "#c3ccdd",
    "CHECK_BG": "#0f141e",
    "CHECK_BORDER": "#39415a",
    "CHECK_HOVER": "#5a6a92",
    "CHECK_DISABLED_BG": "#121822",
    "CHECK_DISABLED_BORDER": "#262f42",
    "CHECK_ICON": "#08101f",
    "CHEVRON": "#8b95ab",
    "SLIDER_GROOVE": "#232d40",
    "SLIDER_HANDLE": "#dfe8ff",
    "SLIDER_FROM": "#4c7dff",
    "SLIDER_TO": "#6fa8ff",
    "PROGRESS_BG": "#0e131d",
    "PROGRESS_FROM": "#4c7dff",
    "PROGRESS_TO": "#67e0c4",
    "ROW_BG": "#121722",
    "ROW_BORDER": "#1e2738",
    "ROW_HOVER": "#141b28",
    "ROW_HOVER_BORDER": "#2c3a55",
    "ROW_SELECTED": "#121c2e",
    "ROW_SELECTED_BORDER": "#3f6fd8",
    "NAV_ACTIVE_BG": "rgba(91,140,255,0.13)",
    "NAV_ACTIVE_BORDER": "rgba(91,140,255,0.20)",
    "GHOST_HOVER_BG": "#161d2a",
    "CHIP_BG": "#182136",
    "CHIP_BORDER": "#24314b",
    "CHIP_TEXT": "#a9bbe0",
    "DANGER_SOFT": "rgba(255,107,122,0.08)",
    "DANGER_BORDER": "rgba(255,107,122,0.35)",
    "LOG_BG": "#0b1017",
    "LOG_BORDER": "#1c2534",
    "LOG_TEXT": "#93a0b8",
    "SCROLL": "#2a3448",
    "SCROLL_HOVER": "#3b4862",
    "TOAST_BG": "#182236",
    "TOAST_BORDER": "#2b3a56",
    "TOAST_ERROR_BG": "#2a1820",
    "TOAST_ERROR_BORDER": "rgba(255,107,122,0.45)",
    "TOAST_SUCCESS_BG": "#12281f",
    "TOAST_SUCCESS_BORDER": "rgba(53,211,154,0.40)",
    "TOOLTIP_BG": "#131a26",
    "TOOLTIP_BORDER": "#2f3c56",
    "THUMB_FROM": "#1b2334",
    "THUMB_TO": "#111722",
}

PALETTES = {"light": LIGHT, "dark": DARK}
CURRENT = "light"
PALETTE = dict(LIGHT)
globals().update(LIGHT)

_ASSET_DIR = Path(tempfile.gettempdir()) / "video-transfer-ui"


def set_palette(name: str) -> None:
    """在导入界面模块之前调用，确保各处取到当前主题的颜色。"""
    global CURRENT, PALETTE
    CURRENT = "dark" if str(name).strip().lower() == "dark" else "light"
    PALETTE = dict(PALETTES[CURRENT])
    globals().update(PALETTE)


def is_dark() -> bool:
    return CURRENT == "dark"


def ensure_assets() -> dict[str, str]:
    _ASSET_DIR.mkdir(parents=True, exist_ok=True)
    check = _ASSET_DIR / f"check-{CURRENT}.svg"
    chevron = _ASSET_DIR / f"chevron-{CURRENT}.svg"
    check.write_text(
        '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24">'
        f'<path d="M5 12.5l4.2 4.2L19 7" fill="none" stroke="{PALETTE["CHECK_ICON"]}" '
        'stroke-width="3.2" stroke-linecap="round" stroke-linejoin="round"/></svg>',
        encoding="utf-8",
    )
    chevron.write_text(
        '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24">'
        f'<path d="M6 9l6 6 6-6" fill="none" stroke="{PALETTE["CHEVRON"]}" stroke-width="2" '
        'stroke-linecap="round" stroke-linejoin="round"/></svg>',
        encoding="utf-8",
    )
    return {"check": check.as_posix(), "chevron": chevron.as_posix()}


# ---------------------------------------------------------------- 图标

_ICON_PATHS = {
    "play": '<path d="M8 5.4v13.2L19 12z" fill="{c}"/>',
    "sliders": (
        '<path d="M4 7h10M18 7h2M4 12h3M11 12h9M4 17h7M15 17h5" '
        'stroke="{c}" stroke-width="1.9" stroke-linecap="round"/>'
        '<circle cx="16" cy="7" r="2.1" fill="{c}"/>'
        '<circle cx="9" cy="12" r="2.1" fill="{c}"/>'
        '<circle cx="13" cy="17" r="2.1" fill="{c}"/>'
    ),
    "gear": (
        '<circle cx="12" cy="12" r="3.1" fill="none" stroke="{c}" stroke-width="1.8"/>'
        '<path d="M12 2.6v2.7M12 18.7v2.7M2.6 12h2.7M18.7 12h2.7'
        'M5.1 5.1l1.9 1.9M17 17l1.9 1.9M18.9 5.1L17 7M7 17l-1.9 1.9" '
        'stroke="{c}" stroke-width="1.8" stroke-linecap="round"/>'
    ),
    "refresh": (
        '<path d="M20 12a8 8 0 1 1-2.5-5.8" fill="none" stroke="{c}" '
        'stroke-width="1.9" stroke-linecap="round"/>'
        '<path d="M20 4.5V10h-5.4" fill="none" stroke="{c}" stroke-width="1.9" '
        'stroke-linecap="round" stroke-linejoin="round"/>'
    ),
    "folder": (
        '<path d="M3.5 6.5a1.8 1.8 0 0 1 1.8-1.8h4l2 2.2h7.4a1.8 1.8 0 0 1 1.8 1.8v8.7'
        'a1.8 1.8 0 0 1-1.8 1.8H5.3a1.8 1.8 0 0 1-1.8-1.8z" fill="none" '
        'stroke="{c}" stroke-width="1.8" stroke-linejoin="round"/>'
    ),
    "plus": '<path d="M12 5v14M5 12h14" stroke="{c}" stroke-width="2.1" stroke-linecap="round"/>',
    "trash": (
        '<path d="M4.5 7h15M9.5 7V4.8h5V7M6.5 7l.9 12.2a1.6 1.6 0 0 0 1.6 1.5h6'
        'a1.6 1.6 0 0 0 1.6-1.5L17.5 7M10 11v5.5M14 11v5.5" fill="none" '
        'stroke="{c}" stroke-width="1.7" stroke-linecap="round" stroke-linejoin="round"/>'
    ),
    "copy": (
        '<rect x="8.5" y="3.5" width="12" height="12" rx="2.2" fill="none" '
        'stroke="{c}" stroke-width="1.8"/>'
        '<path d="M15.5 19.5a2 2 0 0 1-2 2h-8a2 2 0 0 1-2-2v-8a2 2 0 0 1 2-2" '
        'fill="none" stroke="{c}" stroke-width="1.8" stroke-linecap="round"/>'
    ),
    "save": (
        '<path d="M5 3.5h11l3.5 3.5v13.5H5z" fill="none" stroke="{c}" '
        'stroke-width="1.8" stroke-linejoin="round"/>'
        '<path d="M8 3.5v6h7v-6M8 20.5v-6h8v6" fill="none" stroke="{c}" '
        'stroke-width="1.7" stroke-linejoin="round"/>'
    ),
    "chart": (
        '<path d="M4 19.5V10M9.3 19.5V4.5M14.7 19.5v-7M20 19.5v-11" '
        'stroke="{c}" stroke-width="2.2" stroke-linecap="round"/>'
    ),
    "check": (
        '<path d="M4.5 12.5l5 5L20 6.5" fill="none" stroke="{c}" '
        'stroke-width="2.3" stroke-linecap="round" stroke-linejoin="round"/>'
    ),
    "warning": (
        '<path d="M12 3.5L22 20.5H2z" fill="none" stroke="{c}" stroke-width="1.8" '
        'stroke-linejoin="round"/><path d="M12 9.5v4.6M12 17.4v.2" stroke="{c}" '
        'stroke-width="2" stroke-linecap="round"/>'
    ),
    "minimize": '<path d="M5 12h14" stroke="{c}" stroke-width="1.8" stroke-linecap="round"/>',
    "maximize": (
        '<rect x="5.5" y="5.5" width="13" height="13" rx="1.4" fill="none" '
        'stroke="{c}" stroke-width="1.6"/>'
    ),
    "restore": (
        '<rect x="8.5" y="8.5" width="9.5" height="9.5" rx="1.2" fill="none" '
        'stroke="{c}" stroke-width="1.6"/>'
        '<path d="M6 15.5V6h9.5" fill="none" stroke="{c}" stroke-width="1.6" '
        'stroke-linecap="round"/>'
    ),
    "close": (
        '<path d="M6.5 6.5l11 11M17.5 6.5l-11 11" stroke="{c}" '
        'stroke-width="1.9" stroke-linecap="round"/>'
    ),
}

_icon_cache: dict[tuple[str, str, int], QIcon] = {}


def icon(name: str, color: str | None = None, size: int = 18) -> QIcon:
    color = color or PALETTE["MUTED"]
    key = (name, color, size)
    if key in _icon_cache:
        return _icon_cache[key]
    body = _ICON_PATHS.get(name, _ICON_PATHS["play"]).replace("{c}", color)
    svg = (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24" '
           f'width="24" height="24">{body}</svg>')
    renderer = QSvgRenderer(QByteArray(svg.encode("utf-8")))
    scale = 2
    pixmap = QPixmap(size * scale, size * scale)
    pixmap.fill(Qt.transparent)
    painter = QPainter(pixmap)
    painter.setRenderHint(QPainter.Antialiasing)
    renderer.render(painter)
    painter.end()
    pixmap.setDevicePixelRatio(scale)
    result = QIcon(pixmap)
    _icon_cache[key] = result
    return result


def brand_pixmap(size: int = 40) -> QPixmap:
    pm = QPixmap(size * 2, size * 2)
    pm.setDevicePixelRatio(2)
    pm.fill(Qt.transparent)
    painter = QPainter(pm)
    painter.setRenderHint(QPainter.Antialiasing)
    gradient = QLinearGradient(0, 0, size, size)
    gradient.setColorAt(0, QColor("#6fa0ff"))
    gradient.setColorAt(1, QColor("#4a76e8"))
    path = QPainterPath()
    path.addRoundedRect(0, 0, size, size, size * 0.28, size * 0.28)
    painter.fillPath(path, gradient)
    triangle = QPainterPath()
    triangle.moveTo(size * 0.40, size * 0.30)
    triangle.lineTo(size * 0.72, size * 0.50)
    triangle.lineTo(size * 0.40, size * 0.70)
    triangle.closeSubpath()
    painter.fillPath(triangle, QColor("#08101f"))
    painter.end()
    return pm


def app_icon() -> QIcon:
    svg = (
        '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 64 64">'
        '<rect width="64" height="64" rx="16" fill="#5b8cff"/>'
        '<path d="M25 18v28l22-14z" fill="#0b0e14"/></svg>'
    )
    renderer = QSvgRenderer(QByteArray(svg.encode("utf-8")))
    pixmap = QPixmap(256, 256)
    pixmap.fill(Qt.transparent)
    painter = QPainter(pixmap)
    painter.setRenderHint(QPainter.Antialiasing)
    renderer.render(painter)
    painter.end()
    return QIcon(pixmap)


def apply_native_titlebar(window, dark: bool | None = None) -> None:
    """Windows 下强制标题栏使用深色/浅色，避免白条配深色界面。"""
    if os.name != "nt":
        return
    if dark is None:
        dark = is_dark()
    try:
        import ctypes
        hwnd = int(window.winId())
        value = ctypes.c_int(1 if dark else 0)
        for attribute in (20, 19):  # Win10 20H1+ / Win10 1809+
            ctypes.windll.dwmapi.DwmSetWindowAttribute(
                hwnd, attribute, ctypes.byref(value), ctypes.sizeof(value))
    except Exception:  # noqa: BLE001, S110 - 标题栏颜色失败不影响功能
        pass


# ---------------------------------------------------------------- 样式表

def build_qss() -> str:
    assets = ensure_assets()
    p = PALETTE
    return f"""
* {{ outline: none; }}
QWidget {{ color: {p['TEXT']}; }}
QMainWindow, QDialog, #contentRoot {{ background: {p['BG']}; }}
#sidebar {{ background: {p['SIDEBAR']}; border-right: 1px solid {p['BORDER']}; }}
#contentRoot {{ background: {p['BG']}; }}

QFrame#card {{ background: {p['SURFACE']}; border: 1px solid {p['BORDER']}; border-radius: 14px; }}
QFrame#divider {{ background: {p['BORDER']}; max-height: 1px; min-height: 1px; border: none; }}

QLabel#pageTitle {{ font-size: 26px; font-weight: 700; color: {p['TEXT']}; }}
QLabel#pageSubtitle {{ color: {p['MUTED']}; font-size: 12px; }}
QLabel#section {{ font-size: 13px; font-weight: 600; color: {p['TEXT']}; }}
QLabel#cardTitle {{ font-size: 14px; font-weight: 600; color: {p['TEXT']}; }}
QLabel#muted {{ color: {p['MUTED']}; font-size: 11px; }}
QLabel#dim {{ color: {p['DIM']}; font-size: 11px; }}
QLabel#mono {{ font-family: "JetBrains Mono", "Cascadia Mono", "Consolas", monospace;
               color: {p['MUTED']}; font-size: 11px; }}
QLabel#brand {{ font-size: 16px; font-weight: 700; letter-spacing: 0.3px; color: {p['TEXT']}; }}
QLabel#brandSub {{ color: {p['DIM']}; font-size: 10px; }}
QLabel#bigValue {{ font-size: 30px; font-weight: 700; color: {p['TEXT']}; }}
QLabel#chip {{
    background: {p['CHIP_BG']}; color: {p['CHIP_TEXT']}; border: 1px solid {p['CHIP_BORDER']};
    border-radius: 9px; padding: 3px 9px; font-size: 11px;
}}
QLabel#chipAccent {{
    background: {p['ACCENT_SOFT']}; color: {p['ACCENT_TEXT']};
    border: 1px solid {p['ACCENT_BORDER']};
    border-radius: 9px; padding: 3px 9px; font-size: 11px;
}}
QLabel#dotGood {{ color: {p['SUCCESS']}; font-size: 12px; }}
QLabel#dotBad {{ color: {p['DANGER']}; font-size: 12px; }}

QFrame#titleBar {{ background: {p['SURFACE']}; border-bottom: 1px solid {p['BORDER']}; }}
QLabel#titleBarTitle {{ font-size: 12px; font-weight: 600; color: {p['TEXT']}; }}
QLabel#titleBarSub {{ font-size: 10px; color: {p['DIM']}; }}
QToolButton#winBtn {{ background: transparent; border: none; border-radius: 6px; }}
QToolButton#winBtn:hover {{ background: {p['GHOST_HOVER_BG']}; }}
QToolButton#winBtn:pressed {{ background: {p['SURFACE_3']}; }}
QToolButton#winClose {{ background: transparent; border: none; border-radius: 6px; }}
QToolButton#winClose:hover {{ background: {p['DANGER_SOFT']}; }}
QDialog#quickDialog {{ border: 1px solid {p['BORDER']}; }}

QPushButton {{
    background: {p['SURFACE_3']}; border: 1px solid {p['BORDER_STRONG']};
    border-radius: 9px; padding: 8px 14px; font-size: 12px; color: {p['TEXT']};
}}
QPushButton:hover {{ background: {p['BTN_HOVER_BG']}; border-color: {p['BTN_HOVER_BORDER']}; }}
QPushButton:pressed {{ background: {p['BTN_PRESSED_BG']}; }}
QPushButton:disabled {{ color: {p['BTN_DISABLED_TEXT']}; background: {p['BTN_DISABLED_BG']};
                        border-color: {p['BTN_DISABLED_BORDER']}; }}

QPushButton#primary {{
    background: {p['ACCENT']}; border: 1px solid {p['ACCENT']}; color: {p['PRIMARY_TEXT']};
    font-weight: 700; font-size: 13px; padding: 11px 18px;
}}
QPushButton#primary:hover {{ background: {p['ACCENT_HOVER']}; border-color: {p['ACCENT_HOVER']}; }}
QPushButton#primary:pressed {{ background: {p['ACCENT_HOVER']}; }}
QPushButton#primary:disabled {{ background: {p['PRIMARY_DISABLED_BG']};
                               border-color: {p['PRIMARY_DISABLED_BG']};
                               color: {p['PRIMARY_DISABLED_TEXT']}; }}

QPushButton#ghost {{
    background: transparent; border: 1px solid transparent; color: {p['MUTED']};
    padding: 7px 10px;
}}
QPushButton#ghost:hover {{ background: {p['GHOST_HOVER_BG']}; color: {p['TEXT']}; }}
QPushButton#ghost:checked {{ background: {p['ACCENT_SOFT']}; color: {p['ACCENT_TEXT']}; }}

QPushButton#danger {{ color: {p['DANGER']}; border-color: {p['DANGER_BORDER']};
                      background: {p['DANGER_SOFT']}; }}
QPushButton#danger:hover {{ background: {p['DANGER_SOFT']}; border-color: {p['DANGER']}; }}

QPushButton#nav {{
    text-align: left; padding: 10px 14px; border-radius: 10px;
    background: transparent; border: 1px solid transparent;
    color: {p['MUTED']}; font-size: 13px;
}}
QPushButton#nav:hover {{ background: {p['GHOST_HOVER_BG']}; color: {p['TEXT']}; }}
QPushButton#nav[active="true"] {{
    background: {p['NAV_ACTIVE_BG']}; color: {p['TEXT']}; font-weight: 600;
    border-color: {p['NAV_ACTIVE_BORDER']};
}}

QLineEdit, QComboBox, QSpinBox, QDoubleSpinBox {{
    background: {p['INPUT_BG']}; border: 1px solid {p['INPUT_BORDER']}; border-radius: 9px;
    padding: 8px 11px; selection-background-color: {p['SELECTION_BG']};
    selection-color: {p['SELECTION_TEXT']}; min-height: 18px; color: {p['TEXT']};
}}
QLineEdit:hover, QComboBox:hover, QSpinBox:hover {{ border-color: {p['INPUT_HOVER']}; }}
QLineEdit:focus, QComboBox:focus, QSpinBox:focus {{ border-color: {p['INPUT_FOCUS']}; }}
QLineEdit:disabled, QComboBox:disabled {{ color: {p['DIM']}; background: {p['INPUT_DISABLED_BG']}; }}
QComboBox::drop-down {{ border: none; width: 26px; }}
QComboBox::down-arrow {{ image: url("{assets['chevron']}"); width: 12px; height: 12px; }}
QComboBox QAbstractItemView {{
    background: {p['POPUP_BG']}; border: 1px solid {p['POPUP_BORDER']}; border-radius: 8px;
    padding: 4px; selection-background-color: {p['POPUP_SELECT']}; outline: 0;
    color: {p['TEXT']};
}}
QComboBox QAbstractItemView::item {{ padding: 7px 10px; border-radius: 5px; }}

QCheckBox {{ spacing: 9px; color: {p['CHECK_TEXT']}; font-size: 12px; }}
QCheckBox::indicator {{
    width: 18px; height: 18px; border-radius: 5px;
    border: 1px solid {p['CHECK_BORDER']}; background: {p['CHECK_BG']};
}}
QCheckBox::indicator:hover {{ border-color: {p['CHECK_HOVER']}; }}
QCheckBox::indicator:checked {{
    background: {p['ACCENT']}; border-color: {p['ACCENT']};
    image: url("{assets['check']}");
}}
QCheckBox::indicator:disabled {{ border-color: {p['CHECK_DISABLED_BORDER']};
                                background: {p['CHECK_DISABLED_BG']}; }}

QRadioButton {{ spacing: 9px; color: {p['CHECK_TEXT']}; font-size: 12px; }}
QRadioButton::indicator {{
    width: 18px; height: 18px; border-radius: 9px;
    border: 1px solid {p['CHECK_BORDER']}; background: {p['CHECK_BG']};
}}
QRadioButton::indicator:hover {{ border-color: {p['CHECK_HOVER']}; }}
QRadioButton::indicator:checked {{
    border: 2px solid {p['ACCENT']};
    background: qradialgradient(cx:0.5, cy:0.5, radius:0.5, fx:0.5, fy:0.5,
        stop:0 {p['ACCENT']}, stop:0.42 {p['ACCENT']}, stop:0.46 {p['CHECK_BG']}, stop:1 {p['CHECK_BG']});
}}

QSlider::groove:horizontal {{ height: 4px; background: {p['SLIDER_GROOVE']}; border-radius: 2px; }}
QSlider::sub-page:horizontal {{
    background: qlineargradient(x1:0,y1:0,x2:1,y2:0, stop:0 {p['SLIDER_FROM']}, stop:1 {p['SLIDER_TO']});
    border-radius: 2px;
}}
QSlider::handle:horizontal {{
    width: 14px; height: 14px; margin: -6px 0; border-radius: 8px;
    background: {p['SLIDER_HANDLE']}; border: 2px solid {p['ACCENT']};
}}
QSlider::handle:horizontal:hover {{ background: {p['SURFACE']}; }}

QProgressBar {{
    background: {p['PROGRESS_BG']}; border: none; border-radius: 4px;
    min-height: 8px; max-height: 8px; text-align: center; color: transparent;
}}
QProgressBar::chunk {{
    background: qlineargradient(x1:0,y1:0,x2:1,y2:0, stop:0 {p['PROGRESS_FROM']}, stop:1 {p['PROGRESS_TO']});
    border-radius: 4px;
}}

QFrame#videoRow {{ background: {p['ROW_BG']}; border: 1px solid {p['ROW_BORDER']}; border-radius: 12px; }}
QFrame#videoRow:hover {{ background: {p['ROW_HOVER']}; border-color: {p['ROW_HOVER_BORDER']}; }}
QFrame#videoRow[selected="true"] {{ background: {p['ROW_SELECTED']}; border-color: {p['ROW_SELECTED_BORDER']}; }}

QListWidget {{ background: transparent; border: none; }}
QListWidget#profileList::item {{
    padding: 11px 12px; border-radius: 9px; color: {p['MUTED']}; margin: 2px 0;
}}
QListWidget#profileList::item:hover {{ background: {p['SURFACE_2']}; color: {p['TEXT']}; }}
QListWidget#profileList::item:selected {{ background: {p['ACCENT_SOFT']}; color: {p['TEXT']}; font-weight: 600; }}

QPlainTextEdit {{
    background: {p['LOG_BG']}; border: 1px solid {p['LOG_BORDER']}; border-radius: 10px;
    font-family: "JetBrains Mono", "Cascadia Mono", "Consolas", monospace;
    font-size: 11px; color: {p['LOG_TEXT']}; padding: 8px;
}}

QScrollArea {{ background: transparent; border: none; }}
QScrollArea > QWidget > QWidget {{ background: transparent; }}
QScrollBar:vertical {{ background: transparent; width: 10px; margin: 2px; }}
QScrollBar::handle:vertical {{ background: {p['SCROLL']}; border-radius: 3px; min-height: 28px; }}
QScrollBar::handle:vertical:hover {{ background: {p['SCROLL_HOVER']}; }}
QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical {{ height: 0; }}
QScrollBar::add-page:vertical, QScrollBar::sub-page:vertical {{ background: transparent; }}
QScrollBar:horizontal {{ background: transparent; height: 10px; margin: 2px; }}
QScrollBar::handle:horizontal {{ background: {p['SCROLL']}; border-radius: 3px; min-width: 28px; }}
QScrollBar::add-line:horizontal, QScrollBar::sub-line:horizontal {{ width: 0; }}

QFrame#toast {{ background: {p['TOAST_BG']}; border: 1px solid {p['TOAST_BORDER']}; border-radius: 12px; }}
QFrame#toast[level="error"] {{ background: {p['TOAST_ERROR_BG']}; border-color: {p['TOAST_ERROR_BORDER']}; }}
QFrame#toast[level="success"] {{ background: {p['TOAST_SUCCESS_BG']}; border-color: {p['TOAST_SUCCESS_BORDER']}; }}

QSplitter::handle {{ background: transparent; }}

QToolTip {{
    background: {p['TOOLTIP_BG']}; color: {p['TEXT']}; border: 1px solid {p['TOOLTIP_BORDER']};
    border-radius: 6px; padding: 6px 8px;
}}
QMessageBox {{ background: {p['SURFACE']}; }}
"""


def apply_theme(app) -> None:
    app.setStyle("Fusion")
    font = QFont()
    font.setFamilies(FONT_STACK)
    font.setPointSize(10)
    app.setFont(font)

    palette = QPalette()
    palette.setColor(QPalette.Window, QColor(PALETTE["BG"]))
    palette.setColor(QPalette.WindowText, QColor(PALETTE["TEXT"]))
    palette.setColor(QPalette.Base, QColor(PALETTE["SURFACE"]))
    palette.setColor(QPalette.AlternateBase, QColor(PALETTE["SURFACE_2"]))
    palette.setColor(QPalette.Text, QColor(PALETTE["TEXT"]))
    palette.setColor(QPalette.Button, QColor(PALETTE["SURFACE_3"]))
    palette.setColor(QPalette.ButtonText, QColor(PALETTE["TEXT"]))
    palette.setColor(QPalette.Highlight, QColor(PALETTE["ACCENT"]))
    palette.setColor(QPalette.HighlightedText, QColor(PALETTE["PRIMARY_TEXT"]))
    palette.setColor(QPalette.ToolTipBase, QColor(PALETTE["TOOLTIP_BG"]))
    palette.setColor(QPalette.ToolTipText, QColor(PALETTE["TEXT"]))
    palette.setColor(QPalette.PlaceholderText, QColor(PALETTE["DIM"]))
    palette.setColor(QPalette.Disabled, QPalette.Text, QColor(PALETTE["DIM"]))
    palette.setColor(QPalette.Disabled, QPalette.WindowText, QColor(PALETTE["DIM"]))
    app.setPalette(palette)
    app.setStyleSheet(build_qss())
