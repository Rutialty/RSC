"""Background GitHub Releases update checker & OS-aware self-updater for RSC."""

from __future__ import annotations

import json
import os
import platform
import re
import struct
import subprocess
import sys
import tempfile
import urllib.error
import urllib.request
from dataclasses import dataclass
from pathlib import Path
from typing import Optional

from PySide6 import QtCore

from . import __app_name__, __update_repo__, __version__


@dataclass(frozen=True)
class PlatformInfo:
    """Detected host operating system and expected release asset."""

    os_key: str           # "windows", "linux", "macos", or "unknown"
    os_label: str         # Human-readable label, e.g. "Windows (x64)"
    expected_asset: Optional[str]


@dataclass(frozen=True)
class ReleaseInfo:
    """Metadata describing the latest published RSC release for this OS."""

    version: str
    tag_name: str
    release_url: str
    notes: str
    platform_info: PlatformInfo
    download_url: Optional[str] = None
    asset_name: Optional[str] = None
    asset_size: int = 0


def _detect_arch() -> str:
    """Detect CPU arch without invoking Windows WMI/COM (_wmi.pyd)."""
    if sys.platform == "win32":
        raw = (
            os.environ.get("PROCESSOR_ARCHITEW6432")
            or os.environ.get("PROCESSOR_ARCHITECTURE")
            or ""
        ).lower()
    else:
        raw = (platform.machine() or "").lower()

    if raw in ("amd64", "x86_64"):
        return "x64"
    if raw in ("arm64", "aarch64"):
        return "arm64"
    if raw:
        return raw
    return "x64" if struct.calcsize("P") == 8 else "x86"


def detect_platform() -> PlatformInfo:
    """Detect the current OS and architecture so RSC downloads the right binary."""
    arch = _detect_arch()

    if sys.platform == "win32":
        return PlatformInfo(
            os_key="windows",
            os_label=f"Windows ({arch})",
            expected_asset="RSC.exe",
        )
    if sys.platform.startswith("linux"):
        return PlatformInfo(
            os_key="linux",
            os_label=f"Linux ({arch})",
            expected_asset="rsc",
        )
    if sys.platform == "darwin":
        return PlatformInfo(
            os_key="macos",
            os_label=f"macOS ({arch})",
            expected_asset=None,
        )
    return PlatformInfo(
        os_key="unknown",
        os_label=f"{sys.platform} ({arch})",
        expected_asset=None,
    )


def parse_version(raw: str) -> tuple[int, ...]:
    """Parse a version tag like 'v1.2.3' into an integer tuple."""
    cleaned = raw.strip().lstrip("vV")
    nums = [int(n) for n in re.findall(r"\d+", cleaned.split("-")[0])]
    return tuple(nums) if nums else (0,)


def is_newer_version(latest: str, current: str = __version__) -> bool:
    """Return True when latest semantic version is strictly greater than current."""
    a = parse_version(latest)
    b = parse_version(current)
    max_len = max(len(a), len(b))
    a_pad = a + (0,) * (max_len - len(a))
    b_pad = b + (0,) * (max_len - len(b))
    return a_pad > b_pad


def pick_platform_asset(
    assets: list[dict], os_key: Optional[str] = None
) -> tuple[Optional[str], Optional[str], int]:
    """Select the exact binary matching the user's operating system."""
    target_os = os_key if os_key is not None else detect_platform().os_key

    for asset in assets:
        name = str(asset.get("name", ""))
        low = name.lower()
        url = asset.get("browser_download_url")
        size = int(asset.get("size", 0) or 0)
        if not url:
            continue

        if target_os == "windows" and low.endswith(".exe"):
            return str(url), name, size
        if target_os == "linux" and not low.endswith(".exe") and low in (
            "rsc",
            "rsc-linux",
            "rsc-linux-x64",
        ):
            return str(url), name, size
        if target_os == "macos" and (low.endswith(".dmg") or "macos" in low):
            return str(url), name, size

    return None, None, 0


def fetch_latest_release(timeout: float = 6.0) -> ReleaseInfo:
    """Query the official Rutialty/RSC GitHub Releases API for the latest release."""
    plat = detect_platform()
    api_url = f"https://api.github.com/repos/{__update_repo__}/releases/latest"
    req = urllib.request.Request(
        api_url,
        headers={
            "Accept": "application/vnd.github+json",
            "User-Agent": f"{__app_name__}/{__version__}",
        },
    )
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        data = json.loads(resp.read().decode("utf-8"))

    tag = str(data.get("tag_name") or data.get("name") or "").strip()
    version = tag.lstrip("vV") or "0.0.0"
    release_url = str(
        data.get("html_url") or f"https://github.com/{__update_repo__}/releases/latest"
    )
    notes = str(data.get("body") or "").strip() or "No release notes provided."
    assets = data.get("assets") or []
    dl_url, asset_name, asset_size = pick_platform_asset(
        assets if isinstance(assets, list) else [],
        os_key=plat.os_key,
    )

    return ReleaseInfo(
        version=version,
        tag_name=tag or f"v{version}",
        release_url=release_url,
        notes=notes,
        platform_info=plat,
        download_url=dl_url,
        asset_name=asset_name,
        asset_size=asset_size,
    )


def can_self_replace() -> bool:
    """Return True when running as a frozen PyInstaller executable."""
    return bool(getattr(sys, "frozen", False))


def clean_subprocess_env() -> dict[str, str]:
    """Return a copy of os.environ stripped of PyInstaller onefile variables.

    Prevents a relaunched PyInstaller --onefile executable from trying to load
    python312.dll out of the exiting process's deleted _MEIxxxxx temp folder.
    """
    meipass = getattr(sys, "_MEIPASS", None)
    clean: dict[str, str] = {}
    for key, val in os.environ.items():
        upper = key.upper()
        if (
            upper.startswith("_PYI_")
            or upper.startswith("_MEIPASS")
            or upper in ("PYTHONHOME", "PYTHONPATH", "TCL_LIBRARY", "TK_LIBRARY")
        ):
            continue
        if upper == "PATH" and meipass:
            meipass_norm = os.path.normcase(os.path.normpath(str(meipass)))
            parts = [
                p
                for p in val.split(os.pathsep)
                if p and os.path.normcase(os.path.normpath(p)) != meipass_norm
            ]
            clean[key] = os.pathsep.join(parts)
        else:
            clean[key] = val
    return clean


def apply_downloaded_update(downloaded_file: Path) -> bool:
    """Replace the running frozen executable with `downloaded_file` and relaunch."""
    if not can_self_replace():
        return False

    current_exe = Path(sys.executable).resolve()
    env = clean_subprocess_env()

    if sys.platform == "win32":
        pid = os.getpid()
        ppid = os.getppid()
        bat_path = Path(tempfile.gettempdir()) / f"rsc_update_{pid}.bat"
        # Wait until both Python child (pid) and PyInstaller bootloader parent (ppid)
        # have exited and deleted _MEI*, using ping (works without console stdin).
        bat_content = (
            "@echo off\r\n"
            "setlocal\r\n"
            'set "_MEIPASS2="\r\n'
            'set "_PYI_APPLICATION_HOME_DIR="\r\n'
            'set "_PYI_ARCHIVE_FILE="\r\n'
            'set "_PYI_PARENT_PROCESS_LEVEL="\r\n'
            'set "_PYI_SPLASH_IPC="\r\n'
            "set /a TRIES=0\r\n"
            ":WAIT_PROCS\r\n"
            "set /a TRIES+=1\r\n"
            "if %TRIES% GTR 30 goto DO_MOVE\r\n"
            f'tasklist /FI "PID eq {pid}" 2>nul | find "{pid}" >nul && (ping -n 2 127.0.0.1 >nul & goto WAIT_PROCS)\r\n'
            f'tasklist /FI "PID eq {ppid}" 2>nul | find "{ppid}" >nul && (ping -n 2 127.0.0.1 >nul & goto WAIT_PROCS)\r\n'
            "ping -n 2 127.0.0.1 >nul\r\n"
            ":DO_MOVE\r\n"
            "set /a MTRIES=0\r\n"
            ":MOVE_RETRY\r\n"
            "set /a MTRIES+=1\r\n"
            f'move /Y "{downloaded_file}" "{current_exe}" >nul 2>&1\r\n'
            "if errorlevel 1 (\r\n"
            "  if %MTRIES% LSS 15 (ping -n 2 127.0.0.1 >nul & goto MOVE_RETRY)\r\n"
            ")\r\n"
            f'explorer.exe "{current_exe}"\r\n'
            'del "%~f0" >nul 2>&1\r\n'
        )
        bat_path.write_text(bat_content, encoding="utf-8")
        flags = (
            getattr(subprocess, "CREATE_NO_WINDOW", 0)
            | getattr(subprocess, "DETACHED_PROCESS", 0)
            | getattr(subprocess, "CREATE_NEW_PROCESS_GROUP", 0)
        )
        subprocess.Popen(
            ["cmd.exe", "/c", str(bat_path)],
            env=env,
            stdin=subprocess.DEVNULL,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            creationflags=flags,
            close_fds=True,
        )
        return True

    os.chmod(downloaded_file, 0o755)
    os.replace(downloaded_file, current_exe)
    subprocess.Popen(
        [str(current_exe)],
        env=env,
        stdin=subprocess.DEVNULL,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
        start_new_session=True,
        close_fds=True,
    )
    return True


class UpdateCheckWorker(QtCore.QThread):
    """Non-blocking thread that checks for a newer RSC release."""

    update_found = QtCore.Signal(object)   # ReleaseInfo
    up_to_date = QtCore.Signal(object)     # ReleaseInfo
    check_failed = QtCore.Signal(str)      # error message

    def __init__(self, parent: QtCore.QObject | None = None) -> None:
        super().__init__(parent)

    def run(self) -> None:
        try:
            info = fetch_latest_release()
        except urllib.error.HTTPError as exc:
            if exc.code == 404:
                self.check_failed.emit("No published update was found yet.")
            else:
                self.check_failed.emit(f"Could not reach update server (HTTP {exc.code}).")
            return
        except Exception as exc:
            self.check_failed.emit(f"Could not check for updates: {exc}")
            return

        if is_newer_version(info.version, __version__):
            self.update_found.emit(info)
        else:
            self.up_to_date.emit(info)


class UpdateDownloadWorker(QtCore.QThread):
    """Streams the OS-matched release binary to disk with live progress."""

    progress = QtCore.Signal(int)          # 0..100
    completed = QtCore.Signal(str)         # local file path
    failed = QtCore.Signal(str)            # error message

    def __init__(
        self,
        download_url: str,
        dest_path: Path,
        expected_size: int = 0,
        parent: QtCore.QObject | None = None,
    ) -> None:
        super().__init__(parent)
        self._url = download_url
        self._dest = dest_path
        self._expected_size = expected_size

    def run(self) -> None:
        try:
            req = urllib.request.Request(
                self._url,
                headers={"User-Agent": f"{__app_name__}/{__version__}"},
            )
            with urllib.request.urlopen(req, timeout=30.0) as resp:
                total = int(resp.headers.get("Content-Length") or self._expected_size or 0)
                downloaded = 0
                self._dest.parent.mkdir(parents=True, exist_ok=True)
                with self._dest.open("wb") as out:
                    while True:
                        chunk = resp.read(65536)
                        if not chunk:
                            break
                        out.write(chunk)
                        downloaded += len(chunk)
                        if total > 0:
                            pct = min(100, int(downloaded * 100 / total))
                            self.progress.emit(pct)
            self.progress.emit(100)
            self.completed.emit(str(self._dest))
        except Exception as exc:
            try:
                if self._dest.exists():
                    self._dest.unlink()
            except OSError:
                pass
            self.failed.emit(f"Download failed: {exc}")
