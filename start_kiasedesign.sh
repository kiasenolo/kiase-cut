#!/usr/bin/env bash
# Start KiaseDesign on Linux: the same set-up as KiaseCut's (start_kiasecut.sh: .venv, the packages), then KiaseDesign.
#   ./start_kiasedesign.sh [file.kdesign ...]
KIASE_START=kiasedesign exec "$(dirname "$(readlink -f "$0")")/start_kiasecut.sh" "$@"
