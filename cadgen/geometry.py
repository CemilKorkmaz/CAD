"""Cokgen (oda) geometrisi icin yardimci fonksiyonlar.

Tum koordinatlar DXF bagimsizdir; birimler proje birimidir (tipik olarak metre).
"""
from __future__ import annotations

import math
from dataclasses import dataclass, field

Vec2 = tuple[float, float]


@dataclass
class Polygon:
    """Kapali bir cokgen; points ilk ve son nokta ayni olmak zorunda DEGIL."""

    points: list[Vec2]

    def __post_init__(self) -> None:
        pts = [(float(x), float(y)) for x, y in self.points]
        if len(pts) > 1 and math.dist(pts[0], pts[-1]) < 1e-9:
            pts = pts[:-1]
        if len(pts) < 3:
            raise ValueError("Cokgen icin en az 3 nokta gerekli")
        self.points = pts
        xs = [p[0] for p in pts]
        ys = [p[1] for p in pts]
        self._bbox = (min(xs), min(ys), max(xs), max(ys))
        self._edges = [(pts[i], pts[(i + 1) % len(pts)])
                      for i in range(len(pts))]

    @property
    def closed_points(self) -> list[Vec2]:
        return self.points + [self.points[0]]

    @property
    def area(self) -> float:
        """Shelace formulune gore mutlak alan."""
        pts = self.points
        s = 0.0
        n = len(pts)
        for i in range(n):
            x1, y1 = pts[i]
            x2, y2 = pts[(i + 1) % n]
            s += x1 * y2 - x2 * y1
        return abs(s) / 2.0

    @property
    def centroid(self) -> Vec2:
        pts = self.points
        n = len(pts)
        a = 0.0
        cx = 0.0
        cy = 0.0
        for i in range(n):
            x1, y1 = pts[i]
            x2, y2 = pts[(i + 1) % n]
            cross = x1 * y2 - x2 * y1
            a += cross
            cx += (x1 + x2) * cross
            cy += (y1 + y2) * cross
        if abs(a) < 1e-12:
            sx = sum(p[0] for p in pts) / n
            sy = sum(p[1] for p in pts) / n
            return (sx, sy)
        a *= 0.5
        return (cx / (6 * a), cy / (6 * a))

    @property
    def bbox(self) -> tuple[float, float, float, float]:
        return self._bbox

    @property
    def perimeter(self) -> float:
        pts = self.closed_points
        return sum(math.dist(pts[i], pts[i + 1]) for i in range(len(pts) - 1))

    @property
    def edges(self) -> list[tuple[Vec2, Vec2]]:
        return list(self._edges)

    def contains(self, p: Vec2, tol: float = 1e-9) -> bool:
        """Ray casting ile nokta ic testi (once hizli bbox elimesi)."""
        x, y = p
        x0, y0, x1, y1 = self.bbox
        if x < x0 - tol or x > x1 + tol or y < y0 - tol or y > y1 + tol:
            return False
        inside = False
        for (x1, y1), (x2, y2) in self._edges:
            # kenar uzerinde mi
            if _point_on_segment(p, (x1, y1), (x2, y2), tol):
                return True
            if (y1 > y) != (y2 > y):
                xint = x1 + (y - y1) * (x2 - x1) / (y2 - y1)
                if x <= xint + tol:
                    inside = not inside
        return inside

    def inset_points(self, count: float, inset: float = 0.15,
                     min_corner_gap: float = 0.35,
                     scale: float = 1.0) -> list[Vec2]:
        """Duvar boyunca esit aralikli, iceriye inset edilmis noktalar.

        count adet nokta; kose bosluklarina dikkat eder.
        inset/min_corner_gap metre cinsindendir; scale = cizim birimi /
        metre (mm cizimlar icin 1000).
        """
        if count <= 0:
            return []
        per = self.perimeter
        if per <= 1e-9:
            return []
        inset_u = inset * scale
        gap_u = min_corner_gap * scale
        step = per / count
        out: list[Vec2] = []
        for k in range(count):
            target = (k + 0.5) * step
            p, normal = _point_at_distance(self, target)
            # kose yakinligi: gerekirse ileri sar
            v = _shift_from_corners(self, p, gap_u)
            if v is not None:
                p = v
            out.append((p[0] + normal[0] * inset_u, p[1] + normal[1] * inset_u))
        return out

    def interior_points(self, count: int, margin: float = 0.35,
                        min_spacing: float = 0.5,
                        scale: float = 1.0) -> list[Vec2]:
        """Cokgen icine dagitilmis count adet nokta (uzaklastirma / farthest-point).

        Tavan cihazlari (dedektor, hoparlor, kamera, armatur) icin.
        margin/min_spacing metre cinsindendir; scale = cizim birimi / metre.
        """
        if count <= 0:
            return []
        x0, y0, x1, y1 = self.bbox
        # aday izgara (cizim biriminde)
        m = margin * scale
        x0 += m; y0 += m; x1 -= m; y1 -= m
        step = max(min_spacing * scale,
                   min(1.0 * scale, max(x1 - x0, y1 - y0) / 40.0))
        if step <= 0:
            return [self.centroid][:count]
        cands: list[Vec2] = []
        y = y0
        while y <= y1:
            x = x0
            while x <= x1:
                if self.contains((x, y)):
                    cands.append((x, y))
                x += step
            y += step
        if not cands:
            cands = [self.centroid]
        # farthest-point sampling
        chosen: list[Vec2] = [min(cands, key=lambda p: math.dist(p, self.centroid))]
        while len(chosen) < count and len(cands) > len(chosen):
            best = None
            best_d = -1.0
            for c in cands:
                if c in chosen:
                    continue
                d = min(math.dist(c, s) for s in chosen)
                if d > best_d:
                    best_d = d
                    best = c
            if best is None:
                break
            chosen.append(best)
        # fazla uretilmis ise ele (count disina cikmamak icin)
        return chosen[:count] if len(chosen) > count else chosen


def _point_on_segment(p: Vec2, a: Vec2, b: Vec2, tol: float) -> bool:
    (px, py), (ax, ay), (bx, by) = p, a, b
    cross = (bx - ax) * (py - ay) - (by - ay) * (px - ax)
    if abs(cross) > tol:
        return False
    dot = (px - ax) * (bx - ax) + (py - ay) * (by - ay)
    if dot < -tol:
        return False
    len_sq = (bx - ax) ** 2 + (by - ay) ** 2
    if dot - len_sq > tol:
        return False
    return True


def _point_at_distance(poly: Polygon, dist: float) -> tuple[Vec2, Vec2]:
    """Cokgen kenari uzerinde dist mesafedeki nokta ve ic normalleri."""
    pts = poly.closed_points
    total = 0.0
    for i in range(len(pts) - 1):
        a, b = pts[i], pts[i + 1]
        seg = math.dist(a, b)
        if seg < 1e-12:
            continue
        if total + seg >= dist:
            t = (dist - total) / seg
            px = a[0] + (b[0] - a[0]) * t
            py = a[1] + (b[1] - a[1]) * t
            # iceri normale: kenar dik, yonu centroid'e bakar
            ex, ey = (b[0] - a[0]) / seg, (b[1] - a[1]) / seg
            nx, ny = -ey, ex
            cx, cy = poly.centroid
            if (cx - px) * nx + (cy - py) * ny < 0:
                nx, ny = -nx, -ny
            return ((px, py), (nx, ny))
        total += seg
    # tam tur: ilk noktaya dön
    a, b = pts[0], pts[1]
    seg = math.dist(a, b) or 1.0
    ex, ey = (b[0] - a[0]) / seg, (b[1] - a[1]) / seg
    nx, ny = -ey, ex
    cx, cy = poly.centroid
    if (cx - a[0]) * nx + (cy - a[1]) * ny < 0:
        nx, ny = -nx, -ny
    return (a, (nx, ny))


def _shift_from_corners(poly: Polygon, p: Vec2, min_gap: float) -> Vec2 | None:
    """Nokta bir koseden yakin ise, en yakin kenar uzerinde ileri kaydirir."""
    pts = poly.points
    n = len(pts)
    for i in range(n):
        v = pts[i]
        if math.dist(p, v) < min_gap:
            # en yakin iki kenardan biri uzerinde ileri kay
            prev = pts[(i - 1) % n]
            nxt = pts[(i + 1) % n]
            best = None
            best_d = 1e18
            for a, b in ((prev, v), (v, nxt)):
                seg = math.dist(a, b)
                if seg < 1e-12:
                    continue
                # p'nin a->b parametresi
                t = ((p[0] - a[0]) * (b[0] - a[0]) + (p[1] - a[1]) * (b[1] - a[1])) / (seg * seg)
                t = max(0.0, min(1.0, t))
                proj = (a[0] + (b[0] - a[0]) * t, a[1] + (b[1] - a[1]) * t)
                d = math.dist(p, proj)
                if d < best_d:
                    best_d = d
                    best = (a, b, seg, t)
            if best is None:
                continue
            a, b, seg, t = best
            # koseden itibaren min_gap kadar uzaklastir
            direction = 1 if (a == v) else -1  # v'den uzaklas
            # v'nin kenar uzerindeki parametresi
            tv = 0.0 if a == v else 1.0
            new_t = tv + direction * (min_gap / seg)
            if 0.0 <= new_t <= 1.0:
                return (a[0] + (b[0] - a[0]) * new_t, a[1] + (b[1] - a[1]) * new_t)
            return None
    return None
