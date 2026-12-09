#!/bin/bash
# Shim for buildozer 1.6.0, which hard-codes the legacy <sdk>/tools/bin/sdkmanager path.
# The SDK here uses cmdline-tools/ and its components were installed by hand and checksummed,
# so: "--list" reports what is really on disk, installs/updates are no-ops (nothing is faked).
sdk=""
for a in "$@"; do case "$a" in --sdk_root=*) sdk="${a#--sdk_root=}";; esac; done
[ -z "$sdk" ] && sdk="$(cd "$(dirname "$0")/../.." && pwd)"
for a in "$@"; do
  if [ "$a" = "--list" ]; then
    echo "Installed packages:"
    for d in "$sdk"/build-tools/*/; do v="$(basename "$d")"; [ -f "$d/source.properties" ] && echo "  build-tools;$v | $v | Android SDK Build-Tools $v | build-tools/$v"; done
    for d in "$sdk"/platforms/android-*/; do v="$(basename "$d")"; echo "  platforms;$v | installed | Android SDK Platform | platforms/$v"; done
    exit 0
  fi
done
echo "sdkmanager shim: components are preinstalled, nothing to do for: $*" >&2
exit 0
