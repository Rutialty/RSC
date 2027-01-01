"""Main Convert view: side-by-side From/To cards, DPI/FOV/method options, and result hero."""

from __future__ import annotations

from typing import Any, Callable, Optional

from PySide6 import QtCore, QtWidgets

from ..dialogs import GamePickerDialog
from ..engine import compute_fov_metrics, convert_sensitivity, format_sens
from ..icons import make_icon
from ..models import (
    ASPECT_RATIO_PRESETS,
    COMMON_DPIS,
    ConversionMethod,
    ConversionRequest,
    ConversionResult,
    GameProfile,
)
from ..theme import DARK_THEME, ThemePalette
from ..widgets import MousepadDistanceGauge, SegmentedToggle, ToggleSwitch


def _repolish(widget: QtWidgets.QWidget) -> None:
    style = widget.style()
    style.unpolish(widget)
    style.polish(widget)
    widget.update()


class GameSidePanel(QtWidgets.QFrame):
    """Reusable Source or Target game configuration card."""

    def __init__(
        self,
        is_target: bool,
        game: GameProfile,
        get_games: Callable[[], list[GameProfile]],
        get_theme: Callable[[], ThemePalette],
        on_changed: Callable[[], None],
        on_match_fov: Optional[Callable[[], None]] = None,
        parent: QtWidgets.QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        self.setProperty("card", True)
        self.is_target = is_target
        self.game = game
        self._get_games = get_games
        self._get_theme = get_theme
        self._on_changed = on_changed
        self._on_match_fov = on_match_fov
        self._updating = True
        self._dpi_buttons: dict[int, QtWidgets.QPushButton] = {}

        root = QtWidgets.QVBoxLayout(self)
        root.setContentsMargins(15, 12, 15, 14)
        root.setSpacing(8)

        # Header kicker + FOV type pill
        top_row = QtWidgets.QHBoxLayout()
        top_row.setSpacing(8)
        kicker = QtWidgets.QLabel("TARGET GAME (TO)" if is_target else "SOURCE GAME (FROM)")
        kicker.setProperty("kicker", True)
        top_row.addWidget(kicker, 1)

        self.fov_type_badge = QtWidgets.QLabel("")
        self.fov_type_badge.setProperty("badge", "accent")
        top_row.addWidget(self.fov_type_badge)
        root.addLayout(top_row)

        # Searchable Game Picker Button
        self.game_btn = QtWidgets.QPushButton()
        self.game_btn.setProperty("gamePicker", True)
        self.game_btn.setCursor(QtCore.Qt.CursorShape.PointingHandCursor)
        self.game_btn.clicked.connect(self._open_game_picker)

        btn_lay = QtWidgets.QHBoxLayout(self.game_btn)
        btn_lay.setContentsMargins(2, 0, 2, 0)
        btn_lay.setSpacing(8)
        t_col = QtWidgets.QVBoxLayout()
        t_col.setSpacing(1)
        self.game_title_lbl = QtWidgets.QLabel("")
        self.game_title_lbl.setStyleSheet("font-size: 14.5px; font-weight: 700; background: transparent;")
        self.game_sub_lbl = QtWidgets.QLabel("")
        self.game_sub_lbl.setProperty("muted", True)
        self.game_sub_lbl.setStyleSheet("background: transparent;")
        t_col.addWidget(self.game_title_lbl)
        t_col.addWidget(self.game_sub_lbl)
        btn_lay.addLayout(t_col, 1)

        self.chevron_lbl = QtWidgets.QLabel()
        self.chevron_lbl.setStyleSheet("background: transparent;")
        btn_lay.addWidget(self.chevron_lbl)
        self.game_btn.setMinimumHeight(52)
        root.addWidget(self.game_btn)

        # Form rows
        form = QtWidgets.QFormLayout()
        form.setContentsMargins(0, 4, 0, 0)
        form.setHorizontalSpacing(10)
        form.setVerticalSpacing(9)
        form.setFieldGrowthPolicy(QtWidgets.QFormLayout.FieldGrowthPolicy.ExpandingFieldsGrow)

        # 1. Source Sensitivity
        self.sens_label: Optional[QtWidgets.QLabel] = None
        self.sens_spin: Optional[QtWidgets.QDoubleSpinBox] = None
        if not is_target:
            self.sens_label = QtWidgets.QLabel("Sensitivity:")
            self.sens_spin = QtWidgets.QDoubleSpinBox()
            self.sens_spin.setSizePolicy(
                QtWidgets.QSizePolicy.Policy.Expanding, QtWidgets.QSizePolicy.Policy.Fixed
            )
            self.sens_spin.setRange(0.0001, 1000.0)
            self.sens_spin.setDecimals(4)
            self.sens_spin.setSingleStep(0.05)
            self.sens_spin.setValue(game.default_sens)
            self.sens_spin.valueChanged.connect(self._emit_changed)
            form.addRow(self.sens_label, self.sens_spin)

        # 2. Target Link DPI toggle switch
        self.link_dpi_cb: Optional[ToggleSwitch] = None
        if is_target:
            self.link_dpi_cb = ToggleSwitch("Same Mouse DPI as Source")
            self.link_dpi_cb.setChecked(True)
            self.link_dpi_cb.toggled.connect(self._on_link_dpi_toggled)
            form.addRow(self.link_dpi_cb)

        # 3. Mouse DPI spinbox + quick chips
        self.dpi_widget = QtWidgets.QWidget()
        dpi_col = QtWidgets.QVBoxLayout(self.dpi_widget)
        dpi_col.setContentsMargins(0, 0, 0, 0)
        dpi_col.setSpacing(6)

        self.dpi_spin = QtWidgets.QSpinBox()
        self.dpi_spin.setRange(50, 32000)
        self.dpi_spin.setSingleStep(100)
        self.dpi_spin.setValue(800)
        self.dpi_spin.setSuffix(" DPI")
        self.dpi_spin.valueChanged.connect(self._on_dpi_changed)
        dpi_col.addWidget(self.dpi_spin)

        chips_row = QtWidgets.QHBoxLayout()
        chips_row.setContentsMargins(0, 0, 0, 0)
        chips_row.setSpacing(4)
        for val in COMMON_DPIS:
            btn = QtWidgets.QPushButton(str(val))
            btn.setProperty("chip", True)
            btn.setCursor(QtCore.Qt.CursorShape.PointingHandCursor)
            btn.clicked.connect(lambda _c, v=val: self.set_dpi(v))
            self._dpi_buttons[val] = btn
            chips_row.addWidget(btn)
        chips_row.addStretch()
        dpi_col.addLayout(chips_row)

        self.dpi_row_lbl = QtWidgets.QLabel("Mouse DPI:")
        form.addRow(self.dpi_row_lbl, self.dpi_widget)

        # 4. FOV spinbox + badges + actual readout
        fov_col = QtWidgets.QVBoxLayout()
        fov_col.setContentsMargins(0, 0, 0, 0)
        fov_col.setSpacing(3)

        fov_top = QtWidgets.QHBoxLayout()
        fov_top.setContentsMargins(0, 0, 0, 0)
        fov_top.setSpacing(6)
        self.fov_spin = QtWidgets.QDoubleSpinBox()
        self.fov_spin.setRange(30.0, 160.0)
        self.fov_spin.setDecimals(2)
        self.fov_spin.setSingleStep(1.0)
        self.fov_spin.setSuffix("°")
        self.fov_spin.valueChanged.connect(self._emit_changed)
        fov_top.addWidget(self.fov_spin, 1)

        self.fov_lock_badge = QtWidgets.QLabel("Locked")
        self.fov_lock_badge.setProperty("badge", "locked")
        self.fov_lock_badge.setVisible(False)
        fov_top.addWidget(self.fov_lock_badge)

        self.match_fov_btn: Optional[QtWidgets.QPushButton] = None
        if is_target:
            self.match_fov_btn = QtWidgets.QPushButton("Match")
            self.match_fov_btn.setProperty("pill", True)
            self.match_fov_btn.setCursor(QtCore.Qt.CursorShape.PointingHandCursor)
            self.match_fov_btn.setToolTip("Set Target FOV to match Source actual visual FOV")
            self.match_fov_btn.clicked.connect(lambda: self._on_match_fov and self._on_match_fov())
            fov_top.addWidget(self.match_fov_btn)

        fov_col.addLayout(fov_top)
        self.fov_actual_lbl = QtWidgets.QLabel("")
        self.fov_actual_lbl.setProperty("muted", True)
        fov_col.addWidget(self.fov_actual_lbl)
        form.addRow("Field of View:", fov_col)

        # 5. Extra Game Multiplier (m_yaw, R6 MultiplierUnit)
        self.mult_lbl = QtWidgets.QLabel("Multiplier:")
        self.mult_spin = QtWidgets.QDoubleSpinBox()
        self.mult_spin.setSizePolicy(
            QtWidgets.QSizePolicy.Policy.Expanding, QtWidgets.QSizePolicy.Policy.Fixed
        )
        self.mult_spin.setRange(0.0001, 1.0)
        self.mult_spin.setDecimals(5)
        self.mult_spin.setSingleStep(0.001)
        self.mult_spin.valueChanged.connect(self._emit_changed)
        form.addRow(self.mult_lbl, self.mult_spin)
        self.mult_lbl.setVisible(False)
        self.mult_spin.setVisible(False)

        # 6. Aspect Ratio (+ Link toggle switch on Target)
        self.link_aspect_cb: Optional[ToggleSwitch] = None
        if is_target:
            self.link_aspect_cb = ToggleSwitch("Same Aspect Ratio as Source")
            self.link_aspect_cb.setChecked(True)
            self.link_aspect_cb.toggled.connect(self._on_link_aspect_toggled)
            form.addRow(self.link_aspect_cb)

        self.aspect_lbl = QtWidgets.QLabel("Aspect Ratio:")
        self.aspect_widget = QtWidgets.QWidget()
        ar_col = QtWidgets.QVBoxLayout(self.aspect_widget)
        ar_col.setContentsMargins(0, 0, 0, 0)
        ar_col.setSpacing(6)

        self.aspect_combo = QtWidgets.QComboBox()
        self.aspect_combo.setSizePolicy(
            QtWidgets.QSizePolicy.Policy.Expanding, QtWidgets.QSizePolicy.Policy.Fixed
        )
        for preset in ASPECT_RATIO_PRESETS:
            self.aspect_combo.addItem(preset.label, preset.id)
        self.aspect_combo.currentIndexChanged.connect(self._on_aspect_changed)
        ar_col.addWidget(self.aspect_combo)

        self.custom_res_widget = QtWidgets.QWidget()
        res_row = QtWidgets.QHBoxLayout(self.custom_res_widget)
        res_row.setContentsMargins(0, 0, 0, 0)
        res_row.setSpacing(6)
        self.custom_w_spin = QtWidgets.QSpinBox()
        self.custom_w_spin.setRange(320, 15360)
        self.custom_w_spin.setValue(1920)
        self.custom_w_spin.valueChanged.connect(self._emit_changed)
        self.custom_h_spin = QtWidgets.QSpinBox()
        self.custom_h_spin.setRange(200, 8640)
        self.custom_h_spin.setValue(1080)
        self.custom_h_spin.valueChanged.connect(self._emit_changed)
        res_row.addWidget(self.custom_w_spin, 1)
        res_row.addWidget(QtWidgets.QLabel("×"))
        res_row.addWidget(self.custom_h_spin, 1)
        self.custom_res_widget.setVisible(False)
        ar_col.addWidget(self.custom_res_widget)

        form.addRow(self.aspect_lbl, self.aspect_widget)
        root.addLayout(form)
        root.addStretch()

        self.set_game(game, reset_values=True, emit=False)
        self._refresh_dpi_chips()
        self._sync_link_visibility()
        self.refresh_icons(self._get_theme())
        self._updating = False

    def refresh_icons(self, theme: ThemePalette) -> None:
        self.chevron_lbl.setPixmap(make_icon("chevron-down", theme.fg_muted, 16).pixmap(16, 16))
        if self.link_dpi_cb is not None:
            self.link_dpi_cb.set_colors(theme.accent, theme.border_strong, theme.fg)
        if self.link_aspect_cb is not None:
            self.link_aspect_cb.set_colors(theme.accent, theme.border_strong, theme.fg)

    def _emit_changed(self, *_args: object) -> None:
        if not self._updating:
            self._on_changed()

    def _open_game_picker(self) -> None:
        title = "Select Target Game" if self.is_target else "Select Source Game"
        dlg = GamePickerDialog(
            games=self._get_games(),
            current_game_id=self.game.id,
            title=title,
            accent_color=self._get_theme().accent,
            parent=self.window(),
        )
        if dlg.exec() == QtWidgets.QDialog.DialogCode.Accepted and dlg.selected_game:
            self.set_game(dlg.selected_game, reset_values=True, emit=True)

    def set_game(self, game: GameProfile, reset_values: bool = True, emit: bool = True) -> None:
        prev = self._updating
        self._updating = True
        self.game = game
        self.game_title_lbl.setText(game.name)
        self.game_sub_lbl.setText(f"{game.year} · {game.category} · {game.engine}")
        self.fov_type_badge.setText(game.fov_type.short_label)

        if self.sens_spin is not None and self.sens_label is not None:
            self.sens_spin.setRange(0.0001 if game.min_sens > 0 else 0.0, max(game.max_sens * 5.0, 500.0))
            self.sens_spin.setDecimals(game.sens_decimals)
            self.sens_spin.setSingleStep(0.05 if game.max_sens <= 20 else 0.5)
            self.sens_spin.setSuffix(f" {game.sens_unit}" if game.sens_unit else "")
            self.sens_label.setText(f"Sensitivity ({game.sens_unit}):" if game.sens_unit else "Sensitivity:")
            if reset_values:
                self.sens_spin.setValue(game.default_sens)

        self.fov_spin.setRange(min(game.min_fov, 30.0), max(game.max_fov, 150.0))
        if reset_values or game.fov_locked:
            self.fov_spin.setValue(game.default_fov)
        self.fov_spin.setEnabled(not game.fov_locked)
        self.fov_lock_badge.setVisible(game.fov_locked)
        if self.match_fov_btn is not None:
            self.match_fov_btn.setVisible(not game.fov_locked)

        if game.multiplier_name:
            self.mult_lbl.setText(f"{game.multiplier_name}:")
            self.mult_spin.setRange(game.multiplier_min, game.multiplier_max)
            self.mult_spin.setDecimals(game.multiplier_decimals)
            self.mult_spin.setSingleStep(game.multiplier_default / 10.0)
            self.mult_spin.setToolTip(f"Default: {game.multiplier_default:g}")
            if reset_values:
                self.mult_spin.setValue(game.multiplier_default)
            self.mult_lbl.setVisible(True)
            self.mult_spin.setVisible(True)
        else:
            self.mult_lbl.setVisible(False)
            self.mult_spin.setVisible(False)

        self._updating = prev
        if emit:
            self._emit_changed()

    def _on_dpi_changed(self, _val: int) -> None:
        self._refresh_dpi_chips()
        self._emit_changed()

    def _refresh_dpi_chips(self) -> None:
        cur = self.dpi_spin.value()
        for val, btn in self._dpi_buttons.items():
            active = val == cur
            if btn.property("chipActive") != active:
                btn.setProperty("chipActive", active)
                _repolish(btn)

    def _on_link_dpi_toggled(self, _checked: bool) -> None:
        self._sync_link_visibility()
        self._emit_changed()

    def _on_link_aspect_toggled(self, _checked: bool) -> None:
        self._sync_link_visibility()
        self._emit_changed()

    def _on_aspect_changed(self, _idx: int) -> None:
        preset = ASPECT_RATIO_PRESETS[self.aspect_combo.currentIndex()]
        show_custom = preset.id == "custom" and (
            self.link_aspect_cb is None or not self.link_aspect_cb.isChecked()
        )
        self.custom_res_widget.setVisible(show_custom)
        self._emit_changed()

    def _sync_link_visibility(self) -> None:
        if self.link_dpi_cb is not None:
            linked = self.link_dpi_cb.isChecked()
            self.dpi_row_lbl.setVisible(not linked)
            self.dpi_widget.setVisible(not linked)

        if self.link_aspect_cb is not None:
            linked_ar = self.link_aspect_cb.isChecked()
            self.aspect_lbl.setVisible(not linked_ar)
            self.aspect_widget.setVisible(not linked_ar)
            preset = ASPECT_RATIO_PRESETS[self.aspect_combo.currentIndex()]
            self.custom_res_widget.setVisible(not linked_ar and preset.id == "custom")

    # --- Accessors ---
    def get_sens(self) -> float:
        return self.sens_spin.value() if self.sens_spin is not None else self.game.default_sens

    def set_sens(self, val: float) -> None:
        if self.sens_spin is not None:
            prev = self._updating
            self._updating = True
            self.sens_spin.setValue(val)
            self._updating = prev

    def get_dpi(self) -> int:
        return max(50, self.dpi_spin.value())

    def set_dpi(self, dpi: int) -> None:
        prev = self._updating
        self._updating = True
        self.dpi_spin.setValue(dpi)
        self._refresh_dpi_chips()
        self._updating = prev
        self._emit_changed()

    def is_dpi_linked(self) -> bool:
        return self.link_dpi_cb.isChecked() if self.link_dpi_cb is not None else False

    def set_dpi_linked(self, linked: bool) -> None:
        if self.link_dpi_cb is not None:
            prev = self._updating
            self._updating = True
            self.link_dpi_cb.setChecked(linked)
            self._sync_link_visibility()
            self._updating = prev

    def get_fov(self) -> float:
        return self.fov_spin.value()

    def set_fov(self, val: float) -> None:
        prev = self._updating
        self._updating = True
        self.fov_spin.setValue(val)
        self._updating = prev
        self._emit_changed()

    def get_multiplier(self) -> Optional[float]:
        return self.mult_spin.value() if self.game.multiplier_name else None

    def set_multiplier(self, val: Optional[float]) -> None:
        if self.game.multiplier_name and val is not None:
            prev = self._updating
            self._updating = True
            self.mult_spin.setValue(val)
            self._updating = prev

    def is_aspect_linked(self) -> bool:
        return self.link_aspect_cb.isChecked() if self.link_aspect_cb is not None else False

    def set_aspect_linked(self, linked: bool) -> None:
        if self.link_aspect_cb is not None:
            prev = self._updating
            self._updating = True
            self.link_aspect_cb.setChecked(linked)
            self._sync_link_visibility()
            self._updating = prev

    def get_aspect_id(self) -> str:
        return ASPECT_RATIO_PRESETS[self.aspect_combo.currentIndex()].id

    def get_custom_res(self) -> tuple[int, int]:
        return (self.custom_w_spin.value(), self.custom_h_spin.value())

    def get_aspect_ratio(self) -> float:
        preset = ASPECT_RATIO_PRESETS[self.aspect_combo.currentIndex()]
        if preset.id == "custom":
            w, h = self.get_custom_res()
            return max(0.25, w / max(1, h))
        return preset.ratio

    def set_aspect(self, aspect_id: str, custom_w: int = 1920, custom_h: int = 1080) -> None:
        prev = self._updating
        self._updating = True
        idx = 0
        for i, p in enumerate(ASPECT_RATIO_PRESETS):
            if p.id == aspect_id:
                idx = i
                break
        self.aspect_combo.setCurrentIndex(idx)
        self.custom_w_spin.setValue(custom_w)
        self.custom_h_spin.setValue(custom_h)
        self._sync_link_visibility()
        if self.link_aspect_cb is None:
            self.custom_res_widget.setVisible(aspect_id == "custom")
        self._updating = prev

    def update_fov_subtitle(self, aspect_ratio: float) -> None:
        metrics = compute_fov_metrics(self.get_fov(), self.game.fov_type, aspect_ratio)
        self.fov_actual_lbl.setText(
            f"Actual: {metrics.actual_hfov:.1f}° H × {metrics.actual_vfov:.1f}° V"
        )


class ConvertView(QtWidgets.QScrollArea):
    """Primary side-by-side Sensitivity & FOV Converter view."""

    def __init__(
        self,
        get_games: Callable[[], list[GameProfile]],
        get_game_by_id: Callable[[str], GameProfile],
        get_theme: Callable[[], ThemePalette],
        on_copy: Callable[[str, str], None],
        on_conversion_updated: Callable[[ConversionRequest, ConversionResult], None],
        parent: QtWidgets.QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        self.setWidgetResizable(True)
        self._get_games = get_games
        self._get_game_by_id = get_game_by_id
        self._get_theme = get_theme
        self._on_copy = on_copy
        self._on_conversion_updated = on_conversion_updated
        self._updating = True
        self.last_request: Optional[ConversionRequest] = None
        self.last_result: Optional[ConversionResult] = None

        outer = QtWidgets.QWidget()
        outer_lay = QtWidgets.QHBoxLayout(outer)
        outer_lay.setContentsMargins(16, 12, 16, 16)

        container = QtWidgets.QWidget()
        container.setMaximumWidth(1080)
        root = QtWidgets.QVBoxLayout(container)
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(10)

        # --- Row 1: Source | Swap | Target ---
        cards_row = QtWidgets.QHBoxLayout()
        cards_row.setSpacing(10)

        self.source_panel = GameSidePanel(
            is_target=False,
            game=get_game_by_id("cs2"),
            get_games=get_games,
            get_theme=get_theme,
            on_changed=self.recalculate,
        )
        self.target_panel = GameSidePanel(
            is_target=True,
            game=get_game_by_id("valorant"),
            get_games=get_games,
            get_theme=get_theme,
            on_changed=self.recalculate,
            on_match_fov=self._apply_matched_fov,
        )

        self.swap_btn = QtWidgets.QPushButton()
        self.swap_btn.setProperty("swapBtn", True)
        self.swap_btn.setCursor(QtCore.Qt.CursorShape.PointingHandCursor)
        self.swap_btn.setToolTip("Swap Source & Target Games (Ctrl+Shift+S)")
        self.swap_btn.clicked.connect(self.swap_games)

        cards_row.addWidget(self.source_panel, 1)
        cards_row.addWidget(self.swap_btn, 0, QtCore.Qt.AlignmentFlag.AlignVCenter)
        cards_row.addWidget(self.target_panel, 1)
        root.addLayout(cards_row)

        # --- Row 2: Conversion Method Bar ---
        method_card = QtWidgets.QFrame()
        method_card.setProperty("card", True)
        ml = QtWidgets.QVBoxLayout(method_card)
        ml.setContentsMargins(16, 12, 16, 12)
        ml.setSpacing(8)

        m_top = QtWidgets.QHBoxLayout()
        m_top.setSpacing(12)
        m_lbl = QtWidgets.QLabel("CONVERSION METHOD")
        m_lbl.setProperty("kicker", True)
        m_top.addWidget(m_lbl)

        self.method_toggle = SegmentedToggle([(m.value, m.short_label) for m in ConversionMethod])
        self.method_toggle.changed.connect(self._on_method_changed)
        m_top.addWidget(self.method_toggle)

        self.match_pct_widget = QtWidgets.QWidget()
        pct_row = QtWidgets.QHBoxLayout(self.match_pct_widget)
        pct_row.setContentsMargins(0, 0, 0, 0)
        pct_row.setSpacing(6)
        pct_row.addStretch()

        pct_lbl = QtWidgets.QLabel("Match %:")
        pct_lbl.setProperty("muted", True)
        pct_row.addWidget(pct_lbl)

        self.match_pct_spin = QtWidgets.QDoubleSpinBox()
        self.match_pct_spin.setRange(0.0, 200.0)
        self.match_pct_spin.setDecimals(2)
        self.match_pct_spin.setSingleStep(5.0)
        self.match_pct_spin.setValue(75.0)
        self.match_pct_spin.setSuffix("%")
        self.match_pct_spin.setFixedWidth(96)
        self.match_pct_spin.valueChanged.connect(lambda _v: self.recalculate())
        pct_row.addWidget(self.match_pct_spin)

        self.pct_presets_lay = QtWidgets.QHBoxLayout()
        self.pct_presets_lay.setContentsMargins(0, 0, 0, 0)
        self.pct_presets_lay.setSpacing(4)
        pct_row.addLayout(self.pct_presets_lay)
        self.match_pct_widget.setVisible(False)
        m_top.addWidget(self.match_pct_widget, 1)
        ml.addLayout(m_top)

        self.method_desc_lbl = QtWidgets.QLabel("")
        self.method_desc_lbl.setProperty("muted", True)
        self.method_desc_lbl.setWordWrap(True)
        ml.addWidget(self.method_desc_lbl)
        root.addWidget(method_card)

        # --- Row 3: Hero Result & Telemetry Card ---
        hero = QtWidgets.QFrame()
        hero.setProperty("heroCard", True)
        hl = QtWidgets.QVBoxLayout(hero)
        hl.setContentsMargins(18, 14, 18, 14)
        hl.setSpacing(10)

        hero_head = QtWidgets.QHBoxLayout()
        self.result_kicker = QtWidgets.QLabel("CONVERTED SENSITIVITY")
        self.result_kicker.setProperty("kicker", True)
        hero_head.addWidget(self.result_kicker, 1)

        self.route_badge = QtWidgets.QLabel("")
        self.route_badge.setProperty("badge", "route")
        hero_head.addWidget(self.route_badge)
        hl.addLayout(hero_head)

        val_row = QtWidgets.QHBoxLayout()
        val_row.setSpacing(12)
        self.result_sens_lbl = QtWidgets.QLabel("—")
        self.result_sens_lbl.setProperty("heroValue", True)
        self.result_sens_lbl.setTextInteractionFlags(QtCore.Qt.TextInteractionFlag.TextSelectableByMouse)
        val_row.addWidget(self.result_sens_lbl)

        self.copy_btn = QtWidgets.QPushButton(" Copy")
        self.copy_btn.setProperty("primary", True)
        self.copy_btn.setCursor(QtCore.Qt.CursorShape.PointingHandCursor)
        self.copy_btn.clicked.connect(self._copy_target_sens)
        val_row.addWidget(self.copy_btn)
        val_row.addStretch()
        hl.addLayout(val_row)

        # Matched FOV info strip
        mf_row = QtWidgets.QHBoxLayout()
        mf_row.setSpacing(8)
        self.matched_fov_lbl = QtWidgets.QLabel("")
        self.matched_fov_lbl.setProperty("muted", True)
        self.matched_fov_lbl.setWordWrap(True)
        mf_row.addWidget(self.matched_fov_lbl)

        self.hero_apply_fov_btn = QtWidgets.QPushButton("Apply Matched FOV")
        self.hero_apply_fov_btn.setProperty("chip", True)
        self.hero_apply_fov_btn.setCursor(QtCore.Qt.CursorShape.PointingHandCursor)
        self.hero_apply_fov_btn.clicked.connect(self._apply_matched_fov)
        mf_row.addWidget(self.hero_apply_fov_btn)
        mf_row.addStretch()
        hl.addLayout(mf_row)

        # 4-column Telemetry Tiles
        tiles_row = QtWidgets.QHBoxLayout()
        tiles_row.setSpacing(10)
        t_cm, self.val_cm, self.sub_cm = self._make_stat_tile("360° DISTANCE")
        t_edpi, self.val_edpi, self.sub_edpi = self._make_stat_tile(
            "TARGET eDPI",
            "eDPI = Sensitivity × DPI. Only comparable within the same game; use cm/360° across games.",
        )
        t_spd, self.val_speed, self.sub_speed = self._make_stat_tile("ANGULAR SPEED")
        t_fov, self.val_fov, self.sub_fov = self._make_stat_tile("ACTUAL TARGET FOV")
        for tile in (t_cm, t_edpi, t_spd, t_fov):
            tiles_row.addWidget(tile, 1)
        hl.addLayout(tiles_row)

        # Mousepad 360° Gauge
        self.gauge = MousepadDistanceGauge()
        hl.addWidget(self.gauge)

        # Warnings container
        self.warnings_widget = QtWidgets.QWidget()
        self.warnings_lay = QtWidgets.QVBoxLayout(self.warnings_widget)
        self.warnings_lay.setContentsMargins(0, 0, 0, 0)
        self.warnings_lay.setSpacing(6)
        self.warnings_widget.setVisible(False)
        hl.addWidget(self.warnings_widget)

        # Game Tip Banner
        self.note_frame = QtWidgets.QFrame()
        self.note_frame.setProperty("noteBanner", True)
        nf_lay = QtWidgets.QHBoxLayout(self.note_frame)
        nf_lay.setContentsMargins(12, 8, 12, 8)
        self.note_lbl = QtWidgets.QLabel("")
        self.note_lbl.setProperty("muted", True)
        self.note_lbl.setWordWrap(True)
        nf_lay.addWidget(self.note_lbl)
        hl.addWidget(self.note_frame)

        root.addWidget(hero)
        root.addStretch()

        outer_lay.addStretch()
        outer_lay.addWidget(container, 1)
        outer_lay.addStretch()
        self.setWidget(outer)

        self.apply_theme_palette(get_theme())
        self._updating = False
        self._refresh_method_ui()
        self.recalculate()

    def apply_theme_palette(self, theme: ThemePalette) -> None:
        self.source_panel.refresh_icons(theme)
        self.target_panel.refresh_icons(theme)
        self.swap_btn.setIcon(make_icon("swap", theme.fg, 18))
        self.copy_btn.setIcon(make_icon("copy", theme.accent_fg, 16))
        self.gauge.set_dark_mode(theme.is_dark)

    def _make_stat_tile(
        self, title: str, tooltip: str = ""
    ) -> tuple[QtWidgets.QFrame, QtWidgets.QLabel, QtWidgets.QLabel]:
        frame = QtWidgets.QFrame()
        frame.setProperty("statTile", True)
        if tooltip:
            frame.setToolTip(tooltip)
        lay = QtWidgets.QVBoxLayout(frame)
        lay.setContentsMargins(12, 10, 12, 10)
        lay.setSpacing(2)

        lbl = QtWidgets.QLabel(title)
        lbl.setProperty("kicker", True)
        val = QtWidgets.QLabel("—")
        val.setProperty("monoBig", True)
        sub = QtWidgets.QLabel("")
        sub.setProperty("muted", True)
        lay.addWidget(lbl)
        lay.addWidget(val)
        lay.addWidget(sub)
        return frame, val, sub

    def get_method(self) -> ConversionMethod:
        return ConversionMethod(self.method_toggle.current_key())

    def _on_method_changed(self, _key: str) -> None:
        self._refresh_method_ui()
        if not self._updating:
            self.recalculate()

    def _refresh_method_ui(self) -> None:
        method = self.get_method()
        self.method_desc_lbl.setText(method.description)
        is_md = method in (ConversionMethod.MDH, ConversionMethod.MDV)
        self.match_pct_widget.setVisible(is_md)

        if is_md:
            while self.pct_presets_lay.count():
                item = self.pct_presets_lay.takeAt(0)
                if item.widget():
                    item.widget().deleteLater()
            presets = (
                [("0%", 0.0), ("50%", 50.0), ("75%", 75.0), ("100%", 100.0)]
                if method == ConversionMethod.MDH
                else [("0%", 0.0), ("100%", 100.0), ("133.3%", 133.33), ("177.8%", 177.78)]
            )
            for label, val in presets:
                b = QtWidgets.QPushButton(label)
                b.setProperty("chip", True)
                b.setCursor(QtCore.Qt.CursorShape.PointingHandCursor)
                b.clicked.connect(lambda _c, v=val: self.match_pct_spin.setValue(v))
                self.pct_presets_lay.addWidget(b)

    def _apply_matched_fov(self) -> None:
        if self.last_result is None or self.target_panel.game.fov_locked:
            return
        matched = self.last_result.matched_target_fov_setting
        clamped = max(self.target_panel.game.min_fov, min(self.target_panel.game.max_fov, matched))
        self.target_panel.set_fov(round(clamped, 2))

    def _copy_target_sens(self) -> None:
        if self.last_result is None or self.last_request is None:
            return
        raw = f"{self.last_result.target_sens:.{self.last_request.target_game.sens_decimals}f}"
        self._on_copy(raw, f"Copied {raw} ({self.last_request.target_game.name})")

    def swap_games(self) -> None:
        if self.last_result is None or self.last_request is None:
            return
        self._updating = True

        src_game = self.source_panel.game
        tgt_game = self.target_panel.game
        src_dpi = self.source_panel.get_dpi()
        tgt_dpi = src_dpi if self.target_panel.is_dpi_linked() else self.target_panel.get_dpi()
        src_fov = self.source_panel.get_fov()
        tgt_fov = self.target_panel.get_fov()
        src_mult = self.source_panel.get_multiplier()
        tgt_mult = self.target_panel.get_multiplier()
        src_ar_id = self.source_panel.get_aspect_id()
        src_res = self.source_panel.get_custom_res()
        tgt_ar_id = src_ar_id if self.target_panel.is_aspect_linked() else self.target_panel.get_aspect_id()
        tgt_res = src_res if self.target_panel.is_aspect_linked() else self.target_panel.get_custom_res()
        new_src_sens = self.last_result.target_sens

        self.source_panel.set_game(tgt_game, reset_values=False, emit=False)
        self.source_panel.set_sens(new_src_sens)
        self.source_panel.set_dpi(tgt_dpi)
        self.source_panel.set_fov(tgt_fov)
        self.source_panel.set_multiplier(tgt_mult)
        self.source_panel.set_aspect(tgt_ar_id, *tgt_res)

        self.target_panel.set_game(src_game, reset_values=False, emit=False)
        self.target_panel.set_dpi(src_dpi)
        self.target_panel.set_fov(src_fov)
        self.target_panel.set_multiplier(src_mult)
        self.target_panel.set_aspect(src_ar_id, *src_res)

        self._updating = False
        self.recalculate()

    def build_request(self) -> ConversionRequest:
        src_dpi = self.source_panel.get_dpi()
        tgt_dpi = src_dpi if self.target_panel.is_dpi_linked() else self.target_panel.get_dpi()
        src_ar = self.source_panel.get_aspect_ratio()
        tgt_ar = src_ar if self.target_panel.is_aspect_linked() else self.target_panel.get_aspect_ratio()

        return ConversionRequest(
            source_game=self.source_panel.game,
            target_game=self.target_panel.game,
            source_sens=self.source_panel.get_sens(),
            source_dpi=src_dpi,
            target_dpi=tgt_dpi,
            source_fov=self.source_panel.get_fov(),
            target_fov=self.target_panel.get_fov(),
            source_aspect=src_ar,
            target_aspect=tgt_ar,
            source_multiplier=self.source_panel.get_multiplier(),
            target_multiplier=self.target_panel.get_multiplier(),
            method=self.get_method(),
            match_percent=self.match_pct_spin.value(),
        )

    def recalculate(self) -> None:
        if self._updating:
            return
        req = self.build_request()
        self.source_panel.update_fov_subtitle(req.source_aspect)
        self.target_panel.update_fov_subtitle(req.target_aspect)

        try:
            res = convert_sensitivity(req)
        except ValueError as exc:
            self.result_sens_lbl.setText("Invalid")
            self.note_lbl.setText(str(exc))
            self.note_frame.setVisible(True)
            return

        self.last_request = req
        self.last_result = res

        self.result_kicker.setText(f"CONVERTED SENSITIVITY FOR {req.target_game.name.upper()}")
        self.route_badge.setText(f"{req.source_game.name}  →  {req.target_game.name}")
        self.result_sens_lbl.setText(format_sens(res.target_sens, req.target_game))

        if req.target_game.fov_locked:
            self.matched_fov_lbl.setText(
                f"{req.target_game.name} has a fixed FOV ({res.target_fov_metrics.actual_hfov:.1f}° H × "
                f"{res.target_fov_metrics.actual_vfov:.1f}° V). Equivalent matched setting: "
                f"{res.matched_target_fov_setting:.2f}° ({req.target_game.fov_type.short_label})."
            )
            self.hero_apply_fov_btn.setVisible(False)
        else:
            diff_fov = abs(res.matched_target_fov_setting - req.target_fov)
            self.matched_fov_lbl.setText(
                f"Matched Target FOV: {res.matched_target_fov_setting:.2f}° ({req.target_game.fov_type.short_label})"
                + (" · Already matched!" if diff_fov < 0.05 else "")
            )
            self.hero_apply_fov_btn.setVisible(diff_fov >= 0.05)

        self.val_cm.setText(f"{res.target_cm_360:.2f} cm")
        if abs(res.source_cm_360 - res.target_cm_360) > 0.05:
            self.sub_cm.setText(f"{res.target_in_360:.2f} in (was {res.source_cm_360:.1f} cm)")
        else:
            self.sub_cm.setText(f"{res.target_in_360:.2f} in / 360° (exact match)")

        self.val_edpi.setText(f"{res.target_edpi:,.0f}")
        self.sub_edpi.setText(f"Source: {res.source_edpi:,.0f} @ {req.source_dpi} DPI")

        self.val_speed.setText(f"{res.target_deg_per_cm:.2f}°/cm")
        self.sub_speed.setText(f"{res.target_counts_360:,.0f} counts / 360°")

        self.val_fov.setText(f"{res.target_fov_metrics.actual_hfov:.1f}° H")
        scale_txt = f"×{res.fov_scale_factor:.3f} scale" if abs(res.fov_scale_factor - 1.0) > 0.0005 else "1:1 turn"
        self.sub_fov.setText(f"{res.target_fov_metrics.actual_vfov:.1f}° V · {scale_txt}")

        self.gauge.set_values(res.source_cm_360, res.target_cm_360)

        # Warnings
        while self.warnings_lay.count():
            item = self.warnings_lay.takeAt(0)
            if item.widget():
                item.widget().deleteLater()

        theme = self._get_theme()
        if res.warnings:
            self.warnings_widget.setVisible(True)
            for msg in res.warnings:
                banner = QtWidgets.QFrame()
                banner.setProperty("warningBanner", True)
                bl = QtWidgets.QHBoxLayout(banner)
                bl.setContentsMargins(12, 8, 12, 8)
                bl.setSpacing(8)
                ic = QtWidgets.QLabel()
                ic.setPixmap(make_icon("warning", theme.warning_fg, 16).pixmap(16, 16))
                lbl = QtWidgets.QLabel(msg)
                lbl.setProperty("warningText", True)
                lbl.setWordWrap(True)
                bl.addWidget(ic, 0, QtCore.Qt.AlignmentFlag.AlignTop)
                bl.addWidget(lbl, 1)
                self.warnings_lay.addWidget(banner)
        else:
            self.warnings_widget.setVisible(False)

        if req.target_game.notes:
            self.note_lbl.setText(f"Tip ({req.target_game.name}): {req.target_game.notes}")
            self.note_frame.setVisible(True)
        else:
            self.note_frame.setVisible(False)

        self._on_conversion_updated(req, res)

    # --- Persistence ---
    def export_state(self) -> dict[str, Any]:
        return {
            "source_game_id": self.source_panel.game.id,
            "target_game_id": self.target_panel.game.id,
            "source_sens": self.source_panel.get_sens(),
            "source_dpi": self.source_panel.get_dpi(),
            "target_dpi": self.target_panel.get_dpi(),
            "dpi_linked": self.target_panel.is_dpi_linked(),
            "source_fov": self.source_panel.get_fov(),
            "target_fov": self.target_panel.get_fov(),
            "source_multiplier": self.source_panel.get_multiplier(),
            "target_multiplier": self.target_panel.get_multiplier(),
            "source_aspect_id": self.source_panel.get_aspect_id(),
            "source_custom_res": list(self.source_panel.get_custom_res()),
            "target_aspect_id": self.target_panel.get_aspect_id(),
            "target_custom_res": list(self.target_panel.get_custom_res()),
            "aspect_linked": self.target_panel.is_aspect_linked(),
            "method": self.get_method().value,
            "match_percent": self.match_pct_spin.value(),
        }

    def restore_state(self, state: dict[str, Any]) -> None:
        if not state:
            return
        self._updating = True
        try:
            if "source_game_id" in state:
                self.source_panel.set_game(self._get_game_by_id(state["source_game_id"]), reset_values=False, emit=False)
            if "target_game_id" in state:
                self.target_panel.set_game(self._get_game_by_id(state["target_game_id"]), reset_values=False, emit=False)
            if "source_sens" in state:
                self.source_panel.set_sens(float(state["source_sens"]))
            if "source_dpi" in state:
                self.source_panel.set_dpi(int(state["source_dpi"]))
            if "target_dpi" in state:
                self.target_panel.set_dpi(int(state["target_dpi"]))
            if "dpi_linked" in state:
                self.target_panel.set_dpi_linked(bool(state["dpi_linked"]))
            if "source_fov" in state:
                self.source_panel.set_fov(float(state["source_fov"]))
            if "target_fov" in state:
                self.target_panel.set_fov(float(state["target_fov"]))
            if state.get("source_multiplier") is not None:
                self.source_panel.set_multiplier(float(state["source_multiplier"]))
            if state.get("target_multiplier") is not None:
                self.target_panel.set_multiplier(float(state["target_multiplier"]))
            if "source_aspect_id" in state:
                sw, sh = state.get("source_custom_res", [1920, 1080])
                self.source_panel.set_aspect(state["source_aspect_id"], int(sw), int(sh))
            if "target_aspect_id" in state:
                tw, th = state.get("target_custom_res", [1920, 1080])
                self.target_panel.set_aspect(state["target_aspect_id"], int(tw), int(th))
            if "aspect_linked" in state:
                self.target_panel.set_aspect_linked(bool(state["aspect_linked"]))
            if "method" in state:
                try:
                    m = ConversionMethod(state["method"])
                    self.method_toggle.set_current_key(m.value, emit=False)
                except ValueError:
                    pass
            if "match_percent" in state:
                self.match_pct_spin.setValue(float(state["match_percent"]))
        finally:
            self._updating = False
        self._refresh_method_ui()
        self.recalculate()
