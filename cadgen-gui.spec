# -*- mode: python ; coding: utf-8 -*-
"""PyInstaller: CADGen GUI — TEK dosya exe, konsolsuz.

Kullanim:  pyinstaller cadgen-gui.spec --noconfirm
Cikti:    dist/CADGen.exe
"""
block_cipher = None

# numpy, ezdxf C uzantilari ve tkinter veri dosyalari PyInstaller hook'lari
# ile otomatik paketlenir; burada yalnizca eksik kalan alt modulleri acikca
# listeliyoruz.
hidden = [
    "numpy", "numpy._core", "numpy._core._multiarray_umath",
    "numpy.linalg", "numpy.linalg._umath_linalg",
    "numpy.fft", "numpy.polynomial", "numpy.random",
    "numpy.ctypeslib", "numpy.typing",
    "ezdxf.acc", "ezdxf.acc.vector", "ezdxf.acc.matrix44",
    "tkinter", "tkinter.ttk", "tkinter.commondialog", "tkinter.filedialog",
    "tkinter.messagebox", "tkinter.scrolledtext",
]

a = Analysis(
    ["launcher/gui.py"],
    pathex=["."],
    binaries=[],
    datas=[],
    hiddenimports=hidden,
    hookspath=[],
    runtime_hooks=[],
    excludes=["matplotlib", "PyQt5", "PySide2", "PySide6", "scipy"],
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
    name="CADGen",
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=False,
    runtime_tmpdir=None,
    console=False,
    disable_windowed_traceback=False,
    argv_emulation=False,
    target_arch=None,
    codesign_identity=None,
    entitlements_file=None,
)
