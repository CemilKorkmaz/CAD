"""Cihaz yerlesim stratejileri: duvar (wall), tavan (ceiling), kose (corner)."""
from __future__ import annotations

import math

from .geometry import Polygon, Vec2


def place_devices(poly: Polygon, count: int, mode: str, inset: float = 0.15,
                  scale: float = 1.0) -> list[Vec2]:
    """Mode'a gore count adet yerlesim noktasi uretir.

    inset metre cinsindendir; scale = cizim birimi / metre
    (milimetre cizimlar icin 1000).
    """
    if count <= 0:
        return []
    if mode == "wall":
        return poly.inset_points(count, inset=inset, scale=scale)
    if mode == "ceiling":
        return poly.interior_points(
            count, margin=max(0.4, inset or 0.0) if inset else 0.5, scale=scale)
    if mode == "corner":
        return _place_corners(poly, count, (inset or 0.45) * scale, scale)
    # bilinmeyen mod: tavan gibi davrani
    return poly.interior_points(count, scale=scale)


def _place_corners(poly: Polygon, count: int, pull: float,
                   scale: float = 1.0) -> list[Vec2]:
    """Koselere yakin noktalar; koseden iceriye pull kadar kayar."""
    pts = poly.points
    n = len(pts)
    cx, cy = poly.centroid
    out: list[Vec2] = []
    # once en uzak koselerden basla (koridor kenari gibi)
    order = sorted(range(n), key=lambda i: -math.dist(pts[i], (cx, cy)))
    for i in order[:count]:
        vx, vy = pts[i]
        d = math.dist((vx, vy), (cx, cy)) or 1.0
        ux, uy = (cx - vx) / d, (cy - vy) / d
        p = (vx + ux * pull, vy + uy * pull)
        if not poly.contains(p):
            p = (vx + ux * pull * 0.5, vy + uy * pull * 0.5)
        out.append(p)
    # koseler yetmezse tavan noktalarıyla tamamla
    if len(out) < count:
        out.extend(poly.interior_points(count - len(out), scale=scale))
    return out[:count]


def camera_rotation(pos: Vec2, poly: Polygon) -> float:
    """Kameranin oda merkezine bakacak rotasyonu (radyan, +X ekseninden)."""
    cx, cy = poly.centroid
    return math.atan2(cy - pos[1], cx - pos[0])
