"""DWG <-> DXF dosya koprusu (ODA File Converter).

Windows'ta DWG giris/cikisi icin ODA File Converter aranir. Bulunamazsa
program DXF okur/yazar ve uyari verir (kullanici DXF cikisi alir).

Not: DXF girdisi ODA gerektirmez; DWG girdisi icin ODA (veya BricscCAD'ten
elde edilmis DXF) sarttur.
"""
from __future__ import annotations

import glob
import shutil
import subprocess
import sys
from pathlib import Path

import ezdxf

ODA_DOWNLOAD = "https://www.opendesign.com/guestfiles/oda_file_converter"

# Bilinen kurulum konumlari (sabit liste)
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

# Dinamik tarama desenleri: "ODAFileConverter <surum>" klasorlerini yakalar
_EDA_GLOBS = [
    r"C:\Program Files\ODA*\**\ODAFileConverter.exe",
    r"C:\Program Files\ODA\**\ODAFileConverter.exe",
    r"C:\Program Files (x86)\ODA*\**\ODAFileConverter.exe",
    r"C:\Program Files (x86)\ODA\**\ODAFileConverter.exe",
]


def _oda_bulunamadi_mesaji() -> str:
    return (
        "DWG dosyasi okunamadi: ODA File Converter bulunamadi.\n\n"
        "Cozum 1 (en kolayi): DWG dosyasini BricsCAD'te acip DXF olarak kaydedin\n"
        "  (File > Save As > DXF), sonra programda DXF dosyasini secin.\n\n"
        "Cozum 2: ODA File Converter kurun (ucretsiz, tek kurulum):\n"
        f"  {ODA_DOWNLOAD}\n"
        "  Kurduktan sonra programi yeniden baslatin; ODA otomatik bulunur."
    )


def find_oda() -> str | None:
    """ODA File Converter yurutulebilirini dondurur (yoksa None).

    PATH, sabit yollar ve Program Files/ODA* klasorlerini (tum sürümler) tarar.
    """
    for ad in ("ODAFileConverter", "ODAFileConverter.exe"):
        exe = shutil.which(ad)
        if exe:
            return exe
    for p in _EDA_PATHS:
        if Path(p).exists():
            return p
    for pat in _EDA_GLOBS:
        try:
            hits = sorted(glob.glob(pat, recursive=True))
        except Exception:
            hits = []
        if hits:
            return hits[0]
    # son care: where komutu (cmd)
    if sys.platform == "win32":
        try:
            r = subprocess.run(["where", "ODAFileConverter.exe"], capture_output=True,
                               timeout=20)
            line = (r.stdout or b"").decode("utf-8", "replace").splitlines()
            if line and line[0].strip():
                return line[0].strip()
        except Exception:
            pass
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
        raise RuntimeError(_oda_bulunamadi_mesaji())
    # ODAFileConverter <input_folder> <output_folder> <output_version> <output_type> <recurse> <audit> [filter]
    cmd = [
        oda, str(src.parent), str(dst_dir),
        "ACAD2018", "DXF", "0", "1", "*.DWG",
    ]
    try:
        r = subprocess.run(cmd, check=True, capture_output=True, timeout=1800)
    except subprocess.TimeoutExpired:
        raise RuntimeError(
            "ODA File Converter 30 dakikada bitiremedi. DWG dosyasini BricscCAD'te "
            "acip DXF olarak kaydedip tekrar deneyin."
        )
    except subprocess.CalledProcessError as exc:
        detay = (exc.stderr or b"").decode("utf-8", "replace")[:400]
        raise RuntimeError(f"ODA File Converter hata verdi: {detay or 'detay yok'}")
    out = dst_dir / (src.stem + ".dxf")
    if not out.exists():
        raise RuntimeError(f"ODA ciktisi beklenen yolda bulunamadi: {out}")
    return out


def load_drawing(path: str | Path, work_dir: str | Path | None = None,
                 progress=None) -> tuple[ezdxf.document.Drawing, Path]:
    """DWG veya DXF okur; DWG ise gecici DXF'e cevirir.

    progress: opsiyonel callback (mesaj: str). (doc, gercek_kaynak_yol) dondurur.
    """
    p = Path(path)
    try:
        boyut_mb = p.stat().st_size / 1e6
    except OSError:
        boyut_mb = 0.0
    if progress:
        progress(f"  dosya: {p.name} ({boyut_mb:.1f} MB)")
    if p.suffix.lower() == ".dwg":
        oda = find_oda()
        if progress:
            if oda:
                progress(f"  DWG -> DXF donusturuluyor (ODA File Converter bulundu); "
                         f"bu adim 1-3 dakika surebilir...")
            else:
                progress("  ODA File Converter bulunamadi; DXF kuralina geciliyor")
        tmp = Path(work_dir or p.parent) / "_oda_tmp"
        dxf_path = convert(p, tmp)
        if progress:
            progress("  donusturulen DXF okunuyor...")
        doc = ezdxf.readfile(dxf_path)
        return doc, p
    if progress:
        progress("  DXF okunuyor...")
    doc = ezdxf.readfile(p)
    return doc, p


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
