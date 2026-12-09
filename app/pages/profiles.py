from __future__ import annotations

import copy
import shlex
from pathlib import Path

from PySide6.QtCore import QSize, Qt, Signal
from PySide6.QtWidgets import (
    QCheckBox,
    QComboBox,
    QFrame,
    QGridLayout,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QListWidget,
    QListWidgetItem,
    QMessageBox,
    QPlainTextEdit,
    QScrollArea,
    QSlider,
    QVBoxLayout,
    QWidget,
)

from .. import media
from ..config import ENCODERS, PRESETS, RESOLUTIONS, Config
from ..theme import TEXT
from ..widgets import Card, button, divider, label


def _field_label(text: str) -> QLabel:
    widget = QLabel(text)
    widget.setObjectName("muted")
    widget.setAlignment(Qt.AlignLeft | Qt.AlignVCenter)
    widget.setMinimumWidth(78)
    return widget


class ProfilesPage(QWidget):
    profilesChanged = Signal()

    def __init__(self, config: Config, toast, parent: QWidget | None = None):
        super().__init__(parent)
        self.config = config
        self.toast = toast
        self.current_name = ""
        self._loading = False
        self._dirty = False

        self._build()
        self._reload_list()

    # ------------------------------------------------------------ 构建
    def _build(self) -> None:
        root = QVBoxLayout(self)
        root.setContentsMargins(26, 22, 26, 22)
        root.setSpacing(16)

        header = QVBoxLayout()
        header.setSpacing(3)
        header.addWidget(label("输出流程", "pageTitle"))
        header.addWidget(label("配置编码器、分辨率与音轨，保存后可在转码页直接使用", "pageSubtitle"))
        root.addLayout(header)

        body = QHBoxLayout()
        body.setSpacing(16)
        body.addWidget(self._build_list_card())
        body.addWidget(self._build_form_card(), 1)
        root.addLayout(body, 1)

    def _build_list_card(self) -> Card:
        card = Card(padding=14, spacing=10)
        card.setFixedWidth(252)

        card.body().addWidget(label("流程列表", "cardTitle"))
        self.list = QListWidget()
        self.list.setObjectName("profileList")
        self.list.setFrameShape(QFrame.NoFrame)
        self.list.currentRowChanged.connect(self._on_select)
        card.body().addWidget(self.list, 1)

        row = QHBoxLayout()
        row.setSpacing(6)
        add_btn = button("新建", icon_name="plus", role="ghost")
        add_btn.clicked.connect(self._new_profile)
        dup_btn = button("复制", icon_name="copy", role="ghost")
        dup_btn.clicked.connect(self._duplicate_profile)
        del_btn = button("", icon_name="trash", role="danger")
        del_btn.setFixedWidth(38)
        del_btn.setToolTip("删除当前流程")
        del_btn.clicked.connect(self._delete_profile)
        row.addWidget(add_btn)
        row.addWidget(dup_btn)
        row.addStretch(1)
        row.addWidget(del_btn)
        card.body().addLayout(row)
        return card

    def _build_form_card(self) -> Card:
        card = Card(padding=18, spacing=12)

        head = QHBoxLayout()
        head.addWidget(label("流程参数", "cardTitle"))
        head.addStretch(1)
        self.dirty_chip = label("未保存", "chipAccent")
        self.dirty_chip.hide()
        head.addWidget(self.dirty_chip)
        card.body().addLayout(head)

        self.scroll = QScrollArea()
        self.scroll.setWidgetResizable(True)
        self.scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self.scroll.setFrameShape(QFrame.NoFrame)
        content = QWidget()
        self.form = QVBoxLayout(content)
        self.form.setContentsMargins(0, 2, 8, 2)
        self.form.setSpacing(14)
        self._build_basic_section()
        self._build_video_section()
        self._build_audio_section()
        self._build_preview_section()
        self.form.addStretch(1)
        self.scroll.setWidget(content)
        card.body().addWidget(self.scroll, 1)

        card.body().addWidget(divider())
        actions = QHBoxLayout()
        actions.setSpacing(10)
        self.hint = label("", "dim")
        actions.addWidget(self.hint, 1)
        revert_btn = button("撤销修改")
        revert_btn.clicked.connect(self._revert)
        save_btn = button("保存流程", icon_name="save", role="primary")
        save_btn.clicked.connect(self._save_clicked)
        actions.addWidget(revert_btn)
        actions.addWidget(save_btn)
        card.body().addLayout(actions)
        return card

    def _build_basic_section(self) -> None:
        self.form.addWidget(label("基础信息", "section"))
        grid = QGridLayout()
        grid.setHorizontalSpacing(12)
        grid.setVerticalSpacing(10)
        grid.setColumnStretch(1, 1)

        self.name_edit = QLineEdit()
        self.name_edit.setPlaceholderText("流程名称，会显示在转码页")
        self.name_edit.textChanged.connect(self._touch)
        grid.addWidget(_field_label("名称"), 0, 0)
        grid.addWidget(self.name_edit, 0, 1, 1, 3)

        self.desc_edit = QLineEdit()
        self.desc_edit.setPlaceholderText("一句话描述这个流程")
        self.desc_edit.textChanged.connect(self._touch)
        grid.addWidget(_field_label("描述"), 1, 0)
        grid.addWidget(self.desc_edit, 1, 1, 1, 3)

        self.ext_edit = QLineEdit()
        self.ext_edit.setPlaceholderText("mp4")
        self.ext_edit.setFixedWidth(90)
        self.ext_edit.textChanged.connect(self._touch)
        grid.addWidget(_field_label("输出格式"), 2, 0)
        grid.addWidget(self.ext_edit, 2, 1)
        grid.addWidget(label("扩展名，不含点，例如 mp4 / m4a / mkv", "dim"), 2, 2, 1, 2)
        self.form.addLayout(grid)
        self.form.addWidget(divider())

    def _build_video_section(self) -> None:
        self.form.addWidget(label("视频", "section"))
        self.video_box = QCheckBox("输出视频轨（取消勾选则只导出音频）")
        self.video_box.toggled.connect(self._touch)
        self.video_box.toggled.connect(self._update_enabled)
        self.form.addWidget(self.video_box)

        grid = QGridLayout()
        grid.setHorizontalSpacing(12)
        grid.setVerticalSpacing(10)
        grid.setColumnStretch(1, 1)
        grid.setColumnStretch(3, 1)

        self.encoder_combo = QComboBox()
        for key, data in ENCODERS.items():
            self.encoder_combo.addItem(data["label"], key)
        self.encoder_combo.currentIndexChanged.connect(self._touch)
        self.encoder_combo.currentIndexChanged.connect(self._update_preview)
        grid.addWidget(_field_label("编码器"), 0, 0)
        grid.addWidget(self.encoder_combo, 0, 1, 1, 3)

        self.res_combo = QComboBox()
        for key, data in RESOLUTIONS.items():
            self.res_combo.addItem(data["label"], key)
        self.res_combo.currentIndexChanged.connect(self._touch)
        self.res_combo.currentIndexChanged.connect(self._update_preview)
        grid.addWidget(_field_label("分辨率"), 1, 0)
        grid.addWidget(self.res_combo, 1, 1)

        self.preset_combo = QComboBox()
        self.preset_combo.addItems(PRESETS)
        self.preset_combo.currentIndexChanged.connect(self._touch)
        self.preset_combo.currentIndexChanged.connect(self._update_preview)
        grid.addWidget(_field_label("预设"), 1, 2)
        grid.addWidget(self.preset_combo, 1, 3)

        quality_row = QHBoxLayout()
        quality_row.setSpacing(10)
        self.quality_slider = QSlider(Qt.Horizontal)
        self.quality_slider.setRange(15, 35)
        self.quality_slider.setPageStep(1)
        self.quality_slider.valueChanged.connect(self._touch)
        self.quality_slider.valueChanged.connect(self._update_preview)
        self.quality_value = QLabel("23")
        self.quality_value.setFixedWidth(28)
        self.quality_value.setAlignment(Qt.AlignRight | Qt.AlignVCenter)
        self.quality_value.setStyleSheet(f"color: {TEXT}; font-weight: 600;")
        self.quality_slider.valueChanged.connect(
            lambda v: self.quality_value.setText(str(v)))
        quality_row.addWidget(self.quality_slider, 1)
        quality_row.addWidget(self.quality_value)
        grid.addWidget(_field_label("画质"), 2, 0)
        grid.addLayout(quality_row, 2, 1, 1, 2)
        grid.addWidget(label("数值越小画质越高", "dim"), 2, 3)

        self.extra_edit = QLineEdit()
        self.extra_edit.setPlaceholderText("可选，追加 FFmpeg 参数，例如 -movflags +faststart")
        self.extra_edit.textChanged.connect(self._touch)
        self.extra_edit.textChanged.connect(self._update_preview)
        grid.addWidget(_field_label("高级参数"), 3, 0)
        grid.addWidget(self.extra_edit, 3, 1, 1, 3)

        self.form.addLayout(grid)
        self._video_widgets = [
            self.encoder_combo, self.res_combo, self.preset_combo,
            self.quality_slider, self.extra_edit,
        ]
        self.form.addWidget(divider())

    def _build_audio_section(self) -> None:
        self.form.addWidget(label("音轨", "section"))
        self.audio_grid = QGridLayout()
        self.audio_grid.setHorizontalSpacing(14)
        self.audio_grid.setVerticalSpacing(8)
        self.audio_boxes: list[QCheckBox] = []
        for index in range(6):
            box = QCheckBox(f"T{index + 1} · {self.config.track_label(index + 1)}")
            box.toggled.connect(self._touch)
            self.audio_boxes.append(box)
            self.audio_grid.addWidget(box, index // 3, index % 3)
        self.form.addLayout(self.audio_grid)

        self.merge_box = QCheckBox("将勾选的多条音轨混合为一条")
        self.merge_box.setToolTip("使用 amix 混音；不勾选则分别作为独立音轨输出")
        self.merge_box.toggled.connect(self._touch)
        self.form.addWidget(self.merge_box)
        self.form.addWidget(divider())

    def _build_preview_section(self) -> None:
        head = QHBoxLayout()
        head.addWidget(label("命令预览", "section"))
        head.addStretch(1)
        head.addWidget(label("只读 · 保存后生效", "dim"))
        self.form.addLayout(head)
        self.preview = QPlainTextEdit()
        self.preview.setReadOnly(True)
        self.preview.setFixedHeight(88)
        self.preview.setLineWrapMode(QPlainTextEdit.WidgetWidth)
        self.form.addWidget(self.preview)

    # ------------------------------------------------------------ 列表
    def _reload_list(self, select: str | None = None) -> None:
        self._loading = True
        self.list.clear()
        names = self.config.profile_names()
        for name in names:
            item = QListWidgetItem(name)
            item.setData(Qt.UserRole, name)
            item.setSizeHint(QSize(0, 38))
            profile = self.config.profile(name)
            item.setToolTip(profile.get("desc", ""))
            self.list.addItem(item)
        target = select if select in names else (names[0] if names else None)
        if target:
            self.list.setCurrentRow(names.index(target))
        self._loading = False
        if target:
            self._load_profile(target)
            self._dirty = False
            self._set_dirty_ui()

    def _on_select(self, row: int) -> None:
        if self._loading or row < 0:
            return
        item = self.list.item(row)
        if item is None:
            return
        name = item.data(Qt.UserRole)
        if name == self.current_name:
            return
        if not self._maybe_save():
            self._loading = True
            names = self.config.profile_names()
            self.list.setCurrentRow(names.index(self.current_name)
                                    if self.current_name in names else 0)
            self._loading = False
            return
        self._load_profile(name)
        self._dirty = False
        self._set_dirty_ui()

    def _load_profile(self, name: str) -> None:
        profile = self.config.profile(name)
        self.current_name = name
        self._loading = True

        self.name_edit.setText(name)
        self.desc_edit.setText(profile.get("desc", ""))
        self.ext_edit.setText(profile.get("ext", "mp4"))
        self.video_box.setChecked(bool(profile.get("video", True)))
        self._set_combo(self.encoder_combo, profile.get("encoder", "qsv_hevc"))
        self._set_combo(self.res_combo, profile.get("resolution", "source"))
        self._set_combo(self.preset_combo, profile.get("preset", "veryfast"))
        self.quality_slider.setValue(int(profile.get("quality", 23)))

        tracks = [int(t) for t in profile.get("audio_tracks") or []]
        for index, box in enumerate(self.audio_boxes):
            box.setChecked((index + 1) in tracks)
        self.merge_box.setChecked(bool(profile.get("merge_audio", False)))
        self.extra_edit.setText(" ".join(profile.get("extra_args") or []))
        if self.list.currentRow() < 0:
            names = self.config.profile_names()
            if name in names:
                self.list.setCurrentRow(names.index(name))

        self._loading = False
        self._update_enabled()
        self._update_preview()

    @staticmethod
    def _set_combo(combo: QComboBox, value: str) -> None:
        index = combo.findData(value)
        combo.setCurrentIndex(max(index, 0))

    def refresh_labels(self) -> None:
        for index, box in enumerate(self.audio_boxes):
            box.setText(f"T{index + 1} · {self.config.track_label(index + 1)}")

    # ------------------------------------------------------------ 表单状态
    def _touch(self, *_args) -> None:
        if self._loading:
            return
        self._dirty = True
        self._set_dirty_ui()
        self._update_preview()

    def _set_dirty_ui(self) -> None:
        self.dirty_chip.setVisible(self._dirty)
        self.hint.setText("有未保存的修改" if self._dirty else "已保存")

    def _update_enabled(self) -> None:
        enabled = self.video_box.isChecked()
        for widget in (self.encoder_combo, self.res_combo,
                       self.preset_combo, self.quality_slider):
            widget.setEnabled(enabled)

    def _collect(self) -> dict:
        tracks = [i + 1 for i, box in enumerate(self.audio_boxes) if box.isChecked()]
        merge = self.merge_box.isChecked() and len(tracks) > 1
        video = self.video_box.isChecked()
        ext = self.ext_edit.text().strip().lstrip(".") or ("mp4" if video else "m4a")

        extra_text = self.extra_edit.text().strip()
        try:
            extra = shlex.split(extra_text)
        except ValueError:
            extra = extra_text.split()

        profile = {
            "desc": self.desc_edit.text().strip(),
            "video": video,
            "map_video": "0:v:0" if video else None,
            "audio_tracks": tracks,
            "merge_audio": merge,
            "ext": ext,
            "encoder": self.encoder_combo.currentData() or "qsv_hevc",
            "resolution": self.res_combo.currentData() or "source",
            "quality": int(self.quality_slider.value()),
            "preset": self.preset_combo.currentText(),
            "extra_args": extra,
            "ffmpeg_args": media.build_encoder_args(
                {"video": video, "encoder": self.encoder_combo.currentData(),
                 "resolution": self.res_combo.currentData(),
                 "quality": self.quality_slider.value(),
                 "preset": self.preset_combo.currentText()}),
        }
        return profile

    def _update_preview(self, *_args) -> None:
        if self._loading:
            return
        profile = self._collect()
        try:
            cmd = media.build_command(
                "ffmpeg", profile, Path("input.mp4"), Path(f"output.{profile['ext']}"), None)
            self.preview.setPlainText(media.format_command(cmd))
        except Exception:  # noqa: BLE001 - 预览不能因为参数组合失败而崩溃
            self.preview.setPlainText("参数无效")

    # ------------------------------------------------------------ 操作
    def _save_clicked(self) -> None:
        if self._save_current():
            self.toast.show_message("流程已保存", "success")

    def _persist(self) -> bool:
        try:
            self.config.save()
            return True
        except OSError as exc:
            self.toast.show_message(f"配置保存失败: {exc}", "error")
            return False

    def _save_current(self) -> bool:
        name = self.name_edit.text().strip()
        if not name:
            self.toast.show_message("流程名称不能为空", "error")
            return False
        old = self.current_name
        if name != old and name in self.config.profiles:
            self.toast.show_message(f"流程「{name}」已存在", "error")
            return False

        profile = self._collect()
        if not profile["video"] and not profile["audio_tracks"]:
            self.toast.show_message("请至少选择视频轨或一条音轨", "error")
            return False

        if name != old:
            self.config.rename_profile(old, name)
        self.config.put_profile(name, profile)
        if not self._persist():
            return False
        self.current_name = name
        self._dirty = False
        self._set_dirty_ui()
        self._reload_list(select=name)
        self.profilesChanged.emit()
        return True

    def _revert(self) -> None:
        if self.current_name:
            self._load_profile(self.current_name)
            self._dirty = False
            self._set_dirty_ui()

    def _maybe_save(self) -> bool:
        if not self._dirty:
            return True
        answer = QMessageBox.question(
            self, "未保存的修改", f"流程「{self.current_name}」有未保存的修改，是否保存？",
            QMessageBox.Save | QMessageBox.Discard | QMessageBox.Cancel,
            QMessageBox.Save,
        )
        if answer == QMessageBox.Save:
            return self._save_current()
        return answer == QMessageBox.Discard

    def _unique_name(self, base: str) -> str:
        name = base
        index = 2
        while name in self.config.profiles:
            name = f"{base} {index}"
            index += 1
        return name

    def _new_profile(self) -> None:
        if not self._maybe_save():
            return
        name = self._unique_name("新流程")
        self.config.put_profile(name, {
            "desc": "自定义流程", "video": True, "map_video": "0:v:0",
            "audio_tracks": [1], "merge_audio": False, "ext": "mp4",
            "encoder": "qsv_hevc", "resolution": "source", "quality": 23,
            "preset": "veryfast", "extra_args": [], "ffmpeg_args": [],
        })
        self._persist()
        self._reload_list(select=name)
        self._dirty = False
        self._set_dirty_ui()
        self.profilesChanged.emit()

    def _duplicate_profile(self) -> None:
        if not self.current_name or not self._maybe_save():
            return
        name = self._unique_name(f"{self.current_name} 副本")
        self.config.put_profile(name, copy.deepcopy(self.config.profile(self.current_name)))
        self.config.profile(name)["desc"] = f"{self.current_name} 的副本"
        self._persist()
        self._reload_list(select=name)
        self.profilesChanged.emit()

    def _delete_profile(self) -> None:
        name = self.current_name
        names = self.config.profile_names()
        if not name:
            return
        if len(names) <= 1:
            self.toast.show_message("至少保留一个流程", "error")
            return
        answer = QMessageBox.question(
            self, "删除流程", f"确定删除流程「{name}」吗？此操作不可撤销。",
            QMessageBox.Yes | QMessageBox.No, QMessageBox.No,
        )
        if answer != QMessageBox.Yes:
            return
        index = names.index(name)
        self.config.delete_profile(name)
        self._persist()
        remaining = self.config.profile_names()
        target = remaining[min(index, len(remaining) - 1)]
        self._dirty = False
        self._reload_list(select=target)
        self.profilesChanged.emit()

    def maybe_save_on_close(self) -> bool:
        return self._maybe_save()
