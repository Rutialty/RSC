# RSC — Rutial Sensitivity Calculator

A cross-platform desktop FPS sensitivity & FOV calculator for **Linux** and **Windows 10/11**, built with **Python 3** and **Qt6 (`PySide6-Essentials`)**.

## Features

- **Side-by-Side Game Converter (`Convert`)**: 70+ built-in verified PC games spanning **2010–2026** (CS2, CS:GO, Valorant, Apex Legends, Overwatch 2, Call of Duty BO1–BO7/Warzone, Battlefield 3–2042, Rainbow Six Siege, Fortnite, Marvel Rivals, The Finals, Deadlock, Delta Force, Arena Breakout: Infinite, Gray Zone Warfare, FragPunk, Splitgate 1/2, ARC Raiders, Helldivers 2, Borderlands 2–4, DOOM 2016/Eternal, Warframe, Cyberpunk 2077, Escape from Tarkov/Arena, Hunt: Showdown 1896, PUBG FPP, Rust, Minecraft Java, Roblox, KovaaK's, Aimlabs, Aimbeast, and more).
- **DPI & FOV Options**: Linked or independent DPI with quick chips (`400`–`3200`), Aspect Ratio presets + Custom `W × H`, one-click **Match Target FOV**, `m_yaw` / R6 `MultiplierUnit`, and 4 conversion methods (`360° Distance`, `Focal Length / 0% MD`, `MDH %`, `MDV %`).
- **All Games Matrix (`All Games`)**: Convert your setup—or a direct target `cm/360°` + DPI—across every game at once.
- **ADS & FOV (`ADS & FOV`)**: Live dual-FOV cone diagram, cross-format FOV converter, optic presets, quick zoom chips, and relative ADS multipliers.
- **Custom Games & Updates**: Add custom games directly from the sidebar (including a *"Derive Yaw from measured cm/360°"* helper) and check/install new releases via the **Check Updates / Update Available** button.
  - Linux config: `~/.config/rsc/`
  - Windows config: `%APPDATA%\RSC\`

## Running

- **Linux:** `./rsc` (or run `./install-desktop.sh` to add **RSC** to KDE/GNOME launcher)
- **Windows:** Double-click **`dist\RSC.exe`** (standalone, no Python needed), or run `.\RSC.bat` from source.

## Building Standalone `RSC.exe`

- On Windows: `.\build-windows.ps1`
- Via GitHub Actions: push to GitHub using [`.github/workflows/build.yml`](.github/workflows/build.yml)
