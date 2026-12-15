# -*- mode: python ; coding: utf-8 -*-
"""PyInstaller: CADGen GUI (konsol pencerezi olmadan).

Kullanim:  pyinstaller cadgen-gui.spec --noconfirm
Cikti:    dist/CADGen/
"""
from PyInstaller.utils.hooks import collect_submodules

block_cipher = None

a = Analysis(
    ["launcher/gui.py"],
    pathex=["."],
    binaries=[],
    datas=[],
    hiddenimports=collect_submodules("cadgen") + ["tkinter", "tkinter.ttk"],
    hookspath=[],
    runtime_hooks=[],
    excludes=["matplotlib", "numpy", "PyQt5", "PySide2", "PySide6"],
    win_no_prefer_redirects=False,
    win_private_assemblies=False,
    cipher=block_cipher,
    noarchive=False,
)
pyz = PYZ(a.pure, a.zipped_data, cipher=block_cipher)
exe = EXE(
    pyz,
    a.scripts,
    [],
    exclude_binaries=True,
    name="CADGen",
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=False,
    console=False,
    disable_windowed_traceback=False,
    argv_emulation=False,
    target_arch=None,
    codesign_identity=None,
    entitlements_file=None,
)
coll = COLLECT(
    exe,
    a.binaries,
    a.zipfiles,
    a.datas,
    strip=False,
    upx=False,
    upx_exclude=[],
    name="CADGen",
)
