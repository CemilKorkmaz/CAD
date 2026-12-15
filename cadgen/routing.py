"""Baglanti cizgileri: panodan cihazlara minimum aciklama agaci (MST) + dik yol."""
from __future__ import annotations

import math
from dataclasses import dataclass

from .geometry import Vec2


@dataclass
class Route:
    """Bir cihazin panoya giden dik yol segmentleri."""
    points: list[Vec2]  # ilk nokta pano, son nokta cihaz

    @property
    def length(self) -> float:
        return sum(math.dist(self.points[i], self.points[i + 1])
                   for i in range(len(self.points) - 1))


def _elbow(a: Vec2, b: Vec2) -> list[Vec2]:
    """a'dan b'ye dik iki segmentli yol (yatay/dikey onceligi kisa kola gore)."""
    if abs(a[0] - b[0]) < 1e-9 or abs(a[1] - b[1]) < 1e-9:
        return [a, b]
    dx = abs(b[0] - a[0])
    dy = abs(b[1] - a[1])
    if dx >= dy:
        mid = (b[0], a[1])  # once yatay
    else:
        mid = (a[0], b[1])  # once dikey
    return [a, mid, b]


def build_routes(panel: Vec2, devices: list[Vec2]) -> list[Route]:
    """Prim benzeri MST: her cihaz en yakin bagli noktaya dik yolla baglanir."""
    if not devices:
        return []
    nodes: list[Vec2] = [panel] + list(devices)
    connected = {0}
    routes: list[Route] = []
    remaining = set(range(1, len(nodes)))
    while remaining:
        best_i = -1
        best_j = -1
        best_d = float("inf")
        for i in connected:
            for j in remaining:
                d = math.dist(nodes[i], nodes[j])
                if d < best_d:
                    best_d = d
                    best_i, best_j = i, j
        pts = _elbow(nodes[best_i], nodes[best_j])
        routes.append(Route(points=pts))
        connected.add(best_j)
        remaining.discard(best_j)
    return routes


def total_length(routes: list[Route]) -> float:
    return sum(r.length for r in routes)
