# -*- mode: python ; coding: utf-8 -*-
"""PyInstaller spec for building standalone RSC (Rutial Sensitivity Calculator)."""

import sys
from pathlib import Path

ROOT = Path(SPECPATH).resolve().parent
ENTRY = str(ROOT / "packaging" / "entry.py")
ICON_PATH = str(ROOT / "assets" / ("rsc.ico" if sys.platform == "win32" else "rsc.svg"))

a = Analysis(
    [ENTRY],
    pathex=[str(ROOT)],
    binaries=[],
    datas=[
        (str(ROOT / "assets" / "rsc.svg"), "assets"),
        (str(ROOT / "assets" / "rsc.ico"), "assets"),
    ],
    hiddenimports=[],
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    excludes=[
        "tkinter",
        "unittest",
        "_wmi",
        "PySide6.QtWebEngine",
        "PySide6.QtWebEngineCore",
        "PySide6.QtWebEngineWidgets",
        "PySide6.Qt3DCore",
        "PySide6.Qt3DRender",
        "PySide6.QtMultimedia",
        "PySide6.QtQml",
        "PySide6.QtQuick",
        "PySide6.QtSql",
        "PySide6.QtNetwork",
        "PySide6.QtOpenGL",
        "PySide6.QtOpenGLWidgets",
        "PySide6.QtPdf",
        "PySide6.QtPrintSupport",
        "PySide6.QtTest",
        "PySide6.QtDBus",
    ],
    noarchive=False,
)

# On Windows 10/11, strip OS-specific Windows Server UCRT/api-ms-win-* DLLs so
# the exe always uses the user's native System32 Universal CRT instead of a
# mismatched CI runner copy next to python312.dll.
if sys.platform == "win32":
    a.binaries = [
        entry
        for entry in a.binaries
        if not Path(entry[0]).name.lower().startswith("api-ms-win-")
        and Path(entry[0]).name.lower() != "ucrtbase.dll"
    ]

pyz = PYZ(a.pure)

exe = EXE(
    pyz,
    a.scripts,
    a.binaries,
    a.datas,
    [],
    name="RSC" if sys.platform == "win32" else "rsc",
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=False,
    console=False,
    disable_windowed_traceback=False,
    icon=ICON_PATH if Path(ICON_PATH).exists() else None,
)
