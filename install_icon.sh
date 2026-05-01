#!/usr/bin/env bash
# One-time setup: installs a .desktop entry so Piano Coach shows
# its icon in the GNOME taskbar / dock on Wayland.
set -e

PROJ="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
ICON="$PROJ/assets/piano_icon.png"
EXEC="$PROJ/.venv/bin/python $PROJ/main.py"
DEST="$HOME/.local/share/applications/pianocoach.desktop"

mkdir -p "$HOME/.local/share/applications"

cat > "$DEST" << EOF
[Desktop Entry]
Name=Piano Coach
Exec=$EXEC
Icon=$ICON
Type=Application
Categories=Game;Music;Education;
StartupWMClass=python3
EOF

update-desktop-database "$HOME/.local/share/applications" 2>/dev/null || true
echo "Installed: $DEST"
echo "The Piano Coach icon will appear next time you launch from the app menu or dock."
