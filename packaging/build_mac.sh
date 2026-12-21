#!/usr/bin/env bash
# Builds dist/Startup Finder.app and the files people download:
#   dist/StartupFinder-mac-<arch>.dmg  and  dist/StartupFinder-mac-<arch>.zip
# Run on a Mac from the repo root, after:
#   python3.14 -m venv .venv && .venv/bin/pip install -r requirements.txt -r requirements-build.txt -c requirements-lock.txt pillow
set -euo pipefail
cd "$(dirname "$0")/.."

python=".venv/bin/python"
[ -x "$python" ] || python="python3"
arch="$(uname -m)"  # arm64 (Apple chip) or x86_64 (Intel)

echo "Running tests..."
"$python" -m pytest app/tests -q

echo "Building the app with PyInstaller..."
"$python" -m PyInstaller --noconfirm --clean --distpath dist --workpath build packaging/startup_finder.spec

app="dist/Startup Finder.app"
[ -d "$app" ] || { echo "PyInstaller made no app bundle"; exit 1; }
find "$app" -type d -name driver -path "*playwright*" | grep -q . || { echo "The Playwright driver is missing from the build."; exit 1; }

# Not signed with an Apple Developer ID: give it an ad-hoc signature so Apple chips will run it.
codesign --force --deep --sign - "$app"

rm -f "dist/StartupFinder-mac-$arch.zip" "dist/StartupFinder-mac-$arch.dmg"
ditto -c -k --keepParent "$app" "dist/StartupFinder-mac-$arch.zip"

stage="$(mktemp -d)"
cp -R "$app" "$stage/"
ln -s /Applications "$stage/Applications"
hdiutil create -volname "Startup Finder" -srcfolder "$stage" -ov -format UDZO "dist/StartupFinder-mac-$arch.dmg"
rm -r "$stage"

echo "Done: dist/StartupFinder-mac-$arch.dmg"
