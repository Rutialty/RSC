"""Cross-platform config persistence (Windows %APPDATA%\\RSC, Linux ~/.config/rsc, macOS)."""

from __future__ import annotations

import json
import os
import sys
from pathlib import Path
from typing import Any

from .models import GameProfile, SavedProfile


def get_config_dir() -> Path:
    """Return the platform-appropriate user configuration directory for RSC."""
    if sys.platform == "win32":
        appdata = os.environ.get("APPDATA")
        base = Path(appdata) if appdata else Path.home() / "AppData" / "Roaming"
        cfg_dir = base / "RSC"
    elif sys.platform == "darwin":
        cfg_dir = Path.home() / "Library" / "Application Support" / "RSC"
    else:
        xdg = os.environ.get("XDG_CONFIG_HOME")
        base = Path(xdg) if xdg else Path.home() / ".config"
        cfg_dir = base / "rsc"

    cfg_dir.mkdir(parents=True, exist_ok=True)
    return cfg_dir


class StorageManager:
    """Handles reading/writing user state, custom games, and saved profiles."""

    def __init__(self, config_dir: Path | None = None) -> None:
        self.config_dir = config_dir if config_dir is not None else get_config_dir()
        self.config_dir.mkdir(parents=True, exist_ok=True)
        self.state_path = self.config_dir / "state.json"
        self.profiles_path = self.config_dir / "profiles.json"
        self.custom_games_path = self.config_dir / "custom_games.json"

    def _read_json(self, path: Path, default: Any) -> Any:
        if not path.exists():
            return default
        try:
            with path.open("r", encoding="utf-8") as fh:
                return json.load(fh)
        except (OSError, json.JSONDecodeError):
            return default

    def _write_json(self, path: Path, payload: Any) -> None:
        tmp = path.with_suffix(".tmp")
        with tmp.open("w", encoding="utf-8") as fh:
            json.dump(payload, fh, indent=2)
        tmp.replace(path)

    # --- App State ---
    def load_state(self) -> dict[str, Any]:
        return self._read_json(self.state_path, {})

    def save_state(self, state: dict[str, Any]) -> None:
        self._write_json(self.state_path, state)

    # --- Saved Profiles ---
    def load_profiles(self) -> list[SavedProfile]:
        raw = self._read_json(self.profiles_path, [])
        profiles: list[SavedProfile] = []
        if isinstance(raw, list):
            for item in raw:
                try:
                    profiles.append(SavedProfile.from_dict(item))
                except (KeyError, TypeError, ValueError):
                    continue
        return profiles

    def save_profiles(self, profiles: list[SavedProfile]) -> None:
        self._write_json(self.profiles_path, [p.to_dict() for p in profiles])

    # --- Custom Games ---
    def load_custom_games(self) -> list[GameProfile]:
        raw = self._read_json(self.custom_games_path, [])
        games: list[GameProfile] = []
        if isinstance(raw, list):
            for item in raw:
                try:
                    g = GameProfile.from_dict(item)
                    g.is_custom = True
                    games.append(g)
                except (KeyError, TypeError, ValueError):
                    continue
        return games

    def save_custom_games(self, games: list[GameProfile]) -> None:
        self._write_json(self.custom_games_path, [g.to_dict() for g in games])
