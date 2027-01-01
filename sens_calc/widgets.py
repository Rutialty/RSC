"""Custom PySide6 / QPainter widgets: Mousepad Gauge, FOV Cone, Segmented Toggle, Toast."""

from __future__ import annotations

import math

from PySide6 import QtCore, QtGui, QtWidgets


def _speed_category(cm: float) -> tuple[str, QtGui.QColor]:
    if cm < 20.0:
        return "Very High Sens (Wrist)", QtGui.QColor(239, 98, 86)
    if cm < 30.0:
        return "Fast (Tracking / Arena)", QtGui.QColor(245, 196, 81)
    if cm < 45.0:
        return "Balanced (Hybrid Arm/Wrist)", QtGui.QColor(218, 170, 56)
    if cm < 65.0:
        return "Precision (Tac FPS / Arm)", QtGui.QColor(245, 196, 81)
    return "Ultra-Low (Full-Arm)", QtGui.QColor(186, 154, 108)


class ToggleSwitch(QtWidgets.QCheckBox):
    """Modern Windows 11 / KDE-style pill toggle switch drawn with QPainter."""

    def __init__(self, text: str = "", parent: QtWidgets.QWidget | None = None) -> None:
        super().__init__(text, parent)
        self.setCursor(QtCore.Qt.CursorShape.PointingHandCursor)
        self._accent = QtGui.QColor("#f5c451")
        self._track_off = QtGui.QColor("#363228")
        self._knob_on = QtGui.QColor("#0b0a07")
        self._knob_off = QtGui.QColor("#f7f4ec")
        self._fg = QtGui.QColor("#f7f4ec")
        self.setMinimumHeight(24)

    def set_colors(self, accent: str, track_off: str, fg: str) -> None:
        self._accent = QtGui.QColor(accent)
        self._track_off = QtGui.QColor(track_off)
        self._fg = QtGui.QColor(fg)
        self._knob_on = QtGui.QColor("#0b0a07") if self._accent.lightness() > 140 else QtGui.QColor("#ffffff")
        self.update()

    def sizeHint(self) -> QtCore.QSize:
        fm = self.fontMetrics()
        text_w = fm.horizontalAdvance(self.text()) if self.text() else 0
        return QtCore.QSize(40 + (10 + text_w if text_w else 0), max(24, fm.height() + 4))

    def hitButton(self, pos: QtCore.QPoint) -> bool:
        return self.rect().contains(pos)

    def paintEvent(self, _event: QtGui.QPaintEvent) -> None:
        p = QtGui.QPainter(self)
        p.setRenderHint(QtGui.QPainter.RenderHint.Antialiasing)
        h = self.height()
        track_w, track_h = 36.0, 20.0
        ty = (h - track_h) / 2.0
        track_rect = QtCore.QRectF(0.0, ty, track_w, track_h)

        p.setPen(QtCore.Qt.PenStyle.NoPen)
        p.setBrush(self._accent if self.isChecked() else self._track_off)
        p.drawRoundedRect(track_rect, track_h / 2.0, track_h / 2.0)

        knob_r = 7.0
        kx = (track_w - 3.0 - knob_r) if self.isChecked() else (3.0 + knob_r)
        ky = ty + track_h / 2.0
        p.setBrush(self._knob_on if self.isChecked() else self._knob_off)
        p.drawEllipse(QtCore.QPointF(kx, ky), knob_r, knob_r)

        if self.text():
            p.setPen(self._fg)
            text_rect = QtCore.QRectF(track_w + 10.0, 0.0, self.width() - track_w - 10.0, h)
            p.drawText(
                text_rect,
                QtCore.Qt.AlignmentFlag.AlignVCenter | QtCore.Qt.AlignmentFlag.AlignLeft,
                self.text(),
            )
        p.end()


class SegmentedToggle(QtWidgets.QFrame):
    """Crisp pill-style mutually exclusive segmented button group."""

    changed = QtCore.Signal(str)

    def __init__(
        self, items: list[tuple[str, str]], parent: QtWidgets.QWidget | None = None
    ) -> None:
        super().__init__(parent)
        self.setProperty("segmented", True)
        layout = QtWidgets.QHBoxLayout(self)
        layout.setContentsMargins(3, 3, 3, 3)
        layout.setSpacing(2)

        self._group = QtWidgets.QButtonGroup(self)
        self._group.setExclusive(True)
        self._buttons: dict[str, QtWidgets.QPushButton] = {}
        self._current: str = items[0][0] if items else ""

        for key, label in items:
            btn = QtWidgets.QPushButton(label)
            btn.setCheckable(True)
            btn.setProperty("segBtn", True)
            btn.setCursor(QtCore.Qt.CursorShape.PointingHandCursor)
            self._group.addButton(btn)
            self._buttons[key] = btn
            layout.addWidget(btn)
            btn.clicked.connect(lambda _checked, k=key: self._on_click(k))

        if items:
            self._buttons[items[0][0]].setChecked(True)

    def _on_click(self, key: str) -> None:
        if key != self._current:
            self._current = key
            self.changed.emit(key)

    def current_key(self) -> str:
        return self._current

    def set_current_key(self, key: str, emit: bool = False) -> None:
        if key in self._buttons:
            self._current = key
            self._buttons[key].setChecked(True)
            if emit:
                self.changed.emit(key)


class ToastBanner(QtWidgets.QFrame):
    """Floating toast notification overlay at the bottom-center of the window."""

    def __init__(self, parent: QtWidgets.QWidget) -> None:
        super().__init__(parent)
        self.setObjectName("toastBanner")
        self.setAttribute(QtCore.Qt.WidgetAttribute.WA_TransparentForMouseEvents)
        layout = QtWidgets.QHBoxLayout(self)
        layout.setContentsMargins(16, 8, 16, 8)
        self._label = QtWidgets.QLabel("")
        self._label.setObjectName("toastLabel")
        layout.addWidget(self._label)

        self._timer = QtCore.QTimer(self)
        self._timer.setSingleShot(True)
        self._timer.timeout.connect(self.hide)
        self.hide()

    def show_message(self, message: str, duration_ms: int = 2200) -> None:
        self._label.setText(message)
        self.adjustSize()
        self._reposition()
        self.show()
        self.raise_()
        self._timer.start(duration_ms)

    def _reposition(self) -> None:
        parent = self.parentWidget()
        if parent is None:
            return
        x = max(16, (parent.width() - self.width()) // 2)
        y = max(16, parent.height() - self.height() - 22)
        self.move(x, y)


class MousepadDistanceGauge(QtWidgets.QWidget):
    """Anti-aliased QPainter gauge showing 360° swipe distance relative to mousepad widths."""

    def __init__(self, parent: QtWidgets.QWidget | None = None) -> None:
        super().__init__(parent)
        self.source_cm: float = 34.6
        self.target_cm: float = 34.6
        self.dark_mode: bool = True
        self.setMinimumHeight(96)
        self.setSizePolicy(
            QtWidgets.QSizePolicy.Policy.Expanding,
            QtWidgets.QSizePolicy.Policy.Fixed,
        )

    def set_values(self, source_cm: float, target_cm: float) -> None:
        self.source_cm = max(0.5, source_cm)
        self.target_cm = max(0.5, target_cm)
        self.update()

    def set_dark_mode(self, dark: bool) -> None:
        self.dark_mode = dark
        self.update()

    def paintEvent(self, _event: QtGui.QPaintEvent) -> None:
        p = QtGui.QPainter(self)
        p.setRenderHint(QtGui.QPainter.RenderHint.Antialiasing)
        w = float(self.width())
        dark = self.dark_mode

        fg = QtGui.QColor(235, 240, 248) if dark else QtGui.QColor(26, 34, 48)
        muted = QtGui.QColor(152, 165, 184) if dark else QtGui.QColor(96, 108, 128)

        pad_x = 14.0
        bar_w = max(80.0, w - 2.0 * pad_x)
        bar_y = 44.0
        bar_h = 16.0
        max_cm = max(
            80.0,
            math.ceil(max(self.source_cm, self.target_cm) / 20.0) * 20.0 + 10.0,
        )

        def cm_to_x(cm: float) -> float:
            frac = max(0.0, min(1.0, cm / max_cm))
            return pad_x + frac * bar_w

        # Header title + speed category pill
        title_font = QtGui.QFont(self.font())
        title_font.setPointSizeF(8.5)
        title_font.setBold(True)
        p.setFont(title_font)
        p.setPen(muted)
        p.drawText(QtCore.QPointF(pad_x, 15.0), "360° MOUSEPAD SWIPE DISTANCE")

        cat_label, cat_color = _speed_category(self.target_cm)
        fm = QtGui.QFontMetricsF(title_font)
        pill_w = fm.horizontalAdvance(cat_label) + 16.0
        pill_rect = QtCore.QRectF(w - pad_x - pill_w, 2.0, pill_w, 19.0)
        bg_pill = QtGui.QColor(cat_color)
        bg_pill.setAlpha(48 if dark else 34)
        p.setPen(QtCore.Qt.PenStyle.NoPen)
        p.setBrush(bg_pill)
        p.drawRoundedRect(pill_rect, 9.5, 9.5)
        p.setPen(cat_color)
        p.drawText(pill_rect, QtCore.Qt.AlignmentFlag.AlignCenter, cat_label)

        # Clipped color-zone bar
        bar_rect = QtCore.QRectF(pad_x, bar_y, bar_w, bar_h)
        clip_path = QtGui.QPainterPath()
        clip_path.addRoundedRect(bar_rect, 8.0, 8.0)
        p.save()
        p.setClipPath(clip_path)

        zones = [
            (0.0, 20.0, QtGui.QColor(219, 94, 72)),
            (20.0, 30.0, QtGui.QColor(232, 152, 54)),
            (30.0, 45.0, QtGui.QColor(245, 196, 81)),
            (45.0, 65.0, QtGui.QColor(202, 152, 46)),
            (65.0, max_cm, QtGui.QColor(148, 122, 74)),
        ]
        for z0, z1, col in zones:
            x0 = cm_to_x(z0)
            x1 = cm_to_x(min(z1, max_cm))
            if x1 > x0:
                c = QtGui.QColor(col)
                c.setAlpha(84 if dark else 66)
                p.fillRect(QtCore.QRectF(x0, bar_y, x1 - x0, bar_h), c)

        tx = cm_to_x(self.target_cm)
        accent_bar = QtGui.QColor(cat_color)
        accent_bar.setAlpha(175)
        p.fillRect(
            QtCore.QRectF(pad_x, bar_y + bar_h - 4.0, max(0.0, tx - pad_x), 4.0),
            accent_bar,
        )
        p.restore()

        # Border
        border_col = QtGui.QColor(fg)
        border_col.setAlpha(38)
        p.setPen(QtGui.QPen(border_col, 1.0))
        p.setBrush(QtCore.Qt.BrushStyle.NoBrush)
        p.drawRoundedRect(bar_rect, 8.0, 8.0)

        # Pad width reference ticks
        tick_font = QtGui.QFont(self.font())
        tick_font.setPointSizeF(8.0)
        p.setFont(tick_font)
        tfm = QtGui.QFontMetricsF(tick_font)
        refs = [
            (0.0, "0"),
            (25.0, "25cm (S)"),
            (35.0, "35cm (M)"),
            (45.0, "45cm (L)"),
            (50.0, "50cm (XL)"),
            (max_cm, f"{int(max_cm)}cm"),
        ]
        for cm_val, label in refs:
            if cm_val > max_cm:
                continue
            rx = cm_to_x(cm_val)
            tick_pen = QtGui.QColor(muted)
            tick_pen.setAlpha(120)
            p.setPen(QtGui.QPen(tick_pen, 1.0))
            p.drawLine(QtCore.QPointF(rx, bar_y + bar_h + 2.0), QtCore.QPointF(rx, bar_y + bar_h + 6.0))
            tw = tfm.horizontalAdvance(label)
            lx = max(pad_x, min(w - pad_x - tw, rx - tw / 2.0))
            p.setPen(muted)
            p.drawText(QtCore.QPointF(lx, bar_y + bar_h + 18.0), label)

        # Source ghost marker when FOV scaling changes cm/360
        differs = abs(self.source_cm - self.target_cm) > 0.05
        if differs:
            sx = cm_to_x(self.source_cm)
            p.setPen(QtGui.QPen(muted, 2.0))
            p.drawLine(QtCore.QPointF(sx, bar_y - 5.0), QtCore.QPointF(sx, bar_y + bar_h + 4.0))
            p.setBrush(muted)
            p.setPen(QtCore.Qt.PenStyle.NoPen)
            p.drawEllipse(QtCore.QPointF(sx, bar_y - 6.0), 3.5, 3.5)

        # Primary target pin
        p.setPen(QtGui.QPen(cat_color, 2.5))
        p.drawLine(QtCore.QPointF(tx, bar_y - 5.0), QtCore.QPointF(tx, bar_y + bar_h + 4.0))
        p.setPen(QtCore.Qt.PenStyle.NoPen)
        p.setBrush(cat_color)
        p.drawEllipse(QtCore.QPointF(tx, bar_y + bar_h / 2.0), 6.0, 6.0)
        p.setBrush(QtGui.QColor(255, 255, 255))
        p.drawEllipse(QtCore.QPointF(tx, bar_y + bar_h / 2.0), 2.8, 2.8)

        # Floating readout tag above marker
        tag = f"{self.target_cm:.1f} cm"
        if differs:
            tag = f"From {self.source_cm:.1f} → To {self.target_cm:.1f} cm"
        mono_font = QtGui.QFont("Monospace")
        mono_font.setPointSizeF(8.8)
        mono_font.setBold(True)
        p.setFont(mono_font)
        mfm = QtGui.QFontMetricsF(mono_font)
        tw = mfm.horizontalAdvance(tag)
        tag_x = max(pad_x, min(w - pad_x - tw, tx - tw / 2.0))
        p.setPen(fg)
        p.drawText(QtCore.QPointF(tag_x, bar_y - 9.0), tag)
        p.end()


class FovConeVisualizer(QtWidgets.QWidget):
    """Anti-aliased QPainter top-down dual-FOV camera frustum visualizer."""

    def __init__(self, parent: QtWidgets.QWidget | None = None) -> None:
        super().__init__(parent)
        self.fov_a_hfov: float = 106.26
        self.fov_b_hfov: float = 51.0
        self.label_a: str = "Hip / FOV A"
        self.label_b: str = "ADS / FOV B"
        self.dark_mode: bool = True
        self.setMinimumHeight(215)
        self.setSizePolicy(
            QtWidgets.QSizePolicy.Policy.Expanding,
            QtWidgets.QSizePolicy.Policy.Fixed,
        )

    def set_fovs(
        self,
        fov_a_hfov: float,
        fov_b_hfov: float,
        label_a: str = "Hip / FOV A",
        label_b: str = "ADS / FOV B",
    ) -> None:
        self.fov_a_hfov = max(1.0, min(175.0, fov_a_hfov))
        self.fov_b_hfov = max(1.0, min(175.0, fov_b_hfov))
        self.label_a = label_a
        self.label_b = label_b
        self.update()

    def set_dark_mode(self, dark: bool) -> None:
        self.dark_mode = dark
        self.update()

    def paintEvent(self, _event: QtGui.QPaintEvent) -> None:
        p = QtGui.QPainter(self)
        p.setRenderHint(QtGui.QPainter.RenderHint.Antialiasing)
        w = float(self.width())
        h = float(self.height())
        dark = self.dark_mode

        fg = QtGui.QColor(247, 244, 236) if dark else QtGui.QColor(24, 22, 18)
        muted = QtGui.QColor(155, 149, 136) if dark else QtGui.QColor(102, 95, 82)
        col_a = QtGui.QColor(245, 196, 81) if dark else QtGui.QColor(184, 134, 11)   # Gold
        col_b = QtGui.QColor(226, 220, 204) if dark else QtGui.QColor(71, 66, 56)    # Platinum / Charcoal

        cx = w / 2.0
        cy = h - 26.0
        radius = max(55.0, min(w * 0.42, h - 50.0))

        # Concentric radar rings (upper semicircle: Qt angles in 1/16 deg, 0=3 o'clock, +CCW)
        ring_col = QtGui.QColor(muted)
        ring_col.setAlpha(48)
        p.setPen(QtGui.QPen(ring_col, 1.0))
        p.setBrush(QtCore.Qt.BrushStyle.NoBrush)
        for frac in (0.33, 0.66, 1.0):
            r = radius * frac
            p.drawArc(QtCore.QRectF(cx - r, cy - r, 2 * r, 2 * r), 0, 180 * 16)

        # Center dashed sightline
        dash_pen = QtGui.QPen(muted, 1.0, QtCore.Qt.PenStyle.DashLine)
        dash_col = QtGui.QColor(muted)
        dash_col.setAlpha(95)
        dash_pen.setColor(dash_col)
        p.setPen(dash_pen)
        p.drawLine(QtCore.QPointF(cx, cy), QtCore.QPointF(cx, cy - radius - 8.0))

        def draw_cone(hfov_deg: float, color: QtGui.QColor, r_scale: float, alpha: int) -> None:
            r = radius * r_scale
            rect = QtCore.QRectF(cx - r, cy - r, 2 * r, 2 * r)
            # 90° is straight UP; wedge spans [90 - hfov/2, 90 + hfov/2]
            start_deg = 90.0 - hfov_deg / 2.0
            fill = QtGui.QColor(color)
            fill.setAlpha(alpha)
            p.setBrush(fill)
            p.setPen(QtGui.QPen(color, 2.0))
            p.drawPie(rect, int(round(start_deg * 16)), int(round(hfov_deg * 16)))

        if self.fov_a_hfov >= self.fov_b_hfov:
            draw_cone(self.fov_a_hfov, col_a, 1.0, 56 if dark else 44)
            draw_cone(self.fov_b_hfov, col_b, 0.86, 68 if dark else 54)
        else:
            draw_cone(self.fov_b_hfov, col_b, 1.0, 56 if dark else 44)
            draw_cone(self.fov_a_hfov, col_a, 0.86, 68 if dark else 54)

        # Origin dot
        p.setPen(QtCore.Qt.PenStyle.NoPen)
        p.setBrush(fg)
        p.drawEllipse(QtCore.QPointF(cx, cy), 4.8, 4.8)

        # Legends (top-left & top-right)
        leg_font = QtGui.QFont(self.font())
        leg_font.setPointSizeF(9.0)
        leg_font.setBold(True)
        p.setFont(leg_font)
        lfm = QtGui.QFontMetricsF(leg_font)

        p.setBrush(col_a)
        p.drawEllipse(QtCore.QPointF(16.0, 14.0), 4.5, 4.5)
        p.setPen(fg)
        p.drawText(QtCore.QPointF(26.0, 18.0), f"{self.label_a}: {self.fov_a_hfov:.1f}° H")

        txt_b = f"{self.label_b}: {self.fov_b_hfov:.1f}° H"
        bw = lfm.horizontalAdvance(txt_b)
        bx = max(w / 2.0 + 14.0, w - 14.0 - bw)
        p.setPen(QtCore.Qt.PenStyle.NoPen)
        p.setBrush(col_b)
        p.drawEllipse(QtCore.QPointF(bx - 10.0, 14.0), 4.5, 4.5)
        p.setPen(fg)
        p.drawText(QtCore.QPointF(bx, 18.0), txt_b)

        # Delta readout
        diff = self.fov_b_hfov - self.fov_a_hfov
        sign = "+" if diff >= 0 else ""
        delta_txt = f"Δ HFOV: {sign}{diff:.2f}°"
        mono_font = QtGui.QFont("Monospace")
        mono_font.setPointSizeF(8.8)
        mono_font.setBold(True)
        p.setFont(mono_font)
        mfm = QtGui.QFontMetricsF(mono_font)
        dw = mfm.horizontalAdvance(delta_txt)
        p.setPen(muted)
        p.drawText(QtCore.QPointF(cx - dw / 2.0, h - 6.0), delta_txt)
        p.end()
