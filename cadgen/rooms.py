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
    "giris": ["giriş", "giris", "antre", "hol giriş", "lobi"],
    "koridor": ["koridor", "koridor", "geçit", "gecit", "holl", "hol"],
    "ofis": ["ofis", "çalışma odası", "calisma odasi", "study"],
    "toplanti": ["toplantı", "toplanti", "meeting"],
    "depo": ["depo", "kiler", "store"],
    "camaşıri": ["çamaşır", "camasir"],
    "balkon": ["balkon", "teras"],
    "merdiven": ["merdiven", "sahnis", "şaft"],
    "pano": ["pano", "elektrik odası", "elektrik odasi", "güç odası", "guc odasi"],
    "depo_makine": ["makine odası", "makine odasi", "kazan", "klima",
                    "jeneratör", "jenerator", "trafo", "soğutma", "sogutma",
                    "üretim", "uretim", "hatti", "üretim hattı", "uretim hatt",
                    "sterilizasyon", "kalıp", "kalip", "eritme", "paketleme",
                    "kırıntı", "kirinti", "besleme", "sıvı hammadde",
                    "sivi hammadde", "rüzgarlık", "ruzgarlik"],
    # İngilizce / AAC-Revit etiketleri (Türkiye'deki uluslararası ofis çıktıları)
    "bedroom_en": ["bedroom", "bed room", "bed"],
    "bath_en": ["bathroom", "bath", "toilet", "wc", "shower"],
    "kitchen_en": ["kitchen", "cook"],
    "living_en": ["living", "lounge", "family room", "sitting"],
    "office_en": ["office", "study room", "work"],
    "corridor_en": ["corridor", "hallway", "hall", "lobby", "foyer", "circulation"],
    "meeting_en": ["meeting", "conference"],
    "storage_en": ["storage", "store room", "archive", "shelf"],
    "wc_en": ["wc", "restroom", "toilet"],
    "balcony_en": ["balcony", "terrace"],
    "stair_en": ["stair", "ramp", "rampa"],
    "otopark": ["otopark", "park", "garage", "araç", "arac"],
    "mahalle": ["mahal", "mahall"],
    "güvenlik": ["güvenlik", "guvenlik"],
    "misafir": ["misafirhane", "misafir"],
}

# İngilizce anahtar kelimeleri Türkçe oda tiplerine eşler (tek tip tutmak icin)
_EN_TO_TR: dict[str, str] = {
    "bedroom_en": "yatak",
    "bath_en": "banyo",
    "kitchen_en": "mutfak",
    "living_en": "salon",
    "office_en": "ofis",
    "corridor_en": "koridor",
    "meeting_en": "toplanti",
    "storage_en": "depo",
    "wc_en": "wc",
    "balcony_en": "balkon",
    "stair_en": "merdiven",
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


def tr_lower(text: str) -> str:
    """Esleme icin tek tip kucuk harf.

    Python lower() 'İ' -> 'i̇' (birlesik isaret) yapar ve 'KORİDOR'
    artik 'koridor' olarak eslesmez. 'İ' ve 'I' de ikisi 'i' yapilir;
    boylece PRIZ/PRİZ, KORİDOR/KORIDOR, OFİS/OFIS hepsi ayni anahtar
    altinda toplanir.
    """
    return (text or "").replace("İ", "i").replace("I", "i").lower()


def infer_room_type(label: str) -> str:
    low = tr_lower(normalize_label(label))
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
    return _EN_TO_TR.get(best, best)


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


# Blok attribute'larindaki oda adi etiketleri (BIM/AAC arsivler)
ROOM_LABEL_ATTR_TAGS = (
    "MAHAL", "ROOM", "ROOM_NAME", "ROOMNAME", "SPACE", "SPACE_NAME",
    "ODA", "ODA_ADI", "ODA ADI", "NAME", "AREA_NAME", "MAHAL_ADI",
)
# Oda siniri olmayan katmanlar (izleyici, malzeme, mobilya, sembol, otul ...)
NONROOM_LAYER_PATTERNS = (
    "trace", "hatch", "mat_", "furn", "symbol", "clad", "glass", "level",
    "note", "notlar", "axis", "dim", "elev", "env", "str_", "rail",
    "frame", "guide", "layout", "revision", "dos", "00_",
)
# Oda olmayan etiketler (aciklik, delik, iz, not, kesit ...)
NONROOM_LABEL_PATTERNS = (
    "delik", "delı", "hole", "opening", "açıklık", "aciklik", "boşluk",
    "bosluk", "duct", "baca", "tavan", "döşeme", "doseme", "kanal",
    "shaft", "kapak", "adım taş", "adim tas", "kantar", "izi", "not",
    "note", "kesit", "section", "trace", "çizgi", "cizgi",
)


def _is_nonroom_layer(layer: str) -> bool:
    low = tr_lower(layer)
    if not low or low in ("0", "defpoints"):
        return False
    return any(pat in low for pat in NONROOM_LAYER_PATTERNS)


def _is_nonroom_label(text: str) -> bool:
    low = tr_lower(normalize_label(text))
    if not low:
        return False
    return any(pat in low for pat in NONROOM_LABEL_PATTERNS)


def _attrib_area(e) -> float | None:
    """INSERT icindeki alan attribute'undan m2 degeri."""
    for a in getattr(e, "attribs", []) or []:
        tag = (a.dxf.tag or "").upper()
        if tag in ("M2", "M²", "M3", "M³", "AREA", "ALAN"):
            txt = (a.dxf.text or "").strip()
            m = re.search(r"(\d+(?:[.,]\d+)?)", txt)
            if m:
                try:
                    return float(m.group(1).replace(",", "."))
                except Exception:
                    return None
    return None


def _block_labels(msp) -> list[tuple[Vec2, str, float | None]]:
    """Blok attribute'li oda etiketleri (AAC/Revit 'mahal' gibi)."""
    out: list[tuple[Vec2, str, float | None]] = []
    for e in msp:
        try:
            if e.dxftype() != "INSERT":
                continue
            attribs = list(getattr(e, "attribs", []) or [])
        except Exception:
            continue
        name = ""
        area = None
        for a in attribs:
            tag = (a.dxf.tag or "").upper()
            txt = (a.dxf.text or "").strip()
            if not txt:
                continue
            if tag in ROOM_LABEL_ATTR_TAGS and not name:
                name = txt
            if tag in ("M2", "M²", "M3", "M³", "AREA", "ALAN") and area is None:
                m = re.search(r"(\d+(?:[.,]\d+)?)", txt)
                if m:
                    try:
                        area = float(m.group(1).replace(",", "."))
                    except Exception:
                        area = None
        if not name:
            continue
        pos = None
        for a in attribs:
            if (a.dxf.tag or "").upper() in ROOM_LABEL_ATTR_TAGS:
                try:
                    ax, ay = a.dxf.insert.x, a.dxf.insert.y
                    # bazi yazılımlar attrib konumunu guncellemez (0,0 kalir);
                    # o durumda blogun yerlesim noktasi kullanilir
                    if abs(ax) > 1e-9 or abs(ay) > 1e-9:
                        pos = (ax, ay)
                except Exception:
                    pos = None
                break
        if pos is None:
            try:
                pos = (e.dxf.insert.x, e.dxf.insert.y)
            except Exception:
                continue
        out.append((pos, name, area))
    return out


def _text_labels(msp) -> list[tuple[Vec2, str, float | None]]:
    """TEXT/MTEXT/ATTRIB etiketleri (geleneksel CAD oda adlari)."""
    out: list[tuple[Vec2, str, float | None]] = []
    for e in msp:
        try:
            if e.dxftype() not in ("TEXT", "MTEXT", "ATTRIB"):
                continue
            content = normalize_label(_text_content(e))
            if not content or (len(content) <= 2 and content.isdigit()):
                continue
            if _is_nonroom_label(content):
                continue
            out.append((_text_position(e), content, None))
        except Exception:
            continue
    return out


def detect_rooms(doc: ezdxf.document.Drawing,
                 min_area: float = 0.5,
                 max_area: float = 10_000.0,
                 candidate_layers: set[str] | None = None,
                 area_scale: float = 1.0) -> list[Room]:
    """Modelspace'ten oda cokgenlerini ve etiketlerini tespit eder.

    - Oda etiketi once blok attribute'larindan (AAC/Revit 'mahal' gibi)
      okunur; yoksa TEXT/MTEXT'e gecilir.
    - Kapali LWPOLYLINE / POLYLINE / CIRCLE aday oda sinirlaridir; izleyici,
      malzeme, mobilya ve sembol katmanlari ile aciklik/delik etiketleri
      elenir.
    - Etiketi olmayan cokgenler (dis kabuk, kolon, mobilya) oda sayilmaz.
    - candidate_layers verilirse sadece o katmanlar taranir (elle filtre).
    """
    msp = doc.modelspace()

    # --- etiketler ---
    labels = _block_labels(msp)
    label_kind = "block"
    if not labels:
        labels = _text_labels(msp)
        label_kind = "text"

    # --- aday cokgenler ---
    polys: list[tuple[list[Vec2], str]] = []
    for e in msp:
        try:
            layer = e.dxf.layer
        except Exception:
            layer = "0"
        if candidate_layers is not None and layer not in candidate_layers:
            continue
        if _is_nonroom_layer(layer):
            continue
        t = e.dxftype()
        if t in ("LWPOLYLINE", "POLYLINE", "CIRCLE"):
            pts = _entity_points(e)
            if pts is not None:
                polys.append((pts, layer))

    # min_area/max_area metrekare cinsindendir; cizim birimine cevir
    k = float(area_scale) ** 2 if area_scale else 1.0
    mn = min_area / k
    mx = max_area / k
    cands: list[tuple[Polygon, str]] = []
    for pts, layer in polys:
        try:
            poly = Polygon(pts)
        except ValueError:
            continue
        if mn <= poly.area <= mx:
            cands.append((poly, layer))

    if not cands:
        return _rooms_from_labels_only(labels, area_scale)

    # uzamsal indeks: etiket/kabuk testleri icin aday odalari daraltir
    grid = _Grid([p.bbox for p, _layer in cands],
                areas=[p.area for p, _layer in cands])

    # Her etiket, onu icinde barindiran EN KUCUK cokgene atanir
    labels_by_poly: dict[int, tuple[str, int]] = {}
    used: set[int] = set()
    for li, (pos, content, _area) in enumerate(labels):
        if _is_nonroom_label(content):
            continue
        best_j = -1
        best_area = float("inf")
        for j in grid.candidates(pos):
            poly = cands[j][0]
            if poly.contains(pos) and poly.area < best_area:
                best_area = poly.area
                best_j = j
        if best_j >= 0 and best_j not in labels_by_poly:
            labels_by_poly[best_j] = (content, li)
            used.add(li)

    # Bina dis hatlari: icinde >=2 baska cokgenin merkezi olanlar elenir
    centroids = [p.centroid for p, _layer in cands]
    inner_counts = [0] * len(cands)
    for k2, c in enumerate(centroids):
        for j in grid.candidates(c):
            if j == k2:
                continue
            poly = cands[j][0]
            if poly.contains(c) and cands[k2][0].area <= poly.area:
                inner_counts[j] += 1
    kept = [j for j in range(len(cands))
            if inner_counts[j] < 2 or len(cands) == 1]

    rooms: list[Room] = []
    matched: set[int] = set()
    for j in kept:
        poly, layer = cands[j]
        content = labels_by_poly.get(j)
        if content is None:
            # etiketsiz cokgen: ogrenme sirasinda kopuk/kemik geometri olur;
            # etiket yoksa oda sayilmaz (ozellikle katman filresi guvenli)
            if not labels:
                rooms.append(Room(polygon=poly, label="", room_type="bilinmeyen",
                                  layer=layer, source="polyline"))
            continue
        name, li = content
        matched.add(li)
        rooms.append(Room(polygon=poly, label=normalize_label(name),
                          room_type=infer_room_type(name), layer=layer,
                          source="polyline"))
    # bogçada olmayan etiketler icin alan bazli yedek oda (gercek sinir yoksa)
    if len(rooms) < len(labels) * 0.5:
        rooms = rooms + _rooms_from_labels_only(
            [lb for li, lb in enumerate(labels) if li not in matched],
            area_scale)
    return rooms


def _rooms_from_labels_only(labels, area_scale: float) -> list[Room]:
    """Etiket noktasi + alandan yedek oda (cizimde kapali oda siniri yoksa)."""
    scale = float(area_scale) if area_scale else 1.0
    known = [a for _p, _n, a in labels if a and a > 0]
    ref = sorted(known)[len(known) // 2] if known else 9.0
    rooms: list[Room] = []
    for pos, name, area in labels:
        if _is_nonroom_label(name):
            continue
        m2 = float(area) if area and area > 0 else ref
        side = math.sqrt(max(m2, 1.0)) / scale
        half = side / 2.0
        poly = Polygon([(pos[0] - half, pos[1] - half),
                        (pos[0] + half, pos[1] - half),
                        (pos[0] + half, pos[1] + half),
                        (pos[0] - half, pos[1] + half)])
        rooms.append(Room(polygon=poly, label=normalize_label(name),
                          room_type=infer_room_type(name), layer="",
                          source="label"))
    return rooms


def find_rooms_by_type(rooms: list[Room], room_type: str) -> list[Room]:
    return [r for r in rooms if r.room_type == room_type]


# ---------------------------------------------------------------------------
# Uzamsal indeks ve tek gecisli varlik dagitimi
#
# Buyuk projelerde (onbinlerce cizim ogesi) "her oda icin butun modelspace'i
# taramak" O(oda x oge) olur ve saatler surer. Bunun yerine odalarin
# sinir kutularindan bir ızgara (grid) kurulur; her oge yalnizca kendi
# hucredeki/komsu hucedeki odalara sinir kutusu + ic test ile dagitilir.
# ---------------------------------------------------------------------------

class _Grid:
    """Oda sinir kutulari icin uniform ızgara (hizli aday secimi)."""

    def __init__(self, boxes: list[tuple[float, float, float, float]],
                 areas: list[float] | None = None, cell: float | None = None):
        # Hucre boyutu verilmezse kapsama alaninin goreseceli olmasi saglanir:
        # aksi halde mm cinsinden cizimlerde (25 mm hucre) milyonlarca hucre
        # olusur ve program cok yavaslar.
        if cell is None:
            dims = [max(x1 - x0, y1 - y0)
                    for (x0, y0, x1, y1) in boxes if x1 > x0 and y1 > y0]
            maks = max(dims) if dims else 1000.0
            cell = maks / 50.0
        self.cell = max(cell, 1.0)
        self.map: dict[tuple[int, int], list[int]] = {}
        # alana gore kucukten buyuge sırala: ic ice odalarda en ozel (en
        # kucuk) oda once eslesir.
        order = list(range(len(boxes)))
        if areas:
            order.sort(key=lambda i: areas[i])
        for i in order:
            x0, y0, x1, y1 = boxes[i]
            gx0, gx1 = int(x0 // self.cell), int(x1 // self.cell)
            gy0, gy1 = int(y0 // self.cell), int(y1 // self.cell)
            for gx in range(gx0, gx1 + 1):
                for gy in range(gy0, gy1 + 1):
                    self.map.setdefault((gx, gy), []).append(i)

    def candidates(self, p: Vec2) -> list[int]:
        """p noktasini sinir kutusu icinde barindiran aday indeksler."""
        gx, gy = int(p[0] // self.cell), int(p[1] // self.cell)
        out: list[int] = []
        for dx in (-1, 0, 1):
            for dy in (-1, 0, 1):
                out.extend(self.map.get((gx + dx, gy + dy), ()))
        # tekrarlari ve boslugu kaldir
        seen: dict[int, None] = {}
        for i in out:
            seen.setdefault(i, None)
        return list(seen)


def _entity_position(e) -> Vec2 | None:
    """Varligin yerlesim noktasi (INSERT/POINT/LWPOLYLINE/LINE/CIRCLE/ARC/...)."""
    op = e.dxftype()
    try:
        if op == "INSERT":
            return (e.dxf.insert.x, e.dxf.insert.y)
        if op == "POINT":
            return (e.dxf.location.x, e.dxf.location.y)
        if op in ("CIRCLE", "ARC"):
            return (e.dxf.center.x, e.dxf.center.y)
        if op == "LWPOLYLINE":
            pts = list(e.get_points("xy"))
            return (pts[0][0], pts[0][1]) if pts else None
        if op == "LINE":
            return (e.dxf.start.x, e.dxf.start.y)
        if op in ("TEXT", "MTEXT", "ATTRIB"):
            return _text_position(e)
    except Exception:
        return None
    return None


def assign_entities(rooms: list[Room], doc) -> dict[int, list]:
    """Modelspace'teki varliklari odalara tek geciste dagitir.

    Donus: {oda_indeksi: [varlik, ...]}. Varlık birden fazla odaya dusebilir
    (ic ice alanlar); ilk eslesen alinir.
    """
    from collections import defaultdict

    if not rooms:
        return {}
    grid = _Grid([r.polygon.bbox for r in rooms],
                areas=[r.polygon.area for r in rooms])
    msp = doc.modelspace()
    out: dict[int, list] = defaultdict(list)
    for e in msp:
        pos = _entity_position(e)
        if pos is None:
            continue
        for ri in grid.candidates(pos):
            if rooms[ri].polygon.contains(pos):
                out[ri].append(e)
                break
    return out
