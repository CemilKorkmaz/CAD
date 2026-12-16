"""Sembol kütüphanesi: kullanıcının DWG/DXF sembol bloklarını okur ve
cihaz tipine göre eşleştirir.

Program kendi basit sembollerini (CAD_PRIZ, CAD_DEDEKTOR ...) üretmek yerine
kullanıcının kütüphanesindeki gerçek blokları kullanabilir. Eşleştirme
blok adındaki anahtar kelimelere göre yapılır; blok ölçeği ise blok boyutu
ile cihazın tipik gerçek boyu karşılaştırılarak kendiliğinden ayarlanır
(böylece kütüphane m, cm veya mm cinsinden çizilmiş olabilir).
"""
from __future__ import annotations

import math
import re
from pathlib import Path

import ezdxf

from . import dwgio
from .rooms import tr_lower

# cihaz tipi -> blok adinda aranan anahtar kelimeler
SYMBOL_KEYWORDS: dict[str, list[str]] = {
    "priz_1g": ["priz", "soket", "socket", "outlet", "güç", "guc"],
    "priz_3g": ["3g", "üçgen", "ucgen", "triple"],
    "data_rj45": ["data", "rj45", "telefon", "tel", "net", "bilgisayar",
                  "pc", "kablo", "jack"],
    "dedektor": ["dedektor", "detector", "duman", "isı", "isi", "algıla",
                 "algila", "sensor", "dedektör", "as", "algilayici"],
    "cagri_butonu": ["çağrı", "cagri", "buton", "button", "call", "alarm",
                     "uyarı", "uyari", "yangın", "yangin", "kb"],
    "sesli_uyari": ["sesli", "ses", "sound", "siren", "horn", "uyarı", "uyari"],
    "hoparlor": ["hoparlor", "speaker", "horn", "kulaklık", "kulaklik"],
    "armatur": ["armatür", "armatur", "luminaire", "lumina", "light", "lamp",
                "aydınlatma", "aydinlatma", "ara", "fitting"],
    "anahtar": ["anahtar", "switch", "key"],
    "kamera": ["kamera", "camera", "cctv", "ip", "güvenlik", "guvenlik"],
    "zayif_nokta": ["zayıf", "zayif", "akım", "akim", "nokta", "low", "weak",
                    "sinyal", "sensor"],
    "panel": ["pano", "panel", "board", "cabinet", "shelvia", "sarf", "tablo",
              "rm", "salon"],
    "rack": ["rack", "raf", "server"],
}

# cihaz tipi -> tipik görünür boyut (metre)
TYPICAL_SIZE_M: dict[str, float] = {
    "priz_1g": 0.10, "priz_3g": 0.10, "data_rj45": 0.08, "dedektor": 0.13,
    "cagri_butonu": 0.11, "sesli_uyari": 0.16, "hoparlor": 0.20,
    "armatur": 0.35, "anahtar": 0.11, "kamera": 0.20, "zayif_nokta": 0.11,
    "panel": 0.80, "rack": 0.60,
}

# isimleri gizli/güvensiz bloklar
_SKIP_BLOCK_PAT = re.compile(r"^(\*U|\*D|A\$C|ACAD|M08)")


def _entity_size(e) -> float | None:
    """Varlığın yerel boyutu (disassemble etmeden, sadece ölçek için)."""
    try:
        t = e.dxftype()
        if t == "LWPOLYLINE":
            pts = [(q[0], q[1]) for q in e.get_points("xy")]
            if not pts:
                return None
            xs = [p[0] for p in pts]
            ys = [p[1] for p in pts]
        elif t == "LINE":
            a, b = e.dxf.start, e.dxf.end
            xs = [a.x, b.x]
            ys = [a.y, b.y]
        elif t == "CIRCLE":
            r = e.dxf.radius
            return 2.0 * r
        elif t in ("ARC", "ELLIPSE", "SPLINE", "MTEXT", "TEXT"):
            return None
        else:
            return None
        return math.hypot(max(xs) - min(xs), max(ys) - min(ys))
    except Exception:
        return None


class SymbolLibrary:
    """Kütphane: blok adları + tahmini boyutları."""

    def __init__(self, doc: ezdxf.document.Drawing, source: Path):
        self.doc = doc
        self.source = source
        self._sizes: dict[str, float] = {}
        self._names: list[str] = []
        try:
            self._names = [b.name for b in doc.blocks]
        except Exception:
            self._names = []

    # ---------------------------------------------------------------- yardim
    @property
    def names(self) -> list[str]:
        return list(self._names)

    def block_size(self, name: str) -> float | None:
        if name in self._sizes:
            return self._sizes[name]
        try:
            blk = self.doc.blocks.get(name)
        except Exception:
            return None
        sizes = []
        try:
            for e in blk:
                s = _entity_size(e)
                if s and s > 0:
                    sizes.append(s)
        except Exception:
            sizes = []
        if not sizes:
            self._sizes[name] = None
            return None
        # en büyük yerel boyut (sembol genişliği)
        val = max(sizes)
        self._sizes[name] = val
        return val

    def match(self, device_type: str) -> str | None:
        """Cihaz tipine en uygun blok adı."""
        kws = SYMBOL_KEYWORDS.get(device_type)
        if not kws or not self._names:
            return None
        best = None
        best_score = 0
        for nm in self._names:
            if _SKIP_BLOCK_PAT.match(nm):
                continue
            low = tr_lower(nm)
            score = 0
            for kw in kws:
                if kw in low:
                    score = max(score, len(kw))
            if score > best_score:
                best_score, best = score, nm
        return best

    def block_scale(self, name: str, device_type: str,
                    draw_per_m: float) -> float:
        """Bloğun gerçek boyut olarak tipik cihaz boyutuna ölçeklenmesi."""
        size = self.block_size(name)
        want = TYPICAL_SIZE_M.get(device_type, 0.15)
        if not size or size <= 0:
            return 1.0
        s = want * float(draw_per_m) / size
        return max(0.02, min(500.0, s))

    def import_block(self, name: str, out_doc: ezdxf.document.Drawing) -> bool:
        try:
            from ezdxf.addons.importer import Importer
        except Exception:
            return False
        try:
            if name not in self.doc.blocks or name in out_doc.blocks:
                return name in out_doc.blocks
            imp = Importer(self.doc, out_doc)
            imp.import_block(name)
            imp.finalize()
            return name in out_doc.blocks
        except Exception:
            return False


def load_library(path: str | Path, work_dir: str | Path | None = None,
                 progress=None) -> SymbolLibrary:
    """DWG/DXF sembol kütüphanesini yükler (DWG ise ODA ile DXF'e çevirir)."""
    src = Path(path)
    if progress:
        progress(f"Sembol kütüphanesi okunuyor: {src.name}")
    doc, _ = dwgio.load_drawing(src, work_dir,
                                progress=lambda m: progress(m) if progress else None)
    return SymbolLibrary(doc, src)
