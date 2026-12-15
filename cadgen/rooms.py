"""Mimari analiz: oda tespiti (kapali cokgen + oda etiketi)."""
from __future__ import annotations

import math
import re
from dataclasses import dataclass, field

import ezdxf

from .geometry import Polygon, Vec2

# Oda etiketlerinden oda tipi cikarma (Turkce oncelikli; duzenlenebilir)
ROOM_TYPE_KEYWORDS: dict[str, list[str]] = {
    "yatak": ["yatak odası", "yatak odasi", "yatak"],
    "cocuk": ["çocuk odası", "cocuk odasi", "çocuk", "cocuk"],
    "ebveyn": ["ebeveyn", "ebeveyn banyo"],
    "banyo": ["banyo", "duş", "dus"],
    "wc": ["wc", "tuvalet"],
    "mutfak": ["mutfak", "itchen"],
    "salon": ["salon", "oturma", "living", "mutfak salon", "oturma odası"],
    "yemek": ["yemek odası", "yemek odasi", "yemek"],
    "giris": ["giriş", "giris", "antre", "hol giriş"],
    "koridor": ["koridor", "koridor", "geçit", "gecit", "holl", "hol"],
    "ofis": ["ofis", "çalışma odası", "calisma odasi", "study"],
    "toplanti": ["toplantı", "toplanti", "meeting"],
    "depo": ["depo", "kiler", "store"],
    "camaşıri": ["çamaşır", "camasir"],
    "balkon": ["balkon", "teras"],
    "merdiven": ["merdiven", "sahnis", "şaft"],
    "pano": ["pano", "elektrik odası", "elektrik odasi", "güç odası", "guc odasi"],
    "depo_makine": ["makine odası", "makine odasi", "kazan", "klima", "jeneratör"],
}


@dataclass
class Room:
    """Tespit edilen bir oda."""
    polygon: Polygon
    label: str = ""
    room_type: str = "bilinmeyen"
    layer: str = ""
    source: str = "polyline"  # polyline | circle | hatch

    @property
    def area(self) -> float:
        return self.polygon.area

    @property
    def centroid(self) -> Vec2:
        return self.polygon.centroid

    @property
    def name(self) -> str:
        return self.label or self.room_type


def normalize_label(text: str) -> str:
    """Etiketi temizler: cok satir, alan yazimlari ('12.5 m2') ve numerik ekler."""
    t = " ".join(text.split())
    # alan / olcu ifadelerini at
    t = re.sub(r"\d+[.,]?\d*\s*(m2|m²|m³|m3|mt|m|cm|mm)", " ", t, flags=re.IGNORECASE)
    # parantez ici notlar
    t = re.sub(r"\([^)]*\)", " ", t)
    t = t.strip(" -–:,.;")
    return t


def infer_room_type(label: str) -> str:
    low = normalize_label(label).lower()
    if not low:
        return "bilinmeyen"
    # en uzun eslesen anahtari sec (daha ozel tip oncelikli)
    best = "bilinmeyen"
    best_len = 0
    for rtype, kws in ROOM_TYPE_KEYWORDS.items():
        for kw in kws:
            if kw in low and len(kw) > best_len:
                best = rtype
                best_len = len(kw)
    return best


def _entity_points(e) -> list[Vec2] | None:
    """Varliktan kapali cokgen noktalari cikarir."""
    dxftype = e.dxftype()
    try:
        if dxftype == "LWPOLYLINE" and e.closed:
            return [(p[0], p[1]) for p in e.get_points("xy")]
        if dxftype == "POLYLINE" and e.is_closed:
            return [(v.dxf.location.x, v.dxf.location.y) for v in e.vertices]
        if dxftype == "CIRCLE":
            cx, cy = e.dxf.center.x, e.dxf.center.y
            r = e.dxf.radius
            n = 16
            return [
                (cx + r * math.cos(2 * math.pi * i / n), cy + r * math.sin(2 * math.pi * i / n))
                for i in range(n)
            ]
    except Exception:
        return None
    return None


def _text_position(e) -> Vec2:
    if e.dxftype() == "TEXT":
        return (e.dxf.insert.x, e.dxf.insert.y)
    if e.dxftype() == "MTEXT":
        return (e.dxf.insert.x, e.dxf.insert.y)
    if e.dxftype() == "ATTRIB":
        return (e.dxf.insert.x, e.dxf.insert.y)
    return (0.0, 0.0)


def _text_content(e) -> str:
    if e.dxftype() == "MTEXT":
        # format kodlarini temizle
        txt = e.text
        txt = re.sub(r"\\[A-Za-z][^;]*;", "", txt)
        txt = txt.replace("{", "").replace("}", "")
        return txt
    return e.dxf.text or ""


def detect_rooms(doc: ezdxf.document.Drawing,
                 min_area: float = 0.5,
                 max_area: float = 10_000.0,
                 candidate_layers: set[str] | None = None) -> list[Room]:
    """Modelspace'ten oda cokgenlerini ve etiketlerini tespit eder.

    - Kapali LWPOLYLINE / POLYLINE / CIRCLE aday oda sinirlaridir.
    - TEXT / MTEXT etiketleri cokgen icindeyse oda adi olur.
    - candidate_layers verilirse sadece o katmanlar taranir (elle filtre).
    """
    msp = doc.modelspace()

    polys: list[tuple[list[Vec2], str]] = []
    texts: list[tuple[Vec2, str, str]] = []

    for e in msp:
        try:
            layer = e.dxf.layer
        except Exception:
            layer = "0"
        if candidate_layers is not None and layer not in candidate_layers:
            continue
        t = e.dxftype()
        if t in ("LWPOLYLINE", "POLYLINE", "CIRCLE"):
            pts = _entity_points(e)
            if pts is not None:
                polys.append((pts, layer))
        elif t in ("TEXT", "MTEXT"):
            content = _text_content(e).strip()
            if content:
                texts.append((_text_position(e), content, layer))

    cands: list[tuple[Polygon, str]] = []
    for pts, layer in polys:
        try:
            poly = Polygon(pts)
        except ValueError:
            continue
        if min_area <= poly.area <= max_area:
            cands.append((poly, layer))

    if not cands:
        return []

    # Her etiket, onu icinde barindiran EN KUCUK cokgene atanir (ic ice oda dogrulugu)
    labels: dict[int, tuple[str, int]] = {}
    for ti, (pos, content, _tlayer) in enumerate(texts):
        norm = normalize_label(content)
        if not norm or (len(norm) <= 2 and norm.isdigit()):
            continue
        best_j = -1
        best_area = float("inf")
        for j, (poly, _layer) in enumerate(cands):
            if poly.contains(pos) and poly.area < best_area:
                best_area = poly.area
                best_j = j
        if best_j >= 0 and best_j not in labels:
            labels[best_j] = (content, ti)

    # Bina dis hatlari: icinde >=2 baska cokgenin merkezi olanlar elenir
    kept: list[int] = []
    for j, (poly, _layer) in enumerate(cands):
        inner = 0
        for k, (other, _l2) in enumerate(cands):
            if k == j:
                continue
            if poly.contains(other.centroid) and other.area <= poly.area:
                inner += 1
        if inner < 2 or len(cands) == 1:
            kept.append(j)

    rooms: list[Room] = []
    for j in kept:
        poly, layer = cands[j]
        content = labels.get(j, ("", -1))[0]
        rtype = infer_room_type(content)
        rooms.append(Room(polygon=poly, label=normalize_label(content),
                          room_type=rtype, layer=layer))
    return rooms


def find_rooms_by_type(rooms: list[Room], room_type: str) -> list[Room]:
    return [r for r in rooms if r.room_type == room_type]
