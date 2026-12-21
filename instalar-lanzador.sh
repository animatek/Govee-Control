#!/bin/sh
# Instala el lanzador de Govee Control en el menú de aplicaciones (y en el
# escritorio, si existe la carpeta). Se puede volver a ejecutar sin problema;
# si mueves el repo de sitio, vuelve a ejecutarlo.
#
#   ./instalar-lanzador.sh        lanzador en el menú y el escritorio

set -e
REPO="$(dirname "$(readlink -f "$0")")"
DATA="${XDG_DATA_HOME:-$HOME/.local/share}"
ICON_DIR="$DATA/icons/hicolor/scalable/apps"
APPS="$DATA/applications"
mkdir -p "$ICON_DIR" "$APPS"
cp "$REPO/govcontrol/icon.svg" "$ICON_DIR/govee-control.svg"
cat > "$APPS/govee-control.desktop" <<DESKTOP
[Desktop Entry]
Type=Application
Name=Govee
GenericName=Panel de las luces Govee
Comment=Encender, brillo, color, blancos y escenas de las luces Govee
Exec="$REPO/govee-control"
Icon=govee-control
Terminal=false
Categories=Utility;
Keywords=govee;luces;luz;led;rgb;dreamview;
StartupWMClass=govee-control
DESKTOP
chmod +x "$APPS/govee-control.desktop"
command -v update-desktop-database >/dev/null && update-desktop-database -q "$APPS" || true
command -v gtk-update-icon-cache >/dev/null && gtk-update-icon-cache -q -t "$DATA/icons/hicolor" 2>/dev/null || true

DESK="$(xdg-user-dir DESKTOP 2>/dev/null || echo "$HOME/Desktop")"
if [ -d "$DESK" ] && [ "$DESK" != "$HOME" ]; then
    cp "$APPS/govee-control.desktop" "$DESK/govee-control.desktop"
    chmod +x "$DESK/govee-control.desktop"
    # KDE y GNOME piden marcarlo como de confianza para lanzarlo sin preguntar
    command -v gio >/dev/null && gio set "$DESK/govee-control.desktop" metadata::trusted true 2>/dev/null || true
    echo "Lanzador en el menú y en $DESK"
else
    echo "Lanzador en el menú de aplicaciones"
fi

