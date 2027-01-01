"""All-Games Multi-Conversion Matrix View (PySide6)."""

from __future__ import annotations

from typing import Callable, Optional

from PySide6 import QtCore, QtWidgets

from ..engine import (
    compute_fov_metrics,
    convert_from_cm360,
    convert_sensitivity,
    format_sens,
    setting_from_actual_vfov,
)
from ..games import GAME_CATEGORIES
from ..icons import make_icon
from ..models import ConversionRequest, ConversionResult, FovType, GameProfile
from ..theme import ThemePalette
from ..widgets import SegmentedToggle

CATEGORIES = GAME_CATEGORIES


def _repolish(w: QtWidgets.QWidget) -> None:
    w.style().unpolish(w)
    w.style().polish(w)
    w.update()


class AllGamesView(QtWidgets.QScrollArea):
    """Converts your active setup—or direct cm/360°—across all 22+ games at once."""

    def __init__(
        self,
        get_games: Callable[[], list[GameProfile]],
        get_theme: Callable[[], ThemePalette],
        on_copy: Callable[[str, str], None],
        on_load_target: Callable[[GameProfile], None],
        parent: QtWidgets.QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        self.setWidgetResizable(True)
        self._get_games = get_games
        self._get_theme = get_theme
        self._on_copy = on_copy
        self._on_load_target = on_load_target
        self._active_category = "All"
        self._last_req: Optional[ConversionRequest] = None
        self._last_res: Optional[ConversionResult] = None
        self._cat_buttons: dict[str, QtWidgets.QPushButton] = {}
        self._ready = False

        outer = QtWidgets.QWidget()
        outer_lay = QtWidgets.QHBoxLayout(outer)
        outer_lay.setContentsMargins(16, 16, 16, 24)

        container = QtWidgets.QWidget()
        container.setMaximumWidth(1040)
        root = QtWidgets.QVBoxLayout(container)
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(12)

        # Controls card
        ctrl = QtWidgets.QFrame()
        ctrl.setProperty("card", True)
        cl = QtWidgets.QVBoxLayout(ctrl)
        cl.setContentsMargins(16, 14, 16, 14)
        cl.setSpacing(10)

        top = QtWidgets.QHBoxLayout()
        top.setSpacing(12)
        self.mode_toggle = SegmentedToggle(
            [("convert", "From Convert Tab"), ("direct", "Direct cm/360°")]
        )
        self.mode_toggle.changed.connect(self._on_mode_changed)
        top.addWidget(self.mode_toggle)

        self.summary_lbl = QtWidgets.QLabel("")
        self.summary_lbl.setProperty("muted", True)
        self.summary_lbl.setAlignment(QtCore.Qt.AlignmentFlag.AlignRight | QtCore.Qt.AlignmentFlag.AlignVCenter)
        top.addWidget(self.summary_lbl, 1)
        cl.addLayout(top)

        # Direct cm/360° inputs
        self.direct_widget = QtWidgets.QWidget()
        dl = QtWidgets.QHBoxLayout(self.direct_widget)
        dl.setContentsMargins(0, 2, 0, 2)
        dl.setSpacing(12)

        dl.addWidget(QtWidgets.QLabel("Target cm/360°:"))
        self.direct_cm_spin = QtWidgets.QDoubleSpinBox()
        self.direct_cm_spin.setRange(2.0, 200.0)
        self.direct_cm_spin.setDecimals(2)
        self.direct_cm_spin.setValue(35.0)
        self.direct_cm_spin.setSuffix(" cm")
        self.direct_cm_spin.valueChanged.connect(lambda _v: self.refresh())
        dl.addWidget(self.direct_cm_spin)

        dl.addWidget(QtWidgets.QLabel("Mouse DPI:"))
        self.direct_dpi_spin = QtWidgets.QSpinBox()
        self.direct_dpi_spin.setRange(50, 32000)
        self.direct_dpi_spin.setSingleStep(100)
        self.direct_dpi_spin.setValue(800)
        self.direct_dpi_spin.valueChanged.connect(lambda _v: self.refresh())
        dl.addWidget(self.direct_dpi_spin)

        dl.addWidget(QtWidgets.QLabel("Ref 16:9 HFOV:"))
        self.direct_fov_spin = QtWidgets.QDoubleSpinBox()
        self.direct_fov_spin.setRange(60.0, 140.0)
        self.direct_fov_spin.setDecimals(1)
        self.direct_fov_spin.setValue(103.0)
        self.direct_fov_spin.setSuffix("°")
        self.direct_fov_spin.valueChanged.connect(lambda _v: self.refresh())
        dl.addWidget(self.direct_fov_spin)
        dl.addStretch()
        self.direct_widget.setVisible(False)
        cl.addWidget(self.direct_widget)

        # Search + Categories
        self.search_edit = QtWidgets.QLineEdit()
        self.search_edit.setPlaceholderText("Filter games by name, release year (e.g. 2025), engine, or category…")
        self.search_edit.setClearButtonEnabled(True)
        self.search_edit.textChanged.connect(lambda _t: self.refresh())
        cl.addWidget(self.search_edit)

        cat_scroll = QtWidgets.QScrollArea()
        cat_scroll.setWidgetResizable(True)
        cat_scroll.setFixedHeight(34)
        cat_scroll.setVerticalScrollBarPolicy(QtCore.Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        cat_inner = QtWidgets.QWidget()
        cats_row = QtWidgets.QHBoxLayout(cat_inner)
        cats_row.setContentsMargins(0, 0, 0, 0)
        cats_row.setSpacing(6)
        for cat in CATEGORIES:
            b = QtWidgets.QPushButton(cat)
            b.setProperty("chip", True)
            b.setProperty("chipActive", cat == "All")
            b.setCursor(QtCore.Qt.CursorShape.PointingHandCursor)
            b.clicked.connect(lambda _c, c=cat: self._select_category(c))
            self._cat_buttons[cat] = b
            cats_row.addWidget(b)
        cats_row.addStretch()
        cat_scroll.setWidget(cat_inner)
        cl.addWidget(cat_scroll)

        root.addWidget(ctrl)

        # Rows container
        self.rows_widget = QtWidgets.QWidget()
        self.rows_lay = QtWidgets.QVBoxLayout(self.rows_widget)
        self.rows_lay.setContentsMargins(0, 0, 0, 0)
        self.rows_lay.setSpacing(6)
        root.addWidget(self.rows_widget)
        root.addStretch()

        outer_lay.addStretch()
        outer_lay.addWidget(container, 1)
        outer_lay.addStretch()
        self.setWidget(outer)
        self._ready = True

    def _on_mode_changed(self, key: str) -> None:
        self.direct_widget.setVisible(key == "direct")
        self.refresh()

    def _select_category(self, category: str) -> None:
        self._active_category = category
        for cat, btn in self._cat_buttons.items():
            btn.setProperty("chipActive", cat == category)
            _repolish(btn)
        self.refresh()

    def update_from_conversion(self, req: ConversionRequest, res: ConversionResult) -> None:
        self._last_req = req
        self._last_res = res
        if self.mode_toggle.current_key() == "convert":
            self.refresh()

    def refresh(self) -> None:
        if not self._ready:
            return
        while self.rows_lay.count():
            item = self.rows_lay.takeAt(0)
            if item.widget():
                item.widget().deleteLater()

        is_direct = self.mode_toggle.current_key() == "direct"
        query = self.search_edit.text().strip().lower()
        theme = self._get_theme()

        if is_direct:
            cm360 = self.direct_cm_spin.value()
            dpi = self.direct_dpi_spin.value()
            ref_fov = compute_fov_metrics(self.direct_fov_spin.value(), FovType.HFOV_16_9, 16.0 / 9.0)
            self.summary_lbl.setText(
                f"Direct: {cm360:.2f} cm/360° @ {dpi} DPI · Ref {ref_fov.actual_hfov:.1f}° H"
            )
        elif self._last_req and self._last_res:
            req = self._last_req
            res = self._last_res
            self.summary_lbl.setText(
                f"From {req.source_game.name} ({format_sens(req.source_sens, req.source_game)} @ "
                f"{req.source_dpi} DPI · {res.source_cm_360:.2f} cm/360° · {req.method.short_label})"
            )
        else:
            return

        shown = 0
        for g in self._get_games():
            if self._active_category != "All" and g.category != self._active_category:
                continue
            if query and query not in f"{g.name} {g.year} {g.engine} {g.category}".lower():
                continue

            if is_direct:
                matched_fov = setting_from_actual_vfov(ref_fov.actual_vfov, g.fov_type, 16.0 / 9.0)
                eval_fov = g.default_fov if g.fov_locked else max(g.min_fov, min(g.max_fov, matched_fov))
                sens = convert_from_cm360(g, cm360, dpi, target_fov=eval_fov)
                eff_cm = cm360
                edpi = sens * dpi
            else:
                assert self._last_req is not None and self._last_res is not None
                req = self._last_req
                matched_fov = setting_from_actual_vfov(
                    self._last_res.source_fov_metrics.actual_vfov,
                    g.fov_type,
                    req.target_aspect,
                )
                eval_fov = g.default_fov if g.fov_locked else max(g.min_fov, min(g.max_fov, matched_fov))
                sub_req = ConversionRequest(
                    source_game=req.source_game,
                    target_game=g,
                    source_sens=req.source_sens,
                    source_dpi=req.source_dpi,
                    target_dpi=req.target_dpi,
                    source_fov=req.source_fov,
                    target_fov=eval_fov,
                    source_aspect=req.source_aspect,
                    target_aspect=req.target_aspect,
                    source_multiplier=req.source_multiplier,
                    target_multiplier=g.multiplier_default if g.multiplier_name else None,
                    method=req.method,
                    match_percent=req.match_percent,
                )
                sub_res = convert_sensitivity(sub_req)
                sens = sub_res.target_sens
                eff_cm = sub_res.target_cm_360
                edpi = sub_res.target_edpi

            shown += 1
            card = QtWidgets.QFrame()
            card.setProperty("rowItem", True)
            hl = QtWidgets.QHBoxLayout(card)
            hl.setContentsMargins(14, 10, 14, 10)
            hl.setSpacing(10)

            info_col = QtWidgets.QVBoxLayout()
            info_col.setSpacing(2)
            name_lbl = QtWidgets.QLabel(g.name)
            name_lbl.setStyleSheet("font-weight: 700; font-size: 13.5px;")
            info_col.addWidget(name_lbl)

            fov_note = (
                f"FOV: {g.default_fov:g}° (Fixed)"
                if g.fov_locked
                else f"Match FOV: {matched_fov:.1f}° {g.fov_type.short_label}"
            )
            sub_lbl = QtWidgets.QLabel(
                f"{g.year} · {g.category} · {fov_note} · {eff_cm:.1f} cm/360° · eDPI {edpi:,.0f}"
            )
            sub_lbl.setProperty("muted", True)
            info_col.addWidget(sub_lbl)
            hl.addLayout(info_col, 1)

            sens_lbl = QtWidgets.QLabel(format_sens(sens, g))
            sens_lbl.setProperty("monoBig", True)
            sens_lbl.setAlignment(QtCore.Qt.AlignmentFlag.AlignRight | QtCore.Qt.AlignmentFlag.AlignVCenter)
            sens_lbl.setMinimumWidth(92)
            hl.addWidget(sens_lbl)

            raw_val = f"{sens:.{g.sens_decimals}f}"
            copy_btn = QtWidgets.QPushButton()
            copy_btn.setProperty("flatIcon", True)
            copy_btn.setIcon(make_icon("copy", theme.fg_muted, 16))
            copy_btn.setToolTip(f"Copy {raw_val}")
            copy_btn.setCursor(QtCore.Qt.CursorShape.PointingHandCursor)
            copy_btn.clicked.connect(
                lambda _c, v=raw_val, name=g.name: self._on_copy(v, f"Copied {v} ({name})")
            )
            hl.addWidget(copy_btn)

            open_btn = QtWidgets.QPushButton()
            open_btn.setProperty("flatIcon", True)
            open_btn.setIcon(make_icon("arrow-right", theme.accent, 16))
            open_btn.setToolTip("Set as Target Game in Convert tab")
            open_btn.setCursor(QtCore.Qt.CursorShape.PointingHandCursor)
            open_btn.clicked.connect(lambda _c, game=g: self._on_load_target(game))
            hl.addWidget(open_btn)

            self.rows_lay.addWidget(card)

        if shown == 0:
            empty = QtWidgets.QFrame()
            empty.setProperty("noteBanner", True)
            el = QtWidgets.QHBoxLayout(empty)
            el.setContentsMargins(14, 14, 14, 14)
            el.addWidget(QtWidgets.QLabel("No games match this filter — try clearing your search or selecting 'All'."))
            self.rows_lay.addWidget(empty)
