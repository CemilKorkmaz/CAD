"""Referans projeden ogrenme: katman -> disiplin eslemesi, oda tipi -> cihaz
sayisi orneklemi ve ogrenilen katmanlardaki blok/sembol adlari.

Bu modul yalnizca *istatistik* toplar; nihai karar kural tablosuna yansir ve
kullanici tarafindan duzenlenebilir.
"""
from __future__ import annotations

import math
from collections import Counter, defaultdict
from dataclasses import dataclass, field
from typing import Iterable

from .rooms import Room, detect_rooms
from .rules import Rules, default_rules, resolve_count

# Disiplin adlari -> muhtemel katman anahtar kelimeleri (ogrenmede puanlama)
LAYER_KEYWORDS: dict[str, list[str]] = {
    "priz": ["priz", "prizler", "soket"],
    "data": ["data", "veri", "network", "rj45"],
    "yangin": ["yangin", "yangın", "fire", "dedektor", "fa"],
    "anons": ["anons", "ses", "speaker", "hoparlor", "hoparlör"],
    "aydinlatma": ["aydinlatma", "aydınlatma", "lighting", "armatur", "lamba"],
    "cctv": ["cctv", "kamera", "camera", "guvenlik", "güvenlik"],
    "zayif": ["zayif", "zayıf", "weak", "telefon", "interkom", "tv"],
    "mimar": ["mimar", "mimari", "arch", "duvar", "wall", "kapi", "pencere"],
}

PANEL_LAYER_KEYWORDS: dict[str, list[str]] = {
    "priz": ["pano", "panel", "panosu"],
    "data": ["rack", "nvr", "pano"],
    "yangin": ["pano", "fa", "farp"],
    "anons": ["amfi", "pano", "rack"],
    "aydinlatma": ["pano", "panel"],
    "cctv": ["nvr", "pano", "rack"],
    "zayif": ["pano", "panel"],
}


@dataclass
class DeviceStats:
    """Bir oda tipi icin tek bir cihaz turunun ogrenilen dagilimi."""
    type_key: str
    block_name: str | None
    counts: dict[str, list[int]] = field(default_factory=lambda: defaultdict(list))
    rotations: list[float] = field(default_factory=list)

    @property
    def global_avg(self) -> float:
        vals = [c for lst in self.counts.values() for c in lst]
        return sum(vals) / len(vals) if vals else 0.0

    def room_avg(self, room_type: str, default_room: str = "*") -> float:
        if room_type in self.counts and self.counts[room_type]:
            v = self.counts[room_type]
            return sum(v) / len(v)
        if default_room in self.counts and self.counts[default_room]:
            v = self.counts[default_room]
            return sum(v) / len(v)
        return self.global_avg


@dataclass
class LearnResult:
    """Ogrenme sonucu: katman eslemesi, oda/alan istatistikleri, blok secenekleri."""
    layer_map: dict[str, str] = field(default_factory=dict)  # katman -> disiplin
    panel_layers: dict[str, str] = field(default_factory=dict)  # disiplin -> katman
    device_stats: dict[str, dict[str, DeviceStats]] = field(default_factory=dict)
    symbol_blocks: dict[str, list[str]] = field(default_factory=dict)  # disiplin -> blok adlari
    panel_symbols: dict[str, str] = field(default_factory=dict)  # disiplin -> pano blogu
    room_type_hint: dict[str, str] = field(default_factory=dict)  # etiket -> disiplin
    unit_scale: float = 1.0  # cizim birimi -> metre donusumu (orn. mm icin 0.001)
    rooms: list[Room] = field(default_factory=list)

    def summary_lines(self) -> list[str]:
        lines = ["OGRENME SONUCU", "-" * 40]
        lines.append("Katman -> disiplin eslemesi:")
        for lyr, disc in sorted(self.layer_map.items()):
            lines.append(f"  {lyr} -> {disc}")
        lines.append("Disiplin -> pano katmani:")
        for d, lyr in sorted(self.panel_layers.items()):
            lines.append(f"  {d} -> {lyr}")
        lines.append("Cihaz dagilimlari (oda tipi basina ortalama adet):")
        for disc, stats in self.device_stats.items():
            for type_key, st in stats.items():
                parts = []
                for rt, vals in sorted(st.counts.items()):
                    avg = sum(vals) / len(vals)
                    parts.append(f"{rt}={avg:.1f}({len(vals)})")
                lines.append(f"  [{disc}] {st.type_key} ({st.block_name or '?'}): " + ", ".join(parts))
        if self.panel_symbols:
            lines.append("Ogrenilen pano bloklari:")
            for d, b in sorted(self.panel_symbols.items()):
                lines.append(f"  {d}: {b}")
        if self.symbol_blocks:
            lines.append("Ogrenilen sembol bloklari:")
            for disc, blocks in self.symbol_blocks.items():
                lines.append(f"  {disc}: {', '.join(sorted(set(blocks))[:8])}")
        return lines


def _score_layer(name: str, keywords: list[str]) -> int:
    low = name.lower()
    return sum(2 if kw in low else 0 for kw in keywords)


def learn_layers(doc, rules: Rules | None = None) -> tuple[dict[str, str], dict[str, str]]:
    """Tum katmanlari disiplinlere esler; pano katmanlarini ayirir."""
    disc_names = [d for d, cfg in (rules or default_rules())["disciplines"].items()
                  if cfg.get("enabled", True)]
    layer_scores: dict[str, dict[str, int]] = {}
    panel_scores: dict[str, dict[str, int]] = {}
    for layer in doc.layers:
        nm = layer.dxf.name
        if nm.upper() in ("0", "DEFPOINTS", "ODA_", "VIEWPORT"):
            continue
        sc = {d: _score_layer(nm, LAYER_KEYWORDS.get(d, [])) for d in disc_names}
        layer_scores[nm] = sc
        pc = {d: _score_layer(nm, PANEL_LAYER_KEYWORDS.get(d, [])) for d in disc_names}
        panel_scores[nm] = pc
    # pano adayi olan katmanlar cihaz katmani adayi olamaz
    panel_cands = {nm for nm in layer_scores
                   if any(panel_scores[nm][d] > 0 for d in disc_names)}
    # her disipline en yuksek puanli katmani ver (cakisma: buyuk puana sahip olan alir)
    assigned: dict[str, str] = {}
    for d in disc_names:
        cands = [nm for nm in layer_scores
                 if layer_scores[nm][d] > 0 and nm not in panel_cands]
        if not cands:
            continue
        best = max(cands, key=lambda nm: layer_scores[nm][d])
        if layer_scores[best][d] > 0:
            assigned[d] = best
    # ayni katman birden fazla disipline verilemez; puan farki olan alir
    counts = Counter(assigned.values())
    for lyr, _c in counts.items():
        if _c > 1:
            ds = [d for d, l in assigned.items() if l == lyr]
            keep = max(ds, key=lambda d: layer_scores[lyr][d])
            for d in ds:
                if d != keep:
                    alts = [nm for nm in layer_scores
                            if layer_scores[nm][d] > 0 and nm not in assigned.values()]
                    assigned[d] = max(alts, key=lambda nm: layer_scores[nm][d]) if alts else ""
            assigned = {d: l for d, l in assigned.items() if l}
    # pano katmanlari
    panels: dict[str, str] = {}
    for d in disc_names:
        best = max(panel_scores, key=lambda nm: panel_scores[nm][d])
        if panel_scores[best][d] > 0 and best not in panels.values():
            panels[d] = best
        elif panel_scores[best][d] > 0:
            alts = [nm for nm in panel_scores
                    if panel_scores[nm][d] > 0 and nm not in panels.values()]
            if alts:
                panels[d] = max(alts, key=lambda nm: panel_scores[nm][d])
    return assigned, panels


def _insertions_in_room(room: Room, doc) -> list:
    """Odaya ait insertion noktalarini (INSERT veya blok cizimlerini) dondurur."""
    msp = doc.modelspace()
    out = []
    rpoly = room.polygon
    for e in msp:
        op = e.dxftype()
        try:
            if op == "INSERT":
                pos = (e.dxf.insert.x, e.dxf.insert.y)
            elif op in ("CIRCLE", "ARC"):
                pos = (e.dxf.center.x, e.dxf.center.y)
            elif op == "LWPOLYLINE":
                pts = list(e.get_points("xy"))
                if not pts:
                    continue
                pos = pts[0]
            elif op == "LINE":
                pos = (e.dxf.start.x, e.dxf.start.y)
            elif op == "POINT":
                pos = (e.dxf.location.x, e.dxf.location.y)
            else:
                continue
        except Exception:
            continue
        if rpoly.contains(pos):
            out.append(e)
    return out


def learn_reference(doc, rules: Rules | None = None) -> LearnResult:
    """Referans proje uzerinden katman esleme + oda tipi/cihaz dagilimi ogrenir."""
    rules = rules or default_rules()
    res = LearnResult()
    res.layer_map, res.panel_layers = learn_layers(doc, rules)

    # oda algilama
    res.rooms = detect_rooms(doc)
    if not res.rooms:
        return res

    # katman -> disiplin (disiplin->katman mapinin tersi)
    layer_to_disc = {v: k for k, v in res.layer_map.items()}
    msp = doc.modelspace()

    # pano bloklari: pano katmanindaki bloklar taranir (oda sinirina bagli degil)
    for e in msp.query("INSERT"):
        lyr = getattr(e.dxf, "layer", "0")
        for dname, play in res.panel_layers.items():
            if lyr == play:
                res.panel_symbols.setdefault(dname, e.dxf.name)

    # her oda icin: katmanindaki cihaz adetleri (oda basina bir ornek)
    for room in res.rooms:
        counter: Counter = Counter()
        rots: dict[tuple[str, str], list[float]] = defaultdict(list)
        for e in _insertions_in_room(room, doc):
            lyr = getattr(e.dxf, "layer", "0")
            disc = layer_to_disc.get(lyr)
            if not disc:
                continue
            if lyr == res.panel_layers.get(disc):
                continue
            op = e.dxftype()
            key = e.dxf.name if op == "INSERT" else f"_{op}"
            counter[(disc, key)] += 1
            if op == "INSERT":
                try:
                    rots[(disc, key)].append(float(e.dxf.rotation))
                except Exception:
                    pass
        for (disc, key), adet in counter.items():
            st = res.device_stats.setdefault(disc, {}).setdefault(
                key, DeviceStats(type_key=key,
                                 block_name=key if not key.startswith("_") else None))
            st.counts[room.room_type].append(int(adet))
            st.rotations.extend(rots.get((disc, key), []))
            res.symbol_blocks.setdefault(disc, []).append(key)
    return res


def apply_learning(rules: Rules, result: LearnResult,
                   min_rooms: int = 1) -> Rules:
    """Ogrenme sonucunu kural tablosuna uygular.

    - device_stats'tan count_by_room alanlarini gunceller (ogrenilen oda
      tipleri ve genel ortalama).
    - ogrenilen gercek sembol bloklarini ilgili cihaz turlerine ve panoya atar.
    - layer_map/panel_layers katman adlarini gunceller.

    Not: ogrenme otomatik adimdir; elle duzenlenmis tablo kullanicisi
    --no-learn ile ogrenmeyi kapatabilir.
    """
    import copy
    out = copy.deepcopy(rules)
    for disc, stats in result.device_stats.items():
        cfg = out["disciplines"].get(disc)
        if not cfg:
            continue
        # katman eslemeleri
        if disc in result.layer_map:
            cfg["layers"]["device"] = result.layer_map[disc]
        if disc in result.panel_layers:
            cfg["layers"]["panel"] = result.panel_layers[disc]
        # ogrenilen gercek sembol bloklarini disiplinin cihazlarina sira ile ata
        learned_blocks = [st.block_name for st in stats.values()
                          if st.block_name]
        devs = cfg.get("devices", [])
        for i, dev in enumerate(devs):
            if i < len(learned_blocks):
                dev["symbol"] = learned_blocks[i]
            elif learned_blocks and not dev.get("symbol"):
                dev["symbol"] = learned_blocks[0]
        # pano blogu
        if disc in result.panel_symbols:
            cfg.setdefault("panel", {})["symbol"] = result.panel_symbols[disc]
        for dev in devs:
            for type_key, st in stats.items():
                if st.block_name is None:
                    continue
                # oda tipi dagilimini ogrenilenden turet
                if st.counts and len(st.counts) >= min_rooms:
                    cbr = dev.setdefault("count_by_room", {})
                    learned = {}
                    for rt, vals in st.counts.items():
                        if len(vals) >= 1:
                            avg = max(1, round(sum(vals) / len(vals)))
                            learned[rt] = avg
                    if learned:
                        # ogrenilen oda tipleri ekle/guncelle
                        merged = dict(cbr)
                        for rt, v in learned.items():
                            if rt == "bilinmeyen":
                                continue
                            merged[rt] = v
                        # genel kural (*) icin ogrenilen odalarin ortalamasi
                        gen = [v for rt, v in learned.items() if rt != "bilinmeyen"]
                        if gen:
                            merged["*"] = max(1, round(sum(gen) / len(gen)))
                        dev["count_by_room"] = merged
    return out
