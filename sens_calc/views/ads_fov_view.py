"""ADS / Scope Zoom Calculator & Dual-FOV Cone Visualizer View (PySide6)."""

from __future__ import annotations

import math
from dataclasses import dataclass
from typing import Callable

from PySide6 import QtCore, QtWidgets

from ..engine import (
    compute_ads_multipliers,
    compute_fov_metrics,
    setting_from_actual_vfov,
)
from ..icons import make_icon
from ..models import ASPECT_RATIO_PRESETS, FovType
from ..theme import ThemePalette
from ..widgets import FovConeVisualizer, SegmentedToggle


@dataclass(frozen=True)
class OpticPreset:
    label: str
    hip_fov: float
    hip_type: FovType
    ads_fov: float
    ads_type: FovType


OPTIC_PRESETS: list[OpticPreset] = [
    OpticPreset("Custom FOVs", 103.0, FovType.HFOV_16_9, 51.0, FovType.HFOV_16_9),
    OpticPreset("CS2 — AWP / SSG 08 (Zoom 1: 40° 4:3)", 90.0, FovType.HFOV_4_3, 40.0, FovType.HFOV_4_3),
    OpticPreset("CS2 — AWP (Zoom 2: 15° 4:3)", 90.0, FovType.HFOV_4_3, 15.0, FovType.HFOV_4_3),
    OpticPreset("Valorant — Rifle ADS (1.25×)", 103.0, FovType.HFOV_16_9, 90.37, FovType.HFOV_16_9),
    OpticPreset("Valorant — Operator Zoom 1 (2.5×)", 103.0, FovType.HFOV_16_9, 53.39, FovType.HFOV_16_9),
    OpticPreset("Valorant — Operator Zoom 2 (5.0×)", 103.0, FovType.HFOV_16_9, 28.23, FovType.HFOV_16_9),
    OpticPreset("Overwatch 2 — Widowmaker / Ana (51°)", 103.0, FovType.HFOV_16_9, 51.0, FovType.HFOV_16_9),
    OpticPreset("Overwatch 2 — Ashe ADS (65.8°)", 103.0, FovType.HFOV_16_9, 65.8, FovType.HFOV_16_9),
    OpticPreset("Apex Legends — 1× Sight (FOV 110)", 110.0, FovType.HFOV_4_3, 94.3, FovType.HFOV_4_3),
    OpticPreset("Apex Legends — 2× HCOG Bruiser (FOV 110)", 110.0, FovType.HFOV_4_3, 64.5, FovType.HFOV_4_3),
    OpticPreset("Apex Legends — 3× HCOG Ranger (FOV 110)", 110.0, FovType.HFOV_4_3, 44.0, FovType.HFOV_4_3),
    OpticPreset("R6 Siege — 1× Sight (VFOV 84)", 84.0, FovType.VFOV, 75.6, FovType.VFOV),
    OpticPreset("R6 Siege — 2.5× ACOG (VFOV 84)", 84.0, FovType.VFOV, 35.3, FovType.VFOV),
]


class AdsFovView(QtWidgets.QScrollArea):
    """Interactive FOV cone diagram, cross-format FOV converter, and ADS sensitivity calculator."""

    def __init__(
        self,
        get_theme: Callable[[], ThemePalette],
        on_copy: Callable[[str, str], None],
        get_convert_snapshot: Callable[[], tuple[float, FovType, float, FovType, float, float]],
        parent: QtWidgets.QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        self.setWidgetResizable(True)
        self._get_theme = get_theme
        self._on_copy = on_copy
        self._get_convert_snapshot = get_convert_snapshot
        self._fov_types = list(FovType)
        self._ar_presets = [p for p in ASPECT_RATIO_PRESETS if p.id != "custom"]
        self._updating = True
        self._copy_values: dict[str, tuple[str, str]] = {}

        outer = QtWidgets.QWidget()
        outer_lay = QtWidgets.QHBoxLayout(outer)
        outer_lay.setContentsMargins(16, 16, 16, 24)

        container = QtWidgets.QWidget()
        container.setMaximumWidth(1040)
        root = QtWidgets.QVBoxLayout(container)
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(14)

        # --- Card 1: Dual FOV Cone Visualizer ---
        vis_card = QtWidgets.QFrame()
        vis_card.setProperty("card", True)
        vl = QtWidgets.QVBoxLayout(vis_card)
        vl.setContentsMargins(16, 14, 16, 14)
        vl.setSpacing(10)

        vh = QtWidgets.QHBoxLayout()
        vt = QtWidgets.QLabel("FOV GEOMETRY & CONE COMPARISON")
        vt.setProperty("kicker", True)
        vh.addWidget(vt, 1)

        self.sync_btn = QtWidgets.QPushButton(" Sync from Convert Tab")
        self.sync_btn.setProperty("pill", True)
        self.sync_btn.setCursor(QtCore.Qt.CursorShape.PointingHandCursor)
        self.sync_btn.clicked.connect(self._sync_from_convert)
        vh.addWidget(self.sync_btn)
        vl.addLayout(vh)

        self.cone_vis = FovConeVisualizer()
        vl.addWidget(self.cone_vis)

        eq_banner = QtWidgets.QFrame()
        eq_banner.setProperty("noteBanner", True)
        el = QtWidgets.QHBoxLayout(eq_banner)
        el.setContentsMargins(12, 8, 12, 8)
        self.fov_conv_lbl = QtWidgets.QLabel("")
        self.fov_conv_lbl.setProperty("muted", True)
        self.fov_conv_lbl.setWordWrap(True)
        el.addWidget(self.fov_conv_lbl)
        vl.addWidget(eq_banner)
        root.addWidget(vis_card)

        # --- Card 2: Parameters ---
        params_card = QtWidgets.QFrame()
        params_card.setProperty("card", True)
        pl = QtWidgets.QVBoxLayout(params_card)
        pl.setContentsMargins(16, 14, 16, 16)
        pl.setSpacing(10)

        pk = QtWidgets.QLabel("ADS / SCOPE & FOV PARAMETERS")
        pk.setProperty("kicker", True)
        pl.addWidget(pk)

        grid = QtWidgets.QGridLayout()
        grid.setHorizontalSpacing(14)
        grid.setVerticalSpacing(10)

        # Row 0: Optic Preset & Aspect Ratio
        self.preset_combo = QtWidgets.QComboBox()
        for p in OPTIC_PRESETS:
            self.preset_combo.addItem(p.label)
        self.preset_combo.setCurrentIndex(6)  # OW2 Widow/Ana
        self.preset_combo.currentIndexChanged.connect(self._on_preset_selected)
        grid.addWidget(QtWidgets.QLabel("Optic / Scope Preset:"), 0, 0)
        grid.addWidget(self.preset_combo, 0, 1)

        self.ar_combo = QtWidgets.QComboBox()
        for p in self._ar_presets:
            self.ar_combo.addItem(p.label)
        self.ar_combo.currentIndexChanged.connect(lambda _i: self.recalculate())
        grid.addWidget(QtWidgets.QLabel("Aspect Ratio:"), 0, 2)
        grid.addWidget(self.ar_combo, 0, 3)

        # Row 1: Hipfire FOV A
        self.hip_type_combo = QtWidgets.QComboBox()
        for ft in self._fov_types:
            self.hip_type_combo.addItem(ft.label)
        self.hip_type_combo.setCurrentIndex(self._fov_types.index(FovType.HFOV_16_9))
        self.hip_type_combo.currentIndexChanged.connect(lambda _i: self.recalculate())
        grid.addWidget(QtWidgets.QLabel("Hipfire / FOV A Type:"), 1, 0)
        grid.addWidget(self.hip_type_combo, 1, 1)

        self.hip_fov_spin = QtWidgets.QDoubleSpinBox()
        self.hip_fov_spin.setRange(10.0, 160.0)
        self.hip_fov_spin.setDecimals(2)
        self.hip_fov_spin.setValue(103.0)
        self.hip_fov_spin.setSuffix("°")
        self.hip_fov_spin.valueChanged.connect(lambda _v: self.recalculate())
        grid.addWidget(QtWidgets.QLabel("Hipfire / FOV A:"), 1, 2)
        grid.addWidget(self.hip_fov_spin, 1, 3)

        # Row 2: ADS FOV B
        self.ads_type_combo = QtWidgets.QComboBox()
        for ft in self._fov_types:
            self.ads_type_combo.addItem(ft.label)
        self.ads_type_combo.setCurrentIndex(self._fov_types.index(FovType.HFOV_16_9))
        self.ads_type_combo.currentIndexChanged.connect(lambda _i: self.recalculate())
        grid.addWidget(QtWidgets.QLabel("ADS / FOV B Type:"), 2, 0)
        grid.addWidget(self.ads_type_combo, 2, 1)

        self.ads_fov_spin = QtWidgets.QDoubleSpinBox()
        self.ads_fov_spin.setRange(5.0, 160.0)
        self.ads_fov_spin.setDecimals(2)
        self.ads_fov_spin.setValue(51.0)
        self.ads_fov_spin.setSuffix("°")
        self.ads_fov_spin.valueChanged.connect(lambda _v: self.recalculate())
        grid.addWidget(QtWidgets.QLabel("ADS / FOV B:"), 2, 2)
        grid.addWidget(self.ads_fov_spin, 2, 3)

        # Row 3: Quick Zoom chips
        zoom_row = QtWidgets.QHBoxLayout()
        zoom_row.setSpacing(5)
        for z in (1.25, 1.5, 2.0, 2.5, 4.0, 6.0, 8.0):
            zb = QtWidgets.QPushButton(f"{z:g}×")
            zb.setProperty("chip", True)
            zb.setCursor(QtCore.Qt.CursorShape.PointingHandCursor)
            zb.clicked.connect(lambda _c, zoom=z: self._apply_zoom_factor(zoom))
            zoom_row.addWidget(zb)
        zoom_row.addStretch()
        grid.addWidget(QtWidgets.QLabel("Quick Zoom Factor:"), 3, 0)
        grid.addLayout(zoom_row, 3, 1, 1, 3)

        # Row 4: Hipfire cm/360° & Custom MD
        self.hip_cm_spin = QtWidgets.QDoubleSpinBox()
        self.hip_cm_spin.setRange(2.0, 200.0)
        self.hip_cm_spin.setDecimals(2)
        self.hip_cm_spin.setValue(35.0)
        self.hip_cm_spin.setSuffix(" cm")
        self.hip_cm_spin.valueChanged.connect(lambda _v: self.recalculate())
        grid.addWidget(QtWidgets.QLabel("Hipfire cm/360°:"), 4, 0)
        grid.addWidget(self.hip_cm_spin, 4, 1)

        custom_md = QtWidgets.QHBoxLayout()
        custom_md.setSpacing(6)
        self.axis_toggle = SegmentedToggle([("horizontal", "MDH"), ("vertical", "MDV")])
        self.axis_toggle.set_current_key("vertical", emit=False)
        self.axis_toggle.changed.connect(lambda _k: self.recalculate())
        custom_md.addWidget(self.axis_toggle)

        self.custom_pct_spin = QtWidgets.QDoubleSpinBox()
        self.custom_pct_spin.setRange(0.0, 200.0)
        self.custom_pct_spin.setDecimals(2)
        self.custom_pct_spin.setSingleStep(5.0)
        self.custom_pct_spin.setValue(133.33)
        self.custom_pct_spin.setSuffix("%")
        self.custom_pct_spin.valueChanged.connect(lambda _v: self.recalculate())
        custom_md.addWidget(self.custom_pct_spin, 1)

        grid.addWidget(QtWidgets.QLabel("Custom Monitor Dist:"), 4, 2)
        grid.addLayout(custom_md, 4, 3)

        grid.setColumnStretch(1, 1)
        grid.setColumnStretch(3, 1)
        pl.addLayout(grid)
        root.addWidget(params_card)

        # --- Card 3: 5 ADS Multiplier Result Cards ---
        cards_row = QtWidgets.QHBoxLayout()
        cards_row.setSpacing(10)
        self._copy_buttons: list[QtWidgets.QPushButton] = []

        self.lbl_focal, self.sub_focal = self._add_ads_card(cards_row, "focal", "FOCAL LENGTH (0%)", highlight=True)
        self.lbl_mdh50, self.sub_mdh50 = self._add_ads_card(cards_row, "mdh50", "MDH 50%")
        self.lbl_usa, self.sub_usa = self._add_ads_card(cards_row, "usa", "MDH 75% / USA 133%")
        self.lbl_mdh100, self.sub_mdh100 = self._add_ads_card(cards_row, "mdh100", "MDH 100% (EDGE)")
        self.lbl_custom, self.sub_custom = self._add_ads_card(cards_row, "custom", "CUSTOM MD")
        root.addLayout(cards_row)
        root.addStretch()

        outer_lay.addStretch()
        outer_lay.addWidget(container, 1)
        outer_lay.addStretch()
        self.setWidget(outer)

        self.apply_theme_palette(get_theme())
        self._updating = False
        self._on_preset_selected(self.preset_combo.currentIndex())

    def apply_theme_palette(self, theme: ThemePalette) -> None:
        self.cone_vis.set_dark_mode(theme.is_dark)
        self.sync_btn.setIcon(make_icon("refresh", theme.fg, 14))
        for btn in self._copy_buttons:
            btn.setIcon(make_icon("copy", theme.fg_muted, 14))

    def _add_ads_card(
        self,
        parent_lay: QtWidgets.QHBoxLayout,
        key: str,
        title: str,
        highlight: bool = False,
    ) -> tuple[QtWidgets.QLabel, QtWidgets.QLabel]:
        card = QtWidgets.QFrame()
        card.setProperty("adsHighlight" if highlight else "card", True)
        lay = QtWidgets.QVBoxLayout(card)
        lay.setContentsMargins(12, 12, 12, 12)
        lay.setSpacing(4)

        top = QtWidgets.QHBoxLayout()
        lbl = QtWidgets.QLabel(title)
        lbl.setProperty("kicker", True)
        top.addWidget(lbl, 1)

        btn = QtWidgets.QPushButton()
        btn.setProperty("flatIcon", True)
        btn.setToolTip("Copy multiplier")
        btn.setCursor(QtCore.Qt.CursorShape.PointingHandCursor)
        btn.clicked.connect(lambda _c, k=key: self._copy_card(k))
        self._copy_buttons.append(btn)
        top.addWidget(btn)
        lay.addLayout(top)

        val = QtWidgets.QLabel("—")
        val.setProperty("monoBig", True)
        sub = QtWidgets.QLabel("")
        sub.setProperty("muted", True)
        sub.setWordWrap(True)
        lay.addWidget(val)
        lay.addWidget(sub)

        parent_lay.addWidget(card, 1)
        return val, sub

    def _copy_card(self, key: str) -> None:
        if key in self._copy_values:
            val, desc = self._copy_values[key]
            self._on_copy(val, f"Copied {val} ({desc})")

    def _on_preset_selected(self, idx: int) -> None:
        if idx <= 0:
            self.recalculate()
            return
        preset = OPTIC_PRESETS[idx]
        self._updating = True
        self.hip_type_combo.setCurrentIndex(self._fov_types.index(preset.hip_type))
        self.hip_fov_spin.setValue(preset.hip_fov)
        self.ads_type_combo.setCurrentIndex(self._fov_types.index(preset.ads_type))
        self.ads_fov_spin.setValue(preset.ads_fov)
        self._updating = False
        self.recalculate()

    def _apply_zoom_factor(self, zoom: float) -> None:
        ar = self._ar_presets[self.ar_combo.currentIndex()].ratio
        hip_type = self._fov_types[self.hip_type_combo.currentIndex()]
        ads_type = self._fov_types[self.ads_type_combo.currentIndex()]
        hip = compute_fov_metrics(self.hip_fov_spin.value(), hip_type, ar)
        tan_v = math.tan(math.radians(hip.actual_vfov) / 2.0) / zoom
        ads_vfov = math.degrees(2.0 * math.atan(tan_v))
        ads_setting = setting_from_actual_vfov(ads_vfov, ads_type, ar)
        self._updating = True
        self.preset_combo.setCurrentIndex(0)
        self.ads_fov_spin.setValue(round(ads_setting, 2))
        self._updating = False
        self.recalculate()

    def _sync_from_convert(self) -> None:
        src_fov, src_type, tgt_fov, tgt_type, cm360, _ar = self._get_convert_snapshot()
        self._updating = True
        self.preset_combo.setCurrentIndex(0)
        self.hip_type_combo.setCurrentIndex(self._fov_types.index(src_type))
        self.hip_fov_spin.setValue(src_fov)
        self.ads_type_combo.setCurrentIndex(self._fov_types.index(tgt_type))
        self.ads_fov_spin.setValue(tgt_fov)
        self.hip_cm_spin.setValue(cm360)
        self._updating = False
        self.recalculate()

    def recalculate(self) -> None:
        if self._updating:
            return
        ar = self._ar_presets[self.ar_combo.currentIndex()].ratio
        hip_type = self._fov_types[self.hip_type_combo.currentIndex()]
        ads_type = self._fov_types[self.ads_type_combo.currentIndex()]
        hip_fov = self.hip_fov_spin.value()
        ads_fov = self.ads_fov_spin.value()
        hip_cm = self.hip_cm_spin.value()
        axis = self.axis_toggle.current_key()
        custom_pct = self.custom_pct_spin.value()

        res = compute_ads_multipliers(
            hip_fov_setting=hip_fov,
            hip_fov_type=hip_type,
            ads_fov_setting=ads_fov,
            ads_fov_type=ads_type,
            aspect_ratio=ar,
            hip_cm_360=hip_cm,
            custom_axis=axis,
            custom_percent=custom_pct,
        )

        self.cone_vis.set_fovs(
            res.hip_hfov, res.ads_hfov, label_a="Hip / FOV A", label_b="ADS / FOV B"
        )

        eq_43 = setting_from_actual_vfov(res.hip_vfov, FovType.HFOV_4_3, ar)
        eq_169 = setting_from_actual_vfov(res.hip_vfov, FovType.HFOV_16_9, ar)
        self.fov_conv_lbl.setText(
            f"FOV A Equivalents →  VFOV: {res.hip_vfov:.2f}°  |  "
            f"4:3 HFOV (CS2/Apex): {eq_43:.2f}°  |  "
            f"16:9 HFOV (OW2/CoD): {eq_169:.2f}°  |  "
            f"Optical Zoom (A→B): {res.zoom_ratio:.2f}×"
        )

        def set_card(
            key: str, lbl: QtWidgets.QLabel, sub: QtWidgets.QLabel, mult: float, desc: str
        ) -> None:
            cm_ads = hip_cm / mult if mult > 0 else hip_cm
            lbl.setText(f"{mult:.4f}")
            sub.setText(f"{mult * 100.0:.2f}% · {cm_ads:.1f} cm/360°")
            self._copy_values[key] = (f"{mult:.4f}", desc)

        set_card("focal", self.lbl_focal, self.sub_focal, res.focal_length_mult, "Focal Length 0%")
        set_card("mdh50", self.lbl_mdh50, self.sub_mdh50, res.mdh_50_mult, "MDH 50%")
        set_card("usa", self.lbl_usa, self.sub_usa, res.mdv_133_mult, "MDV 133.33% / USA")
        set_card("mdh100", self.lbl_mdh100, self.sub_mdh100, res.mdh_100_mult, "MDH 100%")
        axis_tag = f"{'MDH' if axis == 'horizontal' else 'MDV'} {custom_pct:g}%"
        set_card("custom", self.lbl_custom, self.sub_custom, res.custom_md_mult, axis_tag)
