# -*- mode: python ; coding: utf-8 -*-
"""PyInstaller build spec for Wood Term.

Single-file Windows x64 build:

    pyinstaller woodterm.spec

Produces ``dist/WoodTerm_1.5.exe`` with the console hidden and the app icon bundled.
Runs on Linux/macOS as well (drop the ``icon=`` .ico requirement on those).
"""

import os

block_cipher = None

ASSETS = os.path.join("assets", "woodterm_icon.png")

a = Analysis(
    ["woodterm_main.py"],
    pathex=["."],
    binaries=[],
    datas=[(ASSETS, "assets")],
    hiddenimports=[
        "serial",
        "serial.tools.list_ports",
    ],
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    excludes=[],
    win_no_prefer_redirects=False,
    win_private_assemblies=False,
    cipher=block_cipher,
    noarchive=False,
)

pyz = PYZ(a.pure, a.zipped_data, cipher=block_cipher)

exe = EXE(
    pyz,
    a.scripts,
    a.binaries,
    a.zipfiles,
    a.datas,
    [],
    name="WoodTerm_1.5",
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=True,
    upx_exclude=[],
    runtime_tmpdir=None,
    console=False,  # GUI app — no console window
    disable_windowed_traceback=False,
    target_arch=None,
    codesign_identity=None,
    entitlements_file=None,
    icon=os.path.join("assets", "woodterm_icon.ico")
    if os.path.exists(os.path.join("assets", "woodterm_icon.ico"))
    else None,
)
