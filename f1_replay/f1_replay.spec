# -*- mode: python ; coding: utf-8 -*-

from pathlib import Path
import sys

project_root = Path(SPECPATH)
assets = project_root.parent / "assets"
data = project_root.parent / "data"

migrations = project_root / "src" / "f1_replay" / "database" / "migrations"

datas = [
    (str(assets), "assets"),
    (str(data / "handmade" / "track data.json"), "data/handmade"),
    # SQL files are read with importlib.resources, which PyInstaller cannot
    # detect, so they are listed here explicitly.
    (str(migrations / "*.sql"), "f1_replay/database/migrations"),
    # The Apache-2.0 licence and notice must travel with every copy.
    (str(project_root.parent / "LICENSE"), "."),
    (str(project_root.parent / "NOTICE"), "."),
    (str(project_root / "ACKNOWLEDGEMENTS.md"), "."),
]

icon = None
if sys.platform == "win32":
    windows_icon = assets / "Logos" / "F1-Logo.ico"
    if windows_icon.is_file():
        icon = str(windows_icon)

a = Analysis(
    [str(project_root / "src" / "f1_replay" / "__main__.py")],
    pathex=[str(project_root / "src"), str(project_root / "packages" / "f1r" / "src")],
    binaries=[],
    datas=datas,
    hiddenimports=[
        "cv2",
        "f1_replay.database.migrations",
        "fastf1",
        "moderngl",
        "psycopg",
        "trimesh",
    ],
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    excludes=["pytest", "tkinter"],
    noarchive=False,
)
pyz = PYZ(a.pure)

exe = EXE(
    pyz,
    a.scripts,
    [],
    exclude_binaries=True,
    name="F1-Replay",
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=False,
    console=False,
    icon=icon,
)

coll = COLLECT(
    exe,
    a.binaries,
    a.datas,
    strip=False,
    upx=False,
    name="F1 Replay",
)

if sys.platform == "darwin":
    app = BUNDLE(
        coll,
        name="F1-Replay.app",
        icon=None,
        bundle_identifier="com.k0bekode.f1replay",
    )
