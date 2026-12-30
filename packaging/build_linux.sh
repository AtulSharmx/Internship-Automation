#!/usr/bin/env bash
# Builds dist/StartupFinder/ and the two files people download:
#   dist/StartupFinder-<arch>.AppImage  and  dist/startup-finder_<version>_amd64.deb
# One PyInstaller --onedir bundle is packaged both ways.
# Run on Ubuntu 24.04 from the repo root, after:
#   sudo apt install gir1.2-gtk-3.0 gir1.2-webkit2-4.1 libgirepository-2.0-dev \
#                    libcairo2-dev pkg-config zstd desktop-file-utils
#   python3 -m venv .venv && .venv/bin/pip install -r requirements.txt -r requirements-build.txt -c requirements-lock.txt pillow
#   sudo gem install fpm --no-document   # for the .deb (needs Ruby)
#   appimagetool on PATH                 # for the AppImage; see .github/workflows/linux.yml
set -euo pipefail
cd "$(dirname "$0")/.."

python=".venv/bin/python"
[ -x "$python" ] || python="python3"
arch="$(uname -m)" # x86_64
case "$arch" in
    x86_64) deb_arch="amd64" ;;
    aarch64) deb_arch="arm64" ;;
    *) deb_arch="$arch" ;;
esac

# Tools we cannot build without: name how to get them, then stop.
if ! command -v appimagetool >/dev/null 2>&1; then
    echo "appimagetool not found (it turns the app folder into an AppImage)." >&2
    echo "  get it: https://github.com/AppImage/appimagetool/releases  (chmod +x, put on PATH)" >&2
    exit 1
fi
if ! command -v fpm >/dev/null 2>&1; then
    echo "fpm not found (it turns the app folder into a .deb)." >&2
    echo "  install it: sudo gem install fpm --no-document   (needs Ruby)" >&2
    exit 1
fi

version="$("$python" -c 'from app import __version__; print(__version__)')"

echo "Running tests..."
"$python" -m pytest app/tests -q

# Firefox is the default engine on Linux and ships inside the app. Install it
# into the playwright package itself (PLAYWRIGHT_BROWSERS_PATH=0) so PyInstaller
# finds it under site-packages and packs it into the bundle. Its system
# libraries come from `install-deps`, which needs apt and elevates itself with
# sudo: run it on Ubuntu (dev machine and CI), skip it elsewhere - the .deb
# declares those libraries as dependencies instead.
echo "Bundling Playwright's Firefox..."
PLAYWRIGHT_BROWSERS_PATH=0 "$python" -m playwright install firefox
if command -v apt-get >/dev/null 2>&1; then
    PLAYWRIGHT_BROWSERS_PATH=0 "$python" -m playwright install-deps firefox \
        || echo "warning: 'playwright install-deps firefox' failed; Firefox may be missing system libraries on this machine" >&2
else
    echo "no apt on this system; skipping 'playwright install-deps firefox' (the .deb declares the libraries)"
fi

echo "Building the app with PyInstaller..."
"$python" -m PyInstaller --noconfirm --clean --distpath dist --workpath build packaging/startup_finder.spec

bundle="dist/StartupFinder"
[ -x "$bundle/StartupFinder" ] || { echo "PyInstaller made no app folder"; exit 1; }
find "$bundle" -type d -name driver -path "*playwright*" | grep -q . || { echo "The Playwright driver is missing from the build."; exit 1; }
# The bundled Firefox must be complete: the launcher and libxul.so (collect_data_files
# silently drops .so files, which would ship a Firefox that cannot start).
find "$bundle" -path "*.local-browsers*" -type f -name firefox -perm -u+x | grep -q . \
    || { echo "The bundled Firefox launcher is missing from the build."; exit 1; }
find "$bundle" -path "*.local-browsers*" -type f -name libxul.so | grep -q . \
    || { echo "libxul.so is missing: the bundled Firefox would not start."; exit 1; }

# One FHS tree feeds both packages; the wrapper finds the bundle through ../../opt
# whether it runs from /usr/bin (.deb) or from AppDir/usr/bin (AppImage).
stage="$(mktemp -d)"
appdir="$(mktemp -d)"
trap 'rm -rf "$stage" "$appdir"' EXIT
mkdir -p "$stage/opt/startup-finder" "$stage/usr/bin" \
    "$stage/usr/share/applications" "$stage/usr/share/icons/hicolor/256x256/apps"
cp -R "$bundle/." "$stage/opt/startup-finder/"

cat > "$stage/usr/bin/startup-finder" <<'WRAP'
#!/bin/sh
# Locate the bundled app relative to this script (works from /usr/bin in a .deb
# and from AppDir/usr/bin in an AppImage).
here="$(dirname "$(readlink -f "$0")")"
exec "$here/../../opt/startup-finder/StartupFinder" "$@"
WRAP
chmod 755 "$stage/usr/bin/startup-finder"

# The 256x256 frame inside icon.ico is the icon both packages ship.
"$python" - "$stage" <<'ICON'
import sys
from pathlib import Path

from PIL import Image

ico = Image.open("app/ui/icon.ico")
image = ico.ico.getimage(max(ico.info.get("sizes") or [ico.size]))
folder = Path(sys.argv[1]) / "usr/share/icons/hicolor/256x256/apps"
folder.mkdir(parents=True, exist_ok=True)
image.save(folder / "startup-finder.png")
ICON

cat > "$stage/usr/share/applications/startup-finder.desktop" <<'DESKTOP'
[Desktop Entry]
Type=Application
Name=Startup Finder
Comment=Find startups to work with, from Wellfound and Apollo
Exec=startup-finder
Icon=startup-finder
Terminal=false
Categories=Office;Email;
DESKTOP
desktop-file-validate "$stage/usr/share/applications/startup-finder.desktop"

# --- Path A: AppImage (appimagetool) ----------------------------------------
cp -R "$stage/." "$appdir/"
cp "$stage/usr/share/applications/startup-finder.desktop" "$appdir/startup-finder.desktop"
cp "$stage/usr/share/icons/hicolor/256x256/apps/startup-finder.png" "$appdir/.DirIcon"
ln -s usr/bin/startup-finder "$appdir/AppRun"
# mktemp starts the AppDir at 0700; appimagetool refuses a mode others cannot read.
chmod -R a+rX "$appdir"
ARCH="$arch" appimagetool "$appdir" "dist/StartupFinder-$arch.AppImage"

# --- Path B: .deb (fpm, same tree) ------------------------------------------
# Runtime packages: the WebKit2GTK view (never bundled), its typelibs, the
# Secret Service client lib for API keys, the GObject introspection runtime,
# and xdg-utils so files and folders can be opened from the app.
# The bundled Firefox adds its own system libraries (ALSA, D-Bus, XCB):
# everything else it needs rides the WebKit2GTK chain, and NSS/NSPR ship inside
# the Firefox folder itself.
fpm --input-type dir --output-type deb \
    --name startup-finder \
    --version "$version" \
    --architecture "$deb_arch" \
    --maintainer "Atul Sharma <atulsharmx@users.noreply.github.com>" \
    --url "https://github.com/AtulSharmx/Internship-Automation" \
    --license MIT \
    --description "Find startups to work with, from Wellfound and Apollo." \
    --depends libwebkit2gtk-4.1-0 \
    --depends gir1.2-webkit2-4.1 \
    --depends libsecret-1-0 \
    --depends libgirepository-2.0-0 \
    --depends libasound2t64 \
    --depends libdbus-1-3 \
    --depends libx11-xcb1 \
    --depends xdg-utils \
    --package "dist/startup-finder_${version}_${deb_arch}.deb" \
    -C "$stage" usr opt

echo "Done: dist/StartupFinder-$arch.AppImage and dist/startup-finder_${version}_${deb_arch}.deb"
