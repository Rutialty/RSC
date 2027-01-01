# Build standalone RSC.exe on Windows 10/11
# Usage (PowerShell):  .\build-windows.ps1
$ErrorActionPreference = "Stop"

$Root = Split-Path -Parent $MyInvocation.MyCommand.Path
Set-Location $Root

if (-not (Test-Path ".venv-win")) {
    Write-Host "Creating Windows virtual environment..." -ForegroundColor Cyan
    py -3 -m venv .venv-win
}

Write-Host "Installing PySide6-Essentials and PyInstaller..." -ForegroundColor Cyan
.\.venv-win\Scripts\python.exe -m pip install --upgrade pip
.\.venv-win\Scripts\python.exe -m pip install -r requirements.txt pyinstaller

Write-Host "Running unit tests..." -ForegroundColor Cyan
.\.venv-win\Scripts\python.exe -m unittest discover -s tests -v

Write-Host "Building dist\RSC.exe..." -ForegroundColor Cyan
.\.venv-win\Scripts\pyinstaller.exe --noconfirm --clean packaging\rsc.spec

Write-Host ""
Write-Host "Build complete! Executable: $Root\dist\RSC.exe" -ForegroundColor Green
