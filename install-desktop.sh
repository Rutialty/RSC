#!/usr/bin/env bash
set -euo pipefail

PROJECT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
APP_ID="io.github.rutial.RSC"

BIN_DIR="${HOME}/.local/bin"
APPS_DIR="${HOME}/.local/share/applications"
ICONS_DIR="${HOME}/.local/share/icons/hicolor/scalable/apps"

mkdir -p "${BIN_DIR}" "${APPS_DIR}" "${ICONS_DIR}"

chmod +x "${PROJECT_DIR}/rsc"
ln -sf "${PROJECT_DIR}/rsc" "${BIN_DIR}/rsc"
cp "${PROJECT_DIR}/assets/rsc.svg" "${ICONS_DIR}/${APP_ID}.svg"

sed "s|@EXEC_PATH@|${PROJECT_DIR}/rsc|g" \
    "${PROJECT_DIR}/assets/rsc.desktop.in" \
    > "${APPS_DIR}/${APP_ID}.desktop"

if command -v update-desktop-database >/dev/null 2>&1; then
    update-desktop-database "${APPS_DIR}" || true
fi
if command -v gtk4-update-icon-cache >/dev/null 2>&1; then
    gtk4-update-icon-cache -f -t "${HOME}/.local/share/icons/hicolor" || true
fi

echo "Installed RSC (Rutial Sensitivity Calculator)!"
echo "  CLI command : ${BIN_DIR}/rsc"
echo "  Desktop file: ${APPS_DIR}/${APP_ID}.desktop"
echo "  Icon        : ${ICONS_DIR}/${APP_ID}.svg"
