# PyInstaller spec for the Startup Finder desktop app.
# Windows: packaging/build.ps1. Mac: packaging/build_mac.sh (makes Startup Finder.app).
# -*- mode: python ; coding: utf-8 -*-
import sys
from pathlib import Path

from PyInstaller.utils.hooks import collect_data_files, collect_submodules, get_package_paths

ROOT = Path(SPECPATH).parent
ENGINES = [ROOT / "Apollo", ROOT / "wellfound"]
sys.path[:0] = [str(ROOT), *map(str, ENGINES)]

if sys.platform == "darwin":
    PLATFORM = ["webview.platforms.cocoa", "keyring.backends.macOS"]
elif sys.platform.startswith("linux"):
    # pywebview picks the GTK backend and keyring the Secret Service backend at
    # runtime; Soup is only gi.require_version()'d, so name it for its typelib.
    PLATFORM = [
        "webview.platforms.gtk",
        "keyring.backends.SecretService",
        "gi.repository.Soup",
    ]
else:
    PLATFORM = ["webview.platforms.edgechromium", "webview.platforms.winforms"]

hiddenimports = [
    "uvicorn.loops.auto",
    "uvicorn.loops.asyncio",
    "uvicorn.protocols.http.auto",
    "uvicorn.protocols.http.h11_impl",
    "uvicorn.protocols.websockets.auto",
    "uvicorn.lifespan.on",
    *PLATFORM,
    *collect_submodules("apollo_tool"),
    *collect_submodules("startup_agent"),
    *collect_submodules("dns"),
]

# The Playwright driver (node + package) is needed on every platform. On
# Linux the app bundles its own Firefox (the default engine there):
# build_linux.sh runs `playwright install firefox` with
# PLAYWRIGHT_BROWSERS_PATH=0, which lands the browser tree in
# playwright/driver/package/.local-browsers. collect_data_files drops .so
# files (libxul.so), so that tree is walked here file by file, keeping each
# file's path relative to the package root. Windows and Mac drive the browser
# already on the laptop and never install a bundled one, so the walk is
# Linux-only and a no-op elsewhere.
datas = [
    (str(ROOT / "app" / "ui"), "app/ui"),
    *collect_data_files("playwright"),
]
if sys.platform.startswith("linux"):
    _pw_root = get_package_paths("playwright")[1]
    _browsers = Path(_pw_root) / "driver" / "package" / ".local-browsers"
    datas += [
        (str(p), str(Path("playwright") / p.relative_to(_pw_root).parent))
        for p in sorted(_browsers.rglob("*"))
        if p.is_file()
    ]

a = Analysis(
    [str(ROOT / "app" / "__main__.py")],
    pathex=[str(ROOT), *map(str, ENGINES)],
    datas=datas,
    hiddenimports=hiddenimports,
    excludes=["tkinter", "pytest", "PyInstaller"],
    noarchive=False,
)
pyz = PYZ(a.pure)
exe = EXE(
    pyz,
    a.scripts,
    [],
    exclude_binaries=True,
    name="StartupFinder",
    icon=str(ROOT / "app" / "ui" / "icon.ico"),
    console=False,
    upx=False,
)
coll = COLLECT(exe, a.binaries, a.datas, name="StartupFinder", upx=False)

if sys.platform == "darwin":
    from app import __version__

    app = BUNDLE(
        coll,
        name="Startup Finder.app",
        icon=str(ROOT / "app" / "ui" / "icon.ico"),  # Pillow turns it into .icns
        bundle_identifier="io.github.atulsharmx.startupfinder",
        version=__version__,
        info_plist={
            "CFBundleDisplayName": "Startup Finder",
            "CFBundleShortVersionString": __version__,
            "LSMinimumSystemVersion": "12.0",
            "NSHighResolutionCapable": True,
        },
    )
