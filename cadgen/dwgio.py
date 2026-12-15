"""DWG <-> DXF dosya koprusu (ODA File Converter).

Windows'ta DWG giris/cikisi icin ODA File Converter aranir. Bulunamazsa
program DXF okur/yazar ve uyari verir (kullanici DXF cikisi alir).
"""
from __future__ import annotations

import shutil
import subprocess
import sys
from pathlib import Path

import ezdxf

# ODA File Converter'in bilinen kurulum konumlari
_EDA_PATHS = [
    r"C:\Program Files\ODA\ODAFileConverter\ODAFileConverter.exe",
    r"C:\Program Files\ODA\ODAFileConverter 26.9\ODAFileConverter.exe",
    r"C:\Program Files\ODA\ODAFileConverter 25.10\ODAFileConverter.exe",
    r"C:\Program Files\ODA\ODAFileConverter 25.5\ODAFileConverter.exe",
    r"C:\Program Files\ODA\ODAFileConverter 24.12\ODAFileConverter.exe",
    r"C:\Program Files\ODA\ODAFileConverter 24.4\ODAFileConverter.exe",
    r"C:\Program Files\ODA\ODAFileConverter 23.12\ODAFileConverter.exe",
    r"C:\Program Files\ODA\ODAFileConverter 23.5\ODAFileConverter.exe",
    r"C:\Program Files (x86)\ODA\ODAFileConverter\ODAFileConverter.exe",
]


def find_oda() -> str | None:
    """ODA File Converter yurutulebilirini dondurur (yoksa None)."""
    exe = shutil.which("ODAFileConverter")
    if exe:
        return exe
    for p in _EDA_PATHS:
        if Path(p).exists():
            return p
    return None


def convert(src: str | Path, dst_dir: str | Path) -> Path:
    """DWG'yi DXF'e cevirir. DXF giriste oldugunda kopyalar.

    dst_dir icinde ayni adli .dxf olusturulur. ODA yoksa RuntimeError.
    """
    src = Path(src)
    dst_dir = Path(dst_dir)
    dst_dir.mkdir(parents=True, exist_ok=True)
    if src.suffix.lower() == ".dxf":
        out = dst_dir / src.name
        shutil.copy2(src, out)
        return out
    oda = find_oda()
    if oda is None:
        raise RuntimeError(
            "DWG dosyasi okunamadi: ODA File Converter bulunamadi. "
            "Lutfen girdi dosyasini DXF olarak kaydedip tekrar deneyin "
            "(veya ODA File Converter kurun: https://www.opendesign.com/guestfiles/oda_file_converter)"
        )
    # ODAFileConverter <input_folder> <output_folder> <output_version> <output_type> <recurse> <audit> [filter]
    cmd = [
        oda, str(src.parent), str(dst_dir),
        "ACAD2018", "DXF", "0", "1", "*.DWG",
    ]
    subprocess.run(cmd, check=True, capture_output=True)
    out = dst_dir / (src.stem + ".dxf")
    if not out.exists():
        raise RuntimeError(f"ODA ciktisi beklenen yolda bulunamadi: {out}")
    return out


def load_drawing(path: str | Path, work_dir: str | Path | None = None) -> tuple[ezdxf.document.Drawing, Path]:
    """DWG veya DXF okur; DWG ise gecici DXF'e cevirir.

    (doc, gercek_kaynak_yol) dondurur.
    """
    p = Path(path)
    if p.suffix.lower() == ".dwg":
        tmp = Path(work_dir or p.parent) / "_oda_tmp"
        dxf_path = convert(p, tmp)
        doc = ezdxf.readfile(dxf_path)
        return doc, p
    return ezdxf.readfile(p), p


def save_drawing(doc: ezdxf.document.Drawing, path: str | Path,
                 want_dwg: bool = True, work_dir: str | Path | None = None) -> Path:
    """Cizimi kaydeder; want_dwg ve ODA varsa DWG, yoksa DXF uretir.

    Olusturulan dosya yolu dondurulur (DWG cevrilemediyse .dxf).
    """
    p = Path(path)
    dxf_path = p.with_suffix(".dxf")
    doc.saveas(dxf_path)
    if want_dwg and p.suffix.lower() == ".dwg" and find_oda():
        try:
            convert(dxf_path, p.parent)
            if p.exists():
                dxf_path.unlink(missing_ok=True)
                return p
        except Exception:
            pass
    return dxf_path
