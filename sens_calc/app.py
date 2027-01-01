"""Main cross-platform PySide6 / Qt6 Application Window for RSC (Rutial Sensitivity Calculator)."""

from __future__ import annotations

import ctypes
import sys

from PySide6 import QtCore, QtGui, QtWidgets

from . import __app_full_name__, __app_id__, __app_name__, __version__
from .dialogs import CustomGameDialog, UpdateDialog
from .games import BUILTIN_GAMES, get_all_games, get_game_map
from .icons import make_icon
from .models import ConversionRequest, ConversionResult, FovType, GameProfile
from .resources import resource_path
from .storage import StorageManager
from .theme import ThemePalette, apply_theme
from .updater import ReleaseInfo, UpdateCheckWorker, resolve_update_repo
from .views.ads_fov_view import AdsFovView
from .views.convert_view import ConvertView
from .views.matrix_view import AllGamesView
from .widgets import ToastBanner


class RSCWindow(QtWidgets.QMainWindow):
    """Main desktop window with left navigation rail and live telemetry sidebar."""

    def __init__(self, app: QtWidgets.QApplication, storage: StorageManager) -> None:
        super().__init__()
        self._app = app
        self.storage = storage
        self.setWindowTitle(f"{__app_name__} — {__app_full_name__}")
        self.resize(1180, 880)
        self.setMinimumSize(880, 650)

        icon_svg = resource_path("assets/rsc.svg")
        if icon_svg.exists():
            self.setWindowIcon(QtGui.QIcon(str(icon_svg)))

        self.custom_games: list[GameProfile] = self.storage.load_custom_games()

        # Dark Gold is default; toggle switches between Dark Gold and Ivory Gold (no System mode)
        self._theme_modes = [
            ("dark", "Dark Mode", "moon"),
            ("light", "Light Mode", "sun"),
        ]
        state = self.storage.load_state()
        saved_theme = state.get("theme", "dark")
        self._theme_idx = 1 if saved_theme == "light" else 0
        self._theme: ThemePalette = apply_theme(self._app, self._theme_modes[self._theme_idx][0])
        self._update_repo: str = resolve_update_repo(state.get("update_repo"))
        self._available_release: ReleaseInfo | None = None
        self._bg_update_worker: UpdateCheckWorker | None = None

        # Root horizontal layout: Left Sidebar Rail + Right Stacked Pages
        central = QtWidgets.QWidget()
        shell = QtWidgets.QHBoxLayout(central)
        shell.setContentsMargins(0, 0, 0, 0)
        shell.setSpacing(0)

        # --- Left Navigation Rail ---
        sidebar = QtWidgets.QFrame()
        sidebar.setObjectName("sidebarRail")
        sidebar.setFixedWidth(224)
        sl = QtWidgets.QVBoxLayout(sidebar)
        sl.setContentsMargins(14, 16, 14, 14)
        sl.setSpacing(6)

        # Brand Header (RSC)
        brand_row = QtWidgets.QHBoxLayout()
        brand_row.setSpacing(10)
        brand_icon = QtWidgets.QLabel()
        if icon_svg.exists():
            brand_icon.setPixmap(QtGui.QIcon(str(icon_svg)).pixmap(34, 34))
        brand_row.addWidget(brand_icon)

        brand_text = QtWidgets.QVBoxLayout()
        brand_text.setSpacing(0)
        short_lbl = QtWidgets.QLabel(__app_name__)
        short_lbl.setStyleSheet("font-size: 19px; font-weight: 900; letter-spacing: 1.2px;")
        full_lbl = QtWidgets.QLabel("Rutial Sens Calc")
        full_lbl.setProperty("muted", True)
        full_lbl.setStyleSheet("font-size: 10.5px;")
        full_lbl.setToolTip(__app_full_name__)
        brand_text.addWidget(short_lbl)
        brand_text.addWidget(full_lbl)
        brand_row.addLayout(brand_text, 1)
        sl.addLayout(brand_row)

        sl.addSpacing(14)

        nav_kicker = QtWidgets.QLabel("WORKSPACE")
        nav_kicker.setProperty("kicker", True)
        nav_kicker.setContentsMargins(6, 0, 0, 4)
        sl.addWidget(nav_kicker)

        self._nav_group = QtWidgets.QButtonGroup(self)
        self._nav_group.setExclusive(True)
        self._nav_buttons: list[tuple[QtWidgets.QPushButton, str]] = []
        nav_specs = [
            ("  Convert", "swap", "Ctrl+1"),
            ("  All Games", "grid", "Ctrl+2"),
            ("  ADS && FOV", "crosshair", "Ctrl+3"),
        ]
        for idx, (label, icon_name, shortcut_tip) in enumerate(nav_specs):
            btn = QtWidgets.QPushButton(label)
            btn.setCheckable(True)
            btn.setProperty("role", "sideTab")
            btn.setToolTip(f"{label.strip().replace('&&', '&')} ({shortcut_tip})")
            btn.setCursor(QtCore.Qt.CursorShape.PointingHandCursor)
            self._nav_group.addButton(btn, idx)
            self._nav_buttons.append((btn, icon_name))
            sl.addWidget(btn)
            btn.clicked.connect(lambda _c, i=idx: self._switch_tab(i))
        self._nav_buttons[0][0].setChecked(True)

        sl.addStretch()

        # Live Mini Telemetry Card pinned in sidebar
        mini_card = QtWidgets.QFrame()
        mini_card.setObjectName("miniTelemetry")
        ml = QtWidgets.QVBoxLayout(mini_card)
        ml.setContentsMargins(12, 10, 12, 10)
        ml.setSpacing(3)

        mk = QtWidgets.QLabel("ACTIVE SENS")
        mk.setProperty("kicker", True)
        self.mini_cm_lbl = QtWidgets.QLabel("— cm/360°")
        self.mini_cm_lbl.setProperty("monoBig", True)
        self.mini_route_lbl = QtWidgets.QLabel("CS2 → Valorant")
        self.mini_route_lbl.setProperty("muted", True)
        self.mini_route_lbl.setWordWrap(True)
        self.mini_dpi_lbl = QtWidgets.QLabel("800 DPI")
        self.mini_dpi_lbl.setProperty("muted", True)
        ml.addWidget(mk)
        ml.addWidget(self.mini_cm_lbl)
        ml.addWidget(self.mini_route_lbl)
        ml.addWidget(self.mini_dpi_lbl)
        sl.addWidget(mini_card)

        sl.addSpacing(8)

        # Update Available / Check for Updates Button
        self.update_btn = QtWidgets.QPushButton(" Check Updates")
        self.update_btn.setProperty("updateReady", False)
        self.update_btn.setCursor(QtCore.Qt.CursorShape.PointingHandCursor)
        self.update_btn.setToolTip("Check GitHub Releases for a newer version of RSC")
        self.update_btn.clicked.connect(self._open_update_dialog)
        sl.addWidget(self.update_btn)

        # Quick Actions in Sidebar Footer
        self.add_custom_btn = QtWidgets.QPushButton(" Add Custom Game")
        self.add_custom_btn.setCursor(QtCore.Qt.CursorShape.PointingHandCursor)
        self.add_custom_btn.clicked.connect(lambda: self._open_custom_game_dialog(None))
        sl.addWidget(self.add_custom_btn)

        footer_row = QtWidgets.QHBoxLayout()
        footer_row.setSpacing(6)
        self.theme_btn = QtWidgets.QPushButton(" Dark Mode")
        self.theme_btn.setCursor(QtCore.Qt.CursorShape.PointingHandCursor)
        self.theme_btn.clicked.connect(self._cycle_theme)
        footer_row.addWidget(self.theme_btn, 1)

        ver_lbl = QtWidgets.QLabel(f"v{__version__}")
        ver_lbl.setProperty("muted", True)
        footer_row.addWidget(ver_lbl)
        sl.addLayout(footer_row)

        shell.addWidget(sidebar)

        # --- Stacked Content Area ---
        self.stack = QtWidgets.QStackedWidget()

        self.matrix_view = AllGamesView(
            get_games=self.get_all_games,
            get_theme=self.get_theme,
            on_copy=self.copy_to_clipboard,
            on_load_target=self._load_game_as_target,
        )
        self.convert_view = ConvertView(
            get_games=self.get_all_games,
            get_game_by_id=self.get_game_by_id,
            get_theme=self.get_theme,
            on_copy=self.copy_to_clipboard,
            on_conversion_updated=self._on_conversion_updated,
        )
        self.ads_fov_view = AdsFovView(
            get_theme=self.get_theme,
            on_copy=self.copy_to_clipboard,
            get_convert_snapshot=self._get_convert_snapshot,
        )

        self.stack.addWidget(self.convert_view)
        self.stack.addWidget(self.matrix_view)
        self.stack.addWidget(self.ads_fov_view)
        shell.addWidget(self.stack, 1)

        self.setCentralWidget(central)
        self.toast = ToastBanner(self)

        # Restore persisted conversion state
        self.convert_view.restore_state(state)
        self._refresh_sidebar_icons()
        self._setup_shortcuts()

        # Silent background update check shortly after launch
        QtCore.QTimer.singleShot(1500, self._check_updates_silently)

    def _setup_shortcuts(self) -> None:
        QtGui.QShortcut(QtGui.QKeySequence("Ctrl+Shift+S"), self, self.convert_view.swap_games)
        QtGui.QShortcut(QtGui.QKeySequence("Ctrl+Q"), self, self.close)
        for i in range(3):
            QtGui.QShortcut(
                QtGui.QKeySequence(f"Ctrl+{i + 1}"),
                self,
                lambda idx=i: self._switch_tab(idx),
            )

    def resizeEvent(self, event: QtGui.QResizeEvent) -> None:
        super().resizeEvent(event)
        if self.toast.isVisible():
            self.toast._reposition()

    def _switch_tab(self, index: int) -> None:
        self.stack.setCurrentIndex(index)
        self._nav_buttons[index][0].setChecked(True)
        self._refresh_sidebar_icons()

    # --- Theme ---
    def get_theme(self) -> ThemePalette:
        return self._theme

    def _cycle_theme(self) -> None:
        self._theme_idx = (self._theme_idx + 1) % len(self._theme_modes)
        mode, label, _ic = self._theme_modes[self._theme_idx]
        self._apply_current_theme(mode)
        self.show_toast(f"Switched to {label}")

    def _apply_current_theme(self, mode: str) -> None:
        self._theme = apply_theme(self._app, mode)
        self._refresh_sidebar_icons()
        self.convert_view.apply_theme_palette(self._theme)
        self.ads_fov_view.apply_theme_palette(self._theme)
        self.matrix_view.refresh()

    def _refresh_sidebar_icons(self) -> None:
        t = self._theme
        self.add_custom_btn.setIcon(make_icon("plus", t.fg, 15))
        if self._available_release is not None:
            self.update_btn.setIcon(make_icon("download", t.accent_fg, 15))
        else:
            self.update_btn.setIcon(make_icon("refresh", t.accent, 14))
        _mode, label, theme_ic = self._theme_modes[self._theme_idx]
        self.theme_btn.setIcon(make_icon(theme_ic, t.accent, 15))
        self.theme_btn.setText(f" {label}")
        self.theme_btn.setToolTip(f"{label} (click to switch)")
        for btn, icon_name in self._nav_buttons:
            color = t.accent if btn.isChecked() else t.fg_muted
            btn.setIcon(make_icon(icon_name, color, 16))

    # --- Auto-Updater ---
    def _check_updates_silently(self) -> None:
        if not self._update_repo or "/" not in self._update_repo:
            return
        self._bg_update_worker = UpdateCheckWorker(self._update_repo, self)
        self._bg_update_worker.update_found.connect(self._on_update_available)
        self._bg_update_worker.start()

    def _on_update_available(self, info: ReleaseInfo) -> None:
        self._available_release = info
        self.update_btn.setText(f" Update v{info.version}")
        self.update_btn.setProperty("updateReady", True)
        self.update_btn.setToolTip(f"RSC v{info.version} is available — click to download & install")
        self.update_btn.style().unpolish(self.update_btn)
        self.update_btn.style().polish(self.update_btn)
        self._refresh_sidebar_icons()
        self.show_toast(f"Update available: RSC v{info.version}")

    def _on_update_repo_changed(self, repo: str) -> None:
        self._update_repo = repo

    def _open_update_dialog(self) -> None:
        dlg = UpdateDialog(
            current_repo=self._update_repo,
            latest_release=self._available_release,
            on_repo_changed=self._on_update_repo_changed,
            on_update_found=self._on_update_available,
            on_restart_required=self.close,
            parent=self,
        )
        dlg.exec()

    # --- Shared Helpers ---
    def show_toast(self, message: str) -> None:
        self.toast.show_message(message)

    def copy_to_clipboard(self, text: str, toast_msg: str) -> None:
        cb = QtWidgets.QApplication.clipboard()
        if cb is not None:
            cb.setText(text)
        self.show_toast(toast_msg)

    def get_all_games(self) -> list[GameProfile]:
        return get_all_games(self.custom_games)

    def get_game_by_id(self, game_id: str) -> GameProfile:
        mapping = get_game_map(self.custom_games)
        return mapping.get(game_id, BUILTIN_GAMES[0])

    # --- View Synchronization ---
    def _on_conversion_updated(self, req: ConversionRequest, res: ConversionResult) -> None:
        self.mini_cm_lbl.setText(f"{res.target_cm_360:.1f} cm/360°")
        self.mini_route_lbl.setText(f"{req.source_game.name} → {req.target_game.name}")
        dpi_txt = (
            f"{req.source_dpi} DPI"
            if req.source_dpi == req.target_dpi
            else f"{req.source_dpi} → {req.target_dpi} DPI"
        )
        self.mini_dpi_lbl.setText(f"{dpi_txt} · {req.method.short_label}")
        self.matrix_view.update_from_conversion(req, res)

    def _get_convert_snapshot(self) -> tuple[float, FovType, float, FovType, float, float]:
        req = self.convert_view.last_request
        res = self.convert_view.last_result
        if req and res:
            return (
                req.source_fov,
                req.source_game.fov_type,
                req.target_fov,
                req.target_game.fov_type,
                res.source_cm_360,
                req.source_aspect,
            )
        return (103.0, FovType.HFOV_16_9, 51.0, FovType.HFOV_16_9, 35.0, 16.0 / 9.0)

    def _load_game_as_target(self, game: GameProfile) -> None:
        self.convert_view.target_panel.set_game(game, reset_values=True, emit=True)
        self._switch_tab(0)
        self.show_toast(f"Target set to {game.name}")

    # --- Custom Games ---
    def _open_custom_game_dialog(self, existing: GameProfile | None) -> None:
        dlg = CustomGameDialog(existing, parent=self)
        if dlg.exec() == QtWidgets.QDialog.DialogCode.Accepted and dlg.result_game:
            game = dlg.result_game
            replaced = False
            for i, g in enumerate(self.custom_games):
                if g.id == game.id:
                    self.custom_games[i] = game
                    replaced = True
                    break
            if not replaced:
                self.custom_games.append(game)
            self.storage.save_custom_games(self.custom_games)
            if self.convert_view.source_panel.game.id == game.id:
                self.convert_view.source_panel.set_game(game, reset_values=False, emit=True)
            if self.convert_view.target_panel.game.id == game.id:
                self.convert_view.target_panel.set_game(game, reset_values=False, emit=True)
            self.matrix_view.refresh()
            self.show_toast(f"{'Updated' if replaced else 'Added'} custom game '{game.name}'")

    # --- Save State on Exit ---
    def closeEvent(self, event: QtGui.QCloseEvent) -> None:
        state = self.convert_view.export_state()
        state["theme"] = self._theme_modes[self._theme_idx][0]
        state["update_repo"] = self._update_repo
        self.storage.save_state(state)
        super().closeEvent(event)


# Backwards-compatible alias
SensCalcWindow = RSCWindow


def _configure_windows_app_id() -> None:
    """Ensure Windows 11 taskbar displays RSC's own icon and identity."""
    if sys.platform == "win32":
        try:
            ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID(__app_id__)
        except Exception:
            pass


def main(argv: list[str] | None = None) -> int:
    _configure_windows_app_id()
    app = QtWidgets.QApplication(argv if argv is not None else sys.argv)
    app.setApplicationName(__app_name__)
    app.setApplicationDisplayName(__app_name__)
    app.setApplicationVersion(__version__)
    app.setDesktopFileName(__app_id__)

    storage = StorageManager()
    win = RSCWindow(app, storage)
    win.show()
    return app.exec()


if __name__ == "__main__":
    raise SystemExit(main())
