# -*- mode: python ; coding: utf-8 -*-
"""PyInstaller: CADGen CLI — TEK dosya exe, konsol.

Kullanim:  pyinstaller cadgen-cli.spec --noconfirm
Cikti:    dist/CADGen-CLI.exe
"""
block_cipher = None

hidden = [
    "numpy", "numpy._core", "numpy._core._multiarray_umath",
    "numpy.linalg", "numpy.linalg._umath_linalg",
    "numpy.fft", "numpy.polynomial", "numpy.random",
    "numpy.ctypeslib", "numpy.typing",
    "ezdxf.acc", "ezdxf.acc.vector", "ezdxf.acc.matrix44",
]

a = Analysis(
    ["launcher/cli.py"],
    pathex=["."],
    binaries=[],
    datas=[],
    hiddenimports=hidden,
    hookspath=[],
    runtime_hooks=[],
    excludes=["matplotlib", "PyQt5", "PySide2", "PySide6", "scipy", "tkinter"],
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
    name="CADGen-CLI",
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=False,
    runtime_tmpdir=None,
    console=True,
    disable_windowed_traceback=False,
    argv_emulation=False,
    target_arch=None,
    codesign_identity=None,
    entitlements_file=None,
)
