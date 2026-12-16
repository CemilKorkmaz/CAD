"""Kapı ve kolon tespiti — cihaz yerleşimi bu engellerden kaçınır.

Mimari planlarda kapılar bloklar (örn. 'panik barlı kapı', 'PALET-ÜÇLÜ') ve
yay (ARC) ile, kolonlar ise kolon/taşıyıcı blokları ile temsil edilir.
Yerleşim bu bilgileri kullanarak:
  - priz/anahtar gibi duvar cihazlarını kapı açıklığının 30 cm ötesine koyar,
  - cihazların kolon içine düşmesini engeller.
"""
from __future__ import annotations

import math

from .geometry import Polygon, Vec2
from .rooms import tr_lower

# blok adında kapı ifadesi taşıyanlar
DOOR_KEYWORDS = ("kapı", "kapi", "door", "palet", "panik", "pvc", "kapak",
                 "opening")
# blok adında kolon/taşıyıcı ifadesi taşıyanlar
COLUMN_KEYWORDS = ("kolon", "column", "kol-", "kolon_", "taşıyıcı", "tasiyici",
                   "taşıy", "tasıy", "kiriş", "kiris", "pier", "post",
                   "bear", "çelik ta", "celik ta")

# kapı açıklığı yanında bırakılacak boşluk (metre) — ETY: elemanlar kapıdan 30 cm
DOOR_CLEARANCE_M = 0.30
DEFAULT_DOOR_WIDTH_M = 0.90


def _block_bbox(doc, name: str):
    """Blok tanımının (dx, dy) boyutu — disassemble etmeden, yerel varlıklardan."""
    try:
        blk = doc.blocks.get(name)
    except Exception:
        return None
    if blk is None:
        return None
    xs: list[float] = []
    ys: list[float] = []
    try:
        for e in blk:
            try:
                t = e.dxftype()
                if t == "LWPOLYLINE":
                    for q in e.get_points("xy"):
                        xs.append(q[0]); ys.append(q[1])
                elif t == "LINE":
                    xs.append(e.dxf.start.x); ys.append(e.dxf.start.y)
                    xs.append(e.dxf.end.x); ys.append(e.dxf.end.y)
                elif t == "CIRCLE":
                    c = e.dxf.center; r = e.dxf.radius
                    xs.extend([c.x - r, c.x + r]); ys.extend([c.y - r, c.y + r])
                elif t == "ARC":
                    c = e.dxf.center; r = e.dxf.radius
                    xs.extend([c.x - r, c.x + r]); ys.extend([c.y - r, c.y + r])
            except Exception:
                continue
    except Exception:
        return None
    if not xs:
        return None
    return (max(xs) - min(xs), max(ys) - min(ys))


def find_doors(doc, unit_scale: float = 1.0) -> list[tuple[Vec2, float]]:
    """Kapılar: (merkez, yarıçap metre).

    Blok adından veya yay (ARC) varlığından tespit edilir. Yarıçap,
    kapı genişliğinin yarısı + 30 cm güvenlik boşluğu. Çok büyük yaylar
    (süs/dekor) engel sayılmaz.
    """
    sc = float(unit_scale) if unit_scale else 1.0
    msp = doc.modelspace()
    out: list[tuple[Vec2, float]] = []
    for e in msp:
        try:
            t = e.dxftype()
        except Exception:
            continue
        if t == "INSERT":
            name = tr_lower(e.dxf.name or "")
            if not any(k in name for k in DOOR_KEYWORDS):
                continue
            pos = (e.dxf.insert.x, e.dxf.insert.y)
            w = DEFAULT_DOOR_WIDTH_M
            bb = _block_bbox(doc, e.dxf.name)
            if bb and bb[0] > 0:
                wm = bb[0] * abs(e.dxf.xscale or 1.0) * sc
                if 0.30 <= wm <= 3.00:
                    w = wm
            out.append((pos, w / 2.0 + DOOR_CLEARANCE_M))
        elif t == "ARC":
            r = e.dxf.radius or 0
            if r <= 0:
                continue
            rm = r * sc
            if rm > 2.00:          # devasa yay = kapı değil
                continue
            c = e.dxf.center
            out.append(((c.x, c.y), rm + DOOR_CLEARANCE_M))
    return out


def find_columns(doc, unit_scale: float = 1.0) -> list[Polygon]:
    """Kolonlar: yerleşim için dikdörtgen engel.

    Blok tanımı çok büyükse (tüm planı kapsayan tanım) kolon değil, atılır.
    """
    sc = float(unit_scale) if unit_scale else 1.0
    msp = doc.modelspace()
    out: list[Polygon] = []
    for e in msp:
        try:
            if e.dxftype() != "INSERT":
                continue
            name = tr_lower(e.dxf.name or "")
            if not any(k in name for k in COLUMN_KEYWORDS):
                continue
            bb = _block_bbox(doc, e.dxf.name)
            if not bb or bb[0] <= 0 or bb[1] <= 0:
                continue
            sx = abs(e.dxf.xscale or 1.0)
            sy = abs(e.dxf.yscale or 1.0)
            wm = bb[0] * sx * sc
            hm = bb[1] * sy * sc
            if not (0.05 <= wm <= 3.00 and 0.05 <= hm <= 3.00):
                continue
            w = max(bb[0] * sx, 0.05 / sc)
            h = max(bb[1] * sy, 0.05 / sc)
            cx, cy = e.dxf.insert.x, e.dxf.insert.y
            out.append(Polygon([(cx - w / 2, cy - h / 2),
                                (cx + w / 2, cy - h / 2),
                                (cx + w / 2, cy + h / 2),
                                (cx - w / 2, cy + h / 2)]))
        except Exception:
            continue
    return out


def filter_points(points: list[Vec2], doors, columns,
                  draw_per_m: float = 1.0) -> list[Vec2]:
    """Kapı/kolon içine ya da kapı yanına duses noktaları atar."""
    if not points:
        return points
    dperc = float(draw_per_m) or 1.0
    kept: list[Vec2] = []
    for p in points:
        bad = False
        for (dx, dy), r in (doors or []):
            if math.dist(p, (dx, dy)) < r * dperc:
                bad = True
                break
        if not bad:
            for poly in (columns or []):
                if poly.contains(p):
                    bad = True
                    break
        if not bad:
            kept.append(p)
    return kept
