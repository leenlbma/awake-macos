#!/bin/bash
# Build the downloadable app and CLI together from the same source.
set -eu
root=$(cd "$(dirname "$0")/.." && pwd -P)
out=${1:-"$root/dist/awake-macos.zip"}
mkdir -p "$(dirname "$out")"
out="$(cd "$(dirname "$out")" && pwd -P)/$(basename "$out")"
stage=$(mktemp -d "${TMPDIR:-/tmp}/awake-release.XXXXXX")
trap 'rm -rf "$stage"' EXIT
pkg="$stage/awake"
app="$pkg/Awake.app"
mkdir -p "$app/Contents/MacOS" "$app/Contents/Resources" "$pkg/macos"
cd "$root"
cp -X awake Awake.command install.sh uninstall.sh LICENSE README.md TESTING.md CONTRIBUTING.md "$pkg/"
cp -X macos/awake-icon.png "$pkg/macos/"
cp -X macos/Info.plist "$app/Contents/"
cp -X macos/launcher "$app/Contents/MacOS/Awake"
cp -X macos/Awake.icns "$app/Contents/Resources/"
cp -X awake "$app/Contents/Resources/Awake.command"
chmod 755 "$app/Contents/MacOS/Awake" "$app/Contents/Resources/Awake.command"
# Use the full-resolution icon for Finder's custom artwork as well.
osascript -l JavaScript macos/set-icon.js "$app" "$app/Contents/Resources/Awake.icns"
/usr/bin/ditto -c -k --keepParent --sequesterRsrc "$pkg" "$stage/awake-macos.zip"
mv "$stage/awake-macos.zip" "$out"
