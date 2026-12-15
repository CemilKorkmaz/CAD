"""PyInstaller .app/Contents/Info.plist'e uygulama kimlik bilgilerini ekler.

Kullanim: python scripts/make_info_plist.py <Info.plist yolu>
"""
from __future__ import annotations

import plistlib
import sys
from pathlib import Path


def main(path: str) -> None:
    p = Path(path)
    if not p.exists():
        raise SystemExit(f"Info.plist bulunamadi: {p}")
    with open(p, "rb") as f:
        info = plistlib.load(f)
    info.update({
        "CFBundleName": "CADGen",
        "CFBundleDisplayName": "CADGen",
        "CFBundleIdentifier": "com.cemilkorkmaz.cadgen",
        "CFBundleVersion": "0.1.0",
        "CFBundleShortVersionString": "0.1.0",
        "CFBundlePackageType": "APPL",
        "LSMinimumSystemVersion": "10.15",
        "NSHighResolutionCapable": True,
    })
    with open(p, "wb") as f:
        plistlib.dump(info, f, sort_keys=True)
    print(f"Info.plist guncellendi: {p}")
    print("  Name:", info["CFBundleName"], "| ID:", info["CFBundleIdentifier"])


if __name__ == "__main__":
    main(sys.argv[1])
