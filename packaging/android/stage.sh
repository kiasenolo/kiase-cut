#!/bin/bash
# The files of the APK's python side, copied to $1/src (default /mnt/kstore/kiasecut-android): main.py and the kiasecut
# package without its caches and tests - buildozer packs what is in that folder.
set -e
HERE="$(cd "$(dirname "$0")" && pwd)"
ROOT="$(cd "$HERE/../.." && pwd)"
BUILD="${1:-/mnt/kstore/kiasecut-android}"
if command -v magick >/dev/null 2>&1; then MAGICK=(magick); else MAGICK=(convert); fi     # (ImageMagick 7 / 6)
rm -rf "$BUILD/src"
mkdir -p "$BUILD/src"
cp "$HERE/main.py" "$BUILD/src/main.py"
cp "$ROOT/icon/app-icon/kiase-cut/app-Icon.svg" "$BUILD/src/Icon.svg"
mkdir -p "$BUILD/src/icon/app-icon/kiase-cut" && cp "$ROOT/icon/app-icon/kiase-cut/app-Icon.svg" "$BUILD/src/icon/app-icon/kiase-cut/"
mkdir -p "$BUILD/src/images" && cp "$ROOT/images/image-not-found.png" "$ROOT"/images/example-*.png "$BUILD/src/images/"
mkdir -p "$BUILD/src/images/hq" && cp "$ROOT"/images/hq/*.png "$BUILD/src/images/hq/"
# 啟動畫面 (ui/splash.py): the pictures in their small size (1886 x 752: the splash at 2x, the tablet's scale) and its font
mkdir -p "$BUILD/src/images/boot-up" && cp "$ROOT"/images/boot-up/small/*.png "$BUILD/src/images/boot-up/"
mkdir -p "$BUILD/src/kiasecut/look/fonts" && cp "$ROOT/kiasecut/look/fonts/HackNerdFont-Regular.ttf" "$ROOT/kiasecut/look/fonts/KiaseSymbols.ttf" "$BUILD/src/kiasecut/look/fonts/"
rsvg-convert -w 512 -h 512 "$ROOT/icon/app-icon/kiase-cut/app-Icon.svg" -o "$BUILD/src/Icon.png"
# Adaptive icon: 108 dp layers at xxxhdpi (432 px); the logo is scaled so its outer radius (240 of 512) fills 4/5 of the 66 dp safe circle
rsvg-convert -w 225 "$ROOT/icon/app-icon/kiase-cut/app-Icon.svg" -b none | "${MAGICK[@]}" png:- -background none -gravity center -extent 432x432 "$BUILD/src/Icon-fg.png"
rsvg-convert -w 432 -h 432 "$ROOT/icon/app-icon/kiase-cut/android-app-Icon-bg.svg" -o "$BUILD/src/Icon-bg.png"
# p4a's qt bootstrap has no mipmap-anydpi-v26 folder for the adaptive icon's xml: an (empty) added resource makes it
mkdir -p "$BUILD/res-anydpi"
(cd "$ROOT" && find kiasecut -type f \( -name '*.py' -o -name '*.glsl' -o -name '*.svg' -o -name '*.svgz' -o -name '*.md' \) -not -path '*/__pycache__/*' |
    tar -cf - -T -) | tar -xf - -C "$BUILD/src"
echo "staged $(find "$BUILD/src" -type f | wc -l) files in $BUILD/src"
