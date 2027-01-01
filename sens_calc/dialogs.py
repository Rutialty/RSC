"""PySide6 modal dialogs: searchable Game Picker, Custom Game editor, Save Profile."""

from __future__ import annotations

import re
import uuid
from pathlib import Path
from typing import Callable, Optional

from PySide6 import QtCore, QtGui, QtWidgets

from . import __app_name__, __version__
from .engine import dpc_from_cm_per_360
from .games import GAME_CATEGORIES
from .icons import make_icon
from .models import FovType, GameProfile, SensFormulaType
from .updater import (
    ReleaseInfo,
    UpdateCheckWorker,
    UpdateDownloadWorker,
    apply_downloaded_update,
    can_self_replace,
    detect_platform,
)
from .widgets import ToggleSwitch


def _repolish(w: QtWidgets.QWidget) -> None:
    w.style().unpolish(w)
    w.style().polish(w)
    w.update()


class GamePickerDialog(QtWidgets.QDialog):
    """Fast, keyboard-friendly searchable game picker modal with category chips."""

    def __init__(
        self,
        games: list[GameProfile],
        current_game_id: str,
        title: str,
        accent_color: str,
        parent: QtWidgets.QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        self.setWindowTitle(title)
        self.resize(560, 620)
        self._games = games
        self._current_game_id = current_game_id
        self._accent_color = accent_color
        self._active_category = "All"
        self._cat_buttons: dict[str, QtWidgets.QPushButton] = {}
        self._visible_games: list[GameProfile] = []
        self.selected_game: Optional[GameProfile] = None

        root = QtWidgets.QVBoxLayout(self)
        root.setContentsMargins(16, 16, 16, 16)
        root.setSpacing(10)

        self.search_edit = QtWidgets.QLineEdit()
        self.search_edit.setPlaceholderText(
            f"Search {len(games)} games by name, year (e.g. 2025), engine, or genre…"
        )
        self.search_edit.setClearButtonEnabled(True)
        self.search_edit.textChanged.connect(lambda _t: self._populate())
        self.search_edit.returnPressed.connect(self._pick_top)
        root.addWidget(self.search_edit)

        # Horizontal scrollable category chips
        cat_scroll = QtWidgets.QScrollArea()
        cat_scroll.setWidgetResizable(True)
        cat_scroll.setFixedHeight(36)
        cat_scroll.setVerticalScrollBarPolicy(QtCore.Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        cat_scroll.setHorizontalScrollBarPolicy(QtCore.Qt.ScrollBarPolicy.ScrollBarAsNeeded)
        cat_inner = QtWidgets.QWidget()
        cat_lay = QtWidgets.QHBoxLayout(cat_inner)
        cat_lay.setContentsMargins(0, 0, 0, 0)
        cat_lay.setSpacing(5)
        for cat in GAME_CATEGORIES:
            b = QtWidgets.QPushButton(cat)
            b.setProperty("chip", True)
            b.setProperty("chipActive", cat == "All")
            b.setCursor(QtCore.Qt.CursorShape.PointingHandCursor)
            b.clicked.connect(lambda _c, c=cat: self._select_category(c))
            self._cat_buttons[cat] = b
            cat_lay.addWidget(b)
        cat_lay.addStretch()
        cat_scroll.setWidget(cat_inner)
        root.addWidget(cat_scroll)

        self.list_widget = QtWidgets.QListWidget()
        self.list_widget.setSpacing(4)
        self.list_widget.setFrameShape(QtWidgets.QFrame.Shape.NoFrame)
        self.list_widget.setStyleSheet("QListWidget { background: transparent; }")
        self.list_widget.itemActivated.connect(self._on_item_activated)
        self.list_widget.itemClicked.connect(self._on_item_activated)
        root.addWidget(self.list_widget, 1)

        btn_row = QtWidgets.QHBoxLayout()
        self.count_lbl = QtWidgets.QLabel("")
        self.count_lbl.setProperty("muted", True)
        btn_row.addWidget(self.count_lbl)
        btn_row.addStretch()
        cancel_btn = QtWidgets.QPushButton("Cancel")
        cancel_btn.clicked.connect(self.reject)
        btn_row.addWidget(cancel_btn)
        root.addLayout(btn_row)

        self._populate()
        self.search_edit.setFocus()

    def _select_category(self, category: str) -> None:
        self._active_category = category
        for cat, btn in self._cat_buttons.items():
            btn.setProperty("chipActive", cat == category)
            _repolish(btn)
        self._populate()

    def _populate(self) -> None:
        query = self.search_edit.text().strip().lower()
        self.list_widget.clear()
        self._visible_games = []

        for g in self._games:
            if self._active_category != "All" and g.category != self._active_category:
                continue
            haystack = f"{g.name} {g.year} {g.engine} {g.category} {g.id}".lower()
            if query and query not in haystack:
                continue
            self._visible_games.append(g)

            item = QtWidgets.QListWidgetItem()
            item.setData(QtCore.Qt.ItemDataRole.UserRole, g)

            card = QtWidgets.QFrame()
            card.setProperty("rowItem", True)
            card.setCursor(QtCore.Qt.CursorShape.PointingHandCursor)
            hl = QtWidgets.QHBoxLayout(card)
            hl.setContentsMargins(12, 8, 12, 8)
            hl.setSpacing(8)

            vl = QtWidgets.QVBoxLayout()
            vl.setSpacing(2)
            name_lbl = QtWidgets.QLabel(g.name)
            name_lbl.setStyleSheet("font-weight: 700; font-size: 13.5px;")
            vl.addWidget(name_lbl)

            yaw_desc = (
                f"Yaw {g.yaw:g}°"
                if g.formula == SensFormulaType.LINEAR
                else g.formula.value.replace("_", " ").title()
            )
            sub_lbl = QtWidgets.QLabel(
                f"{g.year} · {g.category} · {g.engine} · {g.fov_type.short_label} · {yaw_desc}"
            )
            sub_lbl.setProperty("muted", True)
            vl.addWidget(sub_lbl)
            hl.addLayout(vl, 1)

            if g.is_custom:
                badge = QtWidgets.QLabel("Custom")
                badge.setProperty("badge", "accent")
                hl.addWidget(badge)

            if g.id == self._current_game_id:
                star = QtWidgets.QLabel()
                star.setPixmap(make_icon("star", self._accent_color, 16).pixmap(16, 16))
                hl.addWidget(star)

            item.setSizeHint(card.sizeHint())
            self.list_widget.addItem(item)
            self.list_widget.setItemWidget(item, card)

        self.count_lbl.setText(f"Showing {len(self._visible_games)} of {len(self._games)} games")
        if not self._visible_games:
            empty = QtWidgets.QListWidgetItem(
                "No matching games — try another search term or select 'All' categories."
            )
            empty.setFlags(QtCore.Qt.ItemFlag.NoItemFlags)
            self.list_widget.addItem(empty)

    def _pick_top(self) -> None:
        if self._visible_games:
            self.selected_game = self._visible_games[0]
            self.accept()

    def _on_item_activated(self, item: QtWidgets.QListWidgetItem) -> None:
        game = item.data(QtCore.Qt.ItemDataRole.UserRole)
        if isinstance(game, GameProfile):
            self.selected_game = game
            self.accept()


class CustomGameDialog(QtWidgets.QDialog):
    """Modal dialog for adding or editing a custom GameProfile."""

    def __init__(
        self,
        existing: Optional[GameProfile],
        parent: QtWidgets.QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        self._existing = existing
        self.result_game: Optional[GameProfile] = None
        self.setWindowTitle("Edit Custom Game" if existing else "Add Custom Game")
        self.resize(480, 620)

        outer = QtWidgets.QVBoxLayout(self)
        outer.setContentsMargins(16, 16, 16, 16)
        outer.setSpacing(12)

        scroll = QtWidgets.QScrollArea()
        scroll.setWidgetResizable(True)
        content = QtWidgets.QWidget()
        body = QtWidgets.QVBoxLayout(content)
        body.setContentsMargins(2, 2, 6, 2)
        body.setSpacing(12)

        # --- Game Info Card ---
        info_card = QtWidgets.QFrame()
        info_card.setProperty("card", True)
        info_form = QtWidgets.QFormLayout(info_card)
        info_form.setContentsMargins(14, 14, 14, 14)
        info_form.setSpacing(9)

        k1 = QtWidgets.QLabel("GAME INFO")
        k1.setProperty("kicker", True)
        info_form.addRow(k1)

        self.name_edit = QtWidgets.QLineEdit(existing.name if existing else "")
        self.name_edit.setPlaceholderText("e.g. Splitgate 2")
        info_form.addRow("Game Name:", self.name_edit)

        self.engine_edit = QtWidgets.QLineEdit(existing.engine if existing else "Unreal Engine")
        info_form.addRow("Engine:", self.engine_edit)

        self.notes_edit = QtWidgets.QLineEdit(existing.notes if existing else "")
        self.notes_edit.setPlaceholderText("Optional config or slider notes")
        info_form.addRow("Notes:", self.notes_edit)
        body.addWidget(info_card)

        # --- Sensitivity & Yaw Card ---
        sens_card = QtWidgets.QFrame()
        sens_card.setProperty("card", True)
        sens_lay = QtWidgets.QVBoxLayout(sens_card)
        sens_lay.setContentsMargins(14, 14, 14, 14)
        sens_lay.setSpacing(9)

        k2 = QtWidgets.QLabel("SENSITIVITY SCALE")
        k2.setProperty("kicker", True)
        sens_lay.addWidget(k2)

        sf = QtWidgets.QFormLayout()
        sf.setSpacing(8)
        self.yaw_spin = QtWidgets.QDoubleSpinBox()
        self.yaw_spin.setRange(0.00001, 5.0)
        self.yaw_spin.setDecimals(6)
        self.yaw_spin.setSingleStep(0.001)
        self.yaw_spin.setValue(existing.yaw if existing else 0.022)
        sf.addRow("Yaw (° / count):", self.yaw_spin)

        self.min_sens_spin = QtWidgets.QDoubleSpinBox()
        self.min_sens_spin.setRange(0.0001, 1000.0)
        self.min_sens_spin.setDecimals(4)
        self.min_sens_spin.setValue(existing.min_sens if existing else 0.01)
        sf.addRow("Min Slider Sens:", self.min_sens_spin)

        self.max_sens_spin = QtWidgets.QDoubleSpinBox()
        self.max_sens_spin.setRange(0.1, 10000.0)
        self.max_sens_spin.setDecimals(2)
        self.max_sens_spin.setValue(existing.max_sens if existing else 100.0)
        sf.addRow("Max Slider Sens:", self.max_sens_spin)
        sens_lay.addLayout(sf)

        # Built-in Yaw Derivation Helper!
        helper_toggle = ToggleSwitch("Don't know the yaw? Derive from measured cm/360°")
        sens_lay.addWidget(helper_toggle)

        self.helper_box = QtWidgets.QFrame()
        self.helper_box.setProperty("noteBanner", True)
        hf = QtWidgets.QFormLayout(self.helper_box)
        hf.setContentsMargins(10, 10, 10, 10)
        hf.setSpacing(6)

        self.d_cm_spin = QtWidgets.QDoubleSpinBox()
        self.d_cm_spin.setRange(1.0, 300.0)
        self.d_cm_spin.setDecimals(2)
        self.d_cm_spin.setValue(35.0)
        hf.addRow("Measured cm/360°:", self.d_cm_spin)

        self.d_dpi_spin = QtWidgets.QSpinBox()
        self.d_dpi_spin.setRange(50, 32000)
        self.d_dpi_spin.setSingleStep(100)
        self.d_dpi_spin.setValue(800)
        hf.addRow("DPI Used:", self.d_dpi_spin)

        self.d_sens_spin = QtWidgets.QDoubleSpinBox()
        self.d_sens_spin.setRange(0.001, 1000.0)
        self.d_sens_spin.setDecimals(4)
        self.d_sens_spin.setValue(1.0)
        hf.addRow("Sensitivity Used:", self.d_sens_spin)

        calc_btn = QtWidgets.QPushButton("Compute & Apply Yaw")
        calc_btn.clicked.connect(self._compute_yaw)
        hf.addRow(calc_btn)

        self.helper_box.setVisible(False)
        helper_toggle.toggled.connect(self.helper_box.setVisible)
        sens_lay.addWidget(self.helper_box)
        body.addWidget(sens_card)

        # --- FOV Settings Card ---
        fov_card = QtWidgets.QFrame()
        fov_card.setProperty("card", True)
        ff = QtWidgets.QFormLayout(fov_card)
        ff.setContentsMargins(14, 14, 14, 14)
        ff.setSpacing(8)

        k3 = QtWidgets.QLabel("FOV SETTINGS")
        k3.setProperty("kicker", True)
        ff.addRow(k3)

        self._fov_types = list(FovType)
        self.fov_type_combo = QtWidgets.QComboBox()
        for ft in self._fov_types:
            self.fov_type_combo.addItem(ft.label)
        if existing:
            self.fov_type_combo.setCurrentIndex(self._fov_types.index(existing.fov_type))
        else:
            self.fov_type_combo.setCurrentIndex(self._fov_types.index(FovType.HFOV_16_9))
        ff.addRow("FOV Type:", self.fov_type_combo)

        self.def_fov_spin = QtWidgets.QDoubleSpinBox()
        self.def_fov_spin.setRange(30.0, 160.0)
        self.def_fov_spin.setDecimals(2)
        self.def_fov_spin.setValue(existing.default_fov if existing else 90.0)
        ff.addRow("Default FOV (°):", self.def_fov_spin)

        self.min_fov_spin = QtWidgets.QDoubleSpinBox()
        self.min_fov_spin.setRange(20.0, 150.0)
        self.min_fov_spin.setDecimals(1)
        self.min_fov_spin.setValue(existing.min_fov if existing else 60.0)
        ff.addRow("Min FOV (°):", self.min_fov_spin)

        self.max_fov_spin = QtWidgets.QDoubleSpinBox()
        self.max_fov_spin.setRange(30.0, 170.0)
        self.max_fov_spin.setDecimals(1)
        self.max_fov_spin.setValue(existing.max_fov if existing else 120.0)
        ff.addRow("Max FOV (°):", self.max_fov_spin)

        self.locked_cb = ToggleSwitch("FOV is fixed / locked in-game")
        self.locked_cb.setChecked(existing.fov_locked if existing else False)
        ff.addRow(self.locked_cb)
        body.addWidget(fov_card)

        self.err_lbl = QtWidgets.QLabel("")
        self.err_lbl.setStyleSheet("color: #f87171; font-weight: 600;")
        self.err_lbl.setVisible(False)
        body.addWidget(self.err_lbl)
        body.addStretch()

        scroll.setWidget(content)
        outer.addWidget(scroll, 1)

        btns = QtWidgets.QHBoxLayout()
        btns.addStretch()
        cancel_btn = QtWidgets.QPushButton("Cancel")
        cancel_btn.clicked.connect(self.reject)
        save_btn = QtWidgets.QPushButton("Save Game")
        save_btn.setProperty("primary", True)
        save_btn.clicked.connect(self._save)
        btns.addWidget(cancel_btn)
        btns.addWidget(save_btn)
        outer.addLayout(btns)

    def _compute_yaw(self) -> None:
        cm = self.d_cm_spin.value()
        dpi = self.d_dpi_spin.value()
        sens = self.d_sens_spin.value()
        if cm > 0 and dpi > 0 and sens > 0:
            dpc = dpc_from_cm_per_360(cm, dpi)
            self.yaw_spin.setValue(dpc / sens)

    def _save(self) -> None:
        name = self.name_edit.text().strip()
        if not name:
            self.err_lbl.setText("Please enter a game name.")
            self.err_lbl.setVisible(True)
            return

        min_fov = self.min_fov_spin.value()
        max_fov = max(min_fov, self.max_fov_spin.value())
        def_fov = max(min_fov, min(max_fov, self.def_fov_spin.value()))
        min_sens = self.min_sens_spin.value()
        max_sens = max(min_sens, self.max_sens_spin.value())

        if self._existing:
            gid = self._existing.id
        else:
            slug = re.sub(r"[^a-z0-9]+", "_", name.lower()).strip("_") or "game"
            gid = f"custom_{slug}_{uuid.uuid4().hex[:6]}"

        self.result_game = GameProfile(
            id=gid,
            name=name,
            category="Custom",
            engine=self.engine_edit.text().strip() or "Custom",
            yaw=self.yaw_spin.value(),
            fov_type=self._fov_types[self.fov_type_combo.currentIndex()],
            default_fov=def_fov,
            min_fov=min_fov,
            max_fov=max_fov,
            fov_locked=self.locked_cb.isChecked(),
            default_sens=max(min_sens, min(max_sens, 1.0)),
            min_sens=min_sens,
            max_sens=max_sens,
            sens_decimals=4,
            formula=SensFormulaType.LINEAR,
            notes=self.notes_edit.text().strip(),
            is_custom=True,
        )
        self.accept()


class SaveProfileDialog(QtWidgets.QDialog):
    """Quick dialog for naming and bookmarking a sensitivity setup."""

    def __init__(
        self,
        default_name: str,
        summary_text: str,
        parent: QtWidgets.QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        self.setWindowTitle("Save Sensitivity Profile")
        self.resize(420, 220)
        self.profile_name: str = ""
        self.profile_notes: str = ""

        lay = QtWidgets.QVBoxLayout(self)
        lay.setContentsMargins(16, 16, 16, 16)
        lay.setSpacing(12)

        banner = QtWidgets.QFrame()
        banner.setProperty("noteBanner", True)
        bl = QtWidgets.QVBoxLayout(banner)
        bl.setContentsMargins(10, 8, 10, 8)
        sum_lbl = QtWidgets.QLabel(summary_text)
        sum_lbl.setWordWrap(True)
        bl.addWidget(sum_lbl)
        lay.addWidget(banner)

        form = QtWidgets.QFormLayout()
        form.setSpacing(8)
        self.name_edit = QtWidgets.QLineEdit(default_name)
        self.name_edit.returnPressed.connect(self._save)
        form.addRow("Profile Name:", self.name_edit)

        self.notes_edit = QtWidgets.QLineEdit()
        self.notes_edit.setPlaceholderText("Optional notes (e.g. mouse / mousepad)")
        self.notes_edit.returnPressed.connect(self._save)
        form.addRow("Notes:", self.notes_edit)
        lay.addLayout(form)

        btns = QtWidgets.QHBoxLayout()
        btns.addStretch()
        cancel_btn = QtWidgets.QPushButton("Cancel")
        cancel_btn.clicked.connect(self.reject)
        save_btn = QtWidgets.QPushButton("Save Profile")
        save_btn.setProperty("primary", True)
        save_btn.clicked.connect(self._save)
        btns.addWidget(cancel_btn)
        btns.addWidget(save_btn)
        lay.addLayout(btns)

        self.name_edit.selectAll()
        self.name_edit.setFocus()

    def _save(self) -> None:
        name = self.name_edit.text().strip()
        if not name:
            return
        self.profile_name = name
        self.profile_notes = self.notes_edit.text().strip()
        self.accept()


class UpdateDialog(QtWidgets.QDialog):
    """Simple OS-aware Update Available & Download dialog locked to Rutialty/RSC."""

    def __init__(
        self,
        latest_release: Optional[ReleaseInfo],
        on_update_found: Callable[[ReleaseInfo], None],
        on_restart_required: Callable[[], None],
        parent: QtWidgets.QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        self.setWindowTitle(f"{__app_name__} Updates")
        self.resize(470, 390)
        self._release: Optional[ReleaseInfo] = latest_release
        self._platform = detect_platform()
        self._on_update_found = on_update_found
        self._on_restart_required = on_restart_required
        self._check_worker: Optional[UpdateCheckWorker] = None
        self._dl_worker: Optional[UpdateDownloadWorker] = None

        lay = QtWidgets.QVBoxLayout(self)
        lay.setContentsMargins(16, 16, 16, 16)
        lay.setSpacing(12)

        # Header Status Card
        top_card = QtWidgets.QFrame()
        top_card.setProperty("card", True)
        tl = QtWidgets.QVBoxLayout(top_card)
        tl.setContentsMargins(14, 12, 14, 12)
        tl.setSpacing(4)

        head_row = QtWidgets.QHBoxLayout()
        tk = QtWidgets.QLabel("RSC UPDATE")
        tk.setProperty("kicker", True)
        head_row.addWidget(tk, 1)

        os_badge = QtWidgets.QLabel(self._platform.os_label)
        os_badge.setProperty("badge", "accent")
        head_row.addWidget(os_badge)
        tl.addLayout(head_row)

        self.status_title = QtWidgets.QLabel(f"Installed Version: v{__version__}")
        self.status_title.setStyleSheet("font-size: 15px; font-weight: 800;")
        self.status_sub = QtWidgets.QLabel("")
        self.status_sub.setProperty("muted", True)
        self.status_sub.setWordWrap(True)
        tl.addWidget(self.status_title)
        tl.addWidget(self.status_sub)
        lay.addWidget(top_card)

        # Release Notes
        notes_lbl = QtWidgets.QLabel("WHAT'S NEW")
        notes_lbl.setProperty("kicker", True)
        lay.addWidget(notes_lbl)

        self.notes_view = QtWidgets.QTextEdit()
        self.notes_view.setReadOnly(True)
        self.notes_view.setMinimumHeight(120)
        lay.addWidget(self.notes_view, 1)

        # Download Progress
        self.progress_bar = QtWidgets.QProgressBar()
        self.progress_bar.setRange(0, 100)
        self.progress_bar.setValue(0)
        self.progress_bar.setVisible(False)
        lay.addWidget(self.progress_bar)

        # Simple Action Buttons
        btn_row = QtWidgets.QHBoxLayout()
        btn_row.setSpacing(8)

        self.check_btn = QtWidgets.QPushButton("Check Again")
        self.check_btn.setCursor(QtCore.Qt.CursorShape.PointingHandCursor)
        self.check_btn.clicked.connect(self._start_check)
        btn_row.addWidget(self.check_btn)

        self.open_url_btn = QtWidgets.QPushButton("Release Page")
        self.open_url_btn.setCursor(QtCore.Qt.CursorShape.PointingHandCursor)
        self.open_url_btn.clicked.connect(self._open_release_page)
        self.open_url_btn.setVisible(False)
        btn_row.addWidget(self.open_url_btn)

        btn_row.addStretch()

        self.close_btn = QtWidgets.QPushButton("Close")
        self.close_btn.clicked.connect(self.reject)
        btn_row.addWidget(self.close_btn)

        self.install_btn = QtWidgets.QPushButton("Download Update")
        self.install_btn.setProperty("primary", True)
        self.install_btn.setCursor(QtCore.Qt.CursorShape.PointingHandCursor)
        self.install_btn.clicked.connect(self._start_download)
        self.install_btn.setVisible(False)
        btn_row.addWidget(self.install_btn)
        lay.addLayout(btn_row)

        if latest_release is not None:
            self._show_release_available(latest_release)
        else:
            self._start_check()

    def _show_release_available(self, info: ReleaseInfo) -> None:
        self._release = info
        self.status_title.setText(f"Update Available: v{info.version}")
        size_mb = f" ({info.asset_size / (1024 * 1024):.1f} MB)" if info.asset_size > 0 else ""
        if info.download_url and info.asset_name:
            self.status_sub.setText(
                f"v{__version__} → {info.tag_name} · Ready for {info.platform_info.os_label}: {info.asset_name}{size_mb}"
            )
            self.install_btn.setVisible(True)
            self.open_url_btn.setVisible(False)
            self.install_btn.setText(
                f"Download && Install ({info.asset_name})"
                if can_self_replace()
                else f"Download ({info.asset_name})"
            )
        else:
            self.status_sub.setText(
                f"v{__version__} → {info.tag_name} · No direct binary for {info.platform_info.os_label}."
            )
            self.install_btn.setVisible(False)
            self.open_url_btn.setVisible(True)
        self.notes_view.setPlainText(info.notes)

    def _start_check(self) -> None:
        self.check_btn.setEnabled(False)
        self.install_btn.setVisible(False)
        self.open_url_btn.setVisible(False)
        self.status_title.setText("Checking for updates…")
        self.status_sub.setText(f"Checking latest RSC build for {self._platform.os_label}…")
        self.notes_view.setPlainText("")

        self._check_worker = UpdateCheckWorker(self)
        self._check_worker.update_found.connect(self._on_found)
        self._check_worker.up_to_date.connect(self._on_up_to_date)
        self._check_worker.check_failed.connect(self._on_failed)
        self._check_worker.start()

    def _on_found(self, info: ReleaseInfo) -> None:
        self.check_btn.setEnabled(True)
        self._show_release_available(info)
        self._on_update_found(info)

    def _on_up_to_date(self, info: ReleaseInfo) -> None:
        self.check_btn.setEnabled(True)
        self._release = info
        self.status_title.setText(f"RSC v{__version__} is up to date")
        pkg = f" · {info.asset_name}" if info.asset_name else ""
        self.status_sub.setText(f"Latest version: {info.tag_name} ({info.platform_info.os_label}{pkg})")
        self.notes_view.setPlainText(info.notes)
        self.install_btn.setVisible(False)
        self.open_url_btn.setVisible(False)

    def _on_failed(self, msg: str) -> None:
        self.check_btn.setEnabled(True)
        self.status_title.setText(f"Installed Version: v{__version__}")
        self.status_sub.setText(msg)
        self.notes_view.setPlainText("Check your internet connection and click 'Check Again'.")
        self.install_btn.setVisible(False)
        self.open_url_btn.setVisible(False)

    def _open_release_page(self) -> None:
        if self._release and self._release.release_url:
            QtGui.QDesktopServices.openUrl(QtCore.QUrl(self._release.release_url))

    def _start_download(self) -> None:
        if not self._release or not self._release.download_url:
            return
        asset_name = self._release.asset_name or (
            "RSC.exe" if self._platform.os_key == "windows" else "rsc"
        )
        if can_self_replace():
            import sys as _sys

            dest = Path(_sys.executable).resolve().with_name(f"{asset_name}.new")
        else:
            dest = Path.home() / "Downloads" / asset_name

        self.install_btn.setEnabled(False)
        self.check_btn.setEnabled(False)
        self.progress_bar.setVisible(True)
        self.progress_bar.setValue(0)
        self.status_sub.setText(f"Downloading {asset_name} for {self._platform.os_label}…")

        self._dl_worker = UpdateDownloadWorker(
            self._release.download_url,
            dest,
            self._release.asset_size,
            self,
        )
        self._dl_worker.progress.connect(self.progress_bar.setValue)
        self._dl_worker.completed.connect(self._on_download_complete)
        self._dl_worker.failed.connect(self._on_download_failed)
        self._dl_worker.start()

    def _on_download_complete(self, path_str: str) -> None:
        dl_path = Path(path_str)
        if can_self_replace():
            self.status_sub.setText("Installing update and restarting RSC…")
            if apply_downloaded_update(dl_path):
                self.accept()
                self._on_restart_required()
                return
        self.install_btn.setEnabled(True)
        self.check_btn.setEnabled(True)
        self.status_title.setText("Download Complete")
        self.status_sub.setText(f"Saved {dl_path.name} to: {dl_path.parent}")
        QtGui.QDesktopServices.openUrl(QtCore.QUrl.fromLocalFile(str(dl_path.parent)))

    def _on_download_failed(self, msg: str) -> None:
        self.install_btn.setEnabled(True)
        self.check_btn.setEnabled(True)
        self.progress_bar.setVisible(False)
        self.status_sub.setText(msg)

    def closeEvent(self, event: QtGui.QCloseEvent) -> None:
        for worker in (self._check_worker, self._dl_worker):
            if worker is not None and worker.isRunning():
                worker.quit()
                worker.wait(1500)
        super().closeEvent(event)
