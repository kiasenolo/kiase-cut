#!/usr/bin/env bash
# Start KiaseCut on Linux. The first run installs the Python packages into .venv beside
# this file (system Pythons refuse a plain pip install). Arguments go on to the program:
#   ./start_kiasecut.sh [project.kiasecut.json | draft_content.dec.json]
cd "$(dirname "$(readlink -f "$0")")" || exit 1

PY=""
for c in python3.13 python3.12 python3.11 python3; do
    if command -v "$c" >/dev/null 2>&1 && "$c" -c 'import sys; sys.exit(sys.version_info < (3, 11))'; then
        PY="$c"
        break
    fi
done
if [ -z "$PY" ]; then
    echo "Python 3.11+ not found. Install it, e.g.: sudo apt install python3 python3-venv"
    exit 1
fi

if [ ! -x .venv/bin/python ]; then
    echo "Setting up .venv (first run only)..."
    if ! "$PY" -m venv .venv; then
        echo "Could not make a virtual environment. Install venv, e.g.: sudo apt install python3-venv"
        rm -rf .venv
        exit 1
    fi
fi
if ! .venv/bin/python -c "import PySide6, numpy, PIL, moderngl, pyclipper" 2>/dev/null; then
    .venv/bin/python -m pip install --upgrade pip
    .venv/bin/python -m pip install PySide6 numpy Pillow moderngl pyclipper || exit 1
fi

# ffmpeg and MLT 7 are needed for export and video previews: install what is missing (asks first)
need=""
command -v ffmpeg >/dev/null 2>&1 || need="$need ffmpeg"
if [ -z "$KIASECUT_MLT" ] && ! ldconfig -p 2>/dev/null | grep -q "libmlt-7"; then need="$need mlt"; fi
if [ -n "$need" ]; then
    echo "Missing:$need"
    SUDO=""; [ "$(id -u)" -ne 0 ] && command -v sudo >/dev/null 2>&1 && SUDO="sudo"
    if command -v apt-get >/dev/null 2>&1; then
        INST="$SUDO apt-get install -y"; PKG_FFMPEG="ffmpeg"; PKG_MLT="melt"
    elif command -v pacman >/dev/null 2>&1; then
        INST="$SUDO pacman -S --needed --noconfirm"; PKG_FFMPEG="ffmpeg"; PKG_MLT="mlt"
    elif command -v dnf >/dev/null 2>&1; then
        INST="$SUDO dnf install -y"; PKG_FFMPEG="ffmpeg-free"; PKG_MLT="mlt"
    elif command -v zypper >/dev/null 2>&1; then
        INST="$SUDO zypper install -y"; PKG_FFMPEG="ffmpeg"; PKG_MLT="libmlt-7"
    else
        INST=""
    fi
    pkgs=""
    case "$need" in *ffmpeg*) pkgs="$pkgs $PKG_FFMPEG";; esac
    case "$need" in *mlt*) pkgs="$pkgs $PKG_MLT";; esac
    if [ -n "$INST" ]; then
        printf 'Install%s now? [Y/n] ' "$pkgs"
        read -r ans
        case "$ans" in
            n|N) echo "Skipped: export and video previews will not work without them." ;;
            *) $INST $pkgs || echo "Warning: install failed; export and video previews need ffmpeg and MLT 7 (or set KIASECUT_MLT)" ;;
        esac
    else
        echo "Warning: please install$need yourself (or set KIASECUT_MLT)"
    fi
fi

# Wayland taskbars show the icon of the desktop entry named like the program (kiasecut),
# not the window's own: (re)write it to point at this folder, which may have moved
APPS="${XDG_DATA_HOME:-$HOME/.local/share}/applications"
ENTRY="[Desktop Entry]
Type=Application
Name=KiaseCut
Comment=Video editor
Exec=\"$PWD/start_kiasecut.sh\" %f
Icon=$PWD/images/app-Icon.svg
Terminal=false
Categories=AudioVideo;Video;AudioVideoEditing;
StartupWMClass=kiasecut"
if [ "$(cat "$APPS/kiasecut.desktop" 2>/dev/null)" != "$ENTRY" ]; then
    mkdir -p "$APPS" && printf '%s\n' "$ENTRY" > "$APPS/kiasecut.desktop"
fi

# development: an icon exported into icon/ (Lunacy) is copied to where the program reads it (tools/sync_icons.py)
[ -f tools/sync_icons.py ] && .venv/bin/python tools/sync_icons.py

exec .venv/bin/python -m kiasecut "$@"
