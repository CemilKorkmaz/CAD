# -*- mode: python ; coding: utf-8 -*-
"""PyInstaller: CADGen GUI.

Windows : tek dosya, konsolsuz  -> dist/CADGen.exe
macOS   : .app paketi (onedir)  -> dist/CADGen.app
          (macOS'ta onefile + .app desteklenmez; PyInstaller v7'de hata olur)

Kullanim:  pyinstaller cadgen-gui.spec --noconfirm
"""
import sys

IS_MACOS = sys.platform == "darwin"

block_cipher = None

# numpy, ezdxf C uzantilari ve tkinter veri dosyalari PyInstaller hook'lari
# ile otomatik paketlenir; burada yalnizca eksik kalan alt modulleri listeliyoruz.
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

common = dict(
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

if IS_MACOS:
    # onedir + BUNDLE: macOS'un dogru .app yolu
    exe = EXE(
        pyz,
        a.scripts,
        [],
        exclude_binaries=True,
        name="CADGen",
        runtime_tmpdir=None,
        **common,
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
    app = BUNDLE(
        coll,
        name="CADGen.app",
        bundle_identifier="com.cemilkorkmaz.cadgen",
    )
else:
    # Windows: tek dosya
    exe = EXE(
        pyz,
        a.scripts,
        a.binaries,
        a.zipfiles,
        a.datas,
        [],
        name="CADGen",
        runtime_tmpdir=None,
        **common,
    )
