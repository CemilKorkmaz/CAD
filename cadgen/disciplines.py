"""Tek disiplin ciktisi olusturma: mimari taban + cihazlar + pano + cizgiler +
etiketler + cizim listesi + gorunenlik ozellikleri.
"""
from __future__ import annotations

import math
from dataclasses import dataclass, field

import ezdxf
from ezdxf.addons.importer import Importer
from ezdxf.enums import TextEntityAlignment

from .geometry import Vec2
from .numbering import make_counter
from .placement import camera_rotation, place_devices
from . import obstacles as obs
from .rooms import Room, detect_rooms
from .routing import Route, build_routes, total_length
from .rules import Rules, resolve_count
from . import regulations
from .schedule import ScheduleData, ScheduleRow, draw_schedule
from .symbols import ensure_symbols

# Referans blogu yoksa varsayilan blok adi
FALLBACK_SYMBOL = {
    "priz_1g": "CAD_PRIZ",
    "data_rj45": "CAD_DATA",
    "dedektor": "CAD_DEDEKTOR",
    "cagri_butonu": "CAD_CAGRI",
    "sesli_uyari": "CAD_SES",
    "hoparlor": "CAD_HOPARLOR",
    "armatur": "CAD_ARMATUR",
    "anahtar": "CAD_ANAHTAR",
    "kamera": "CAD_KAMERA",
    "zayif_nokta": "CAD_ZAYIF",
    "panel": "CAD_PANO",
    "rack": "CAD_RACK",
}


@dataclass
class DisciplinePlan:
    """Bir disiplin icin yerlesim plani."""
    name: str
    title: str
    layers: dict[str, str]
    colors: dict[str, int]
    devices: list[dict] = field(default_factory=list)  # type, pos, room, tag, rotation
    routes: list[Route] = field(default_factory=list)
    panels: list[dict] = field(default_factory=list)  # pos, room, tag
    total_cable_m: float = 0.0
    schedule: ScheduleData | None = None


def _layer_exists(doc, name: str) -> bool:
    try:
        doc.layers.get(name)
        return True
    except Exception:
        return False


def _base_layers(doc, cfg: Rules) -> list[str]:
    """Ciktiya aktarilacak taban katmanlari.

    `base_layers` tanimliysa sadece onlar. Tanimli degilse mimarinin TUM
    katmanlari (mimari plan ciktida gorunmeli); yalnizca DIS Katmanlari ve
    sistem katmanlari haric tutulur. Kullanici `base_layers` ile sinir
    layabilir.
    """
    wanted = cfg.get("base_layers") or []
    if wanted:
        return [l for l in wanted if _layer_exists(doc, l)]
    out = []
    for layer in doc.layers:
        nm = layer.dxf.name
        if nm.upper() in ("0", "DEFPOINTS", "ODA_", "VIEWPORT"):
            continue
        low = nm.lower()
        # disiplin/tabani olmayan yanlislikla karismis katmanlari at
        if low.startswith(("e-", "elektrik", "mep", "dis-")):
            continue
        out.append(nm)
    return out or ["0"]


def _copy_base(src_doc, out_doc, layers: list[str]) -> int:
    """src_doc modelspace'deki secili katmanlardaki varliklari out_doc'a kopyalar.

    Kopyalanan varlik sayisi dondurulur.
    """
    if not layers:
        layers = ["0"]
    keep = set(layers)
    # katmanlari olustur
    for lname in layers:
        if not _layer_exists(out_doc, lname):
            out_doc.layers.add(lname)
    # Importer ile varlik kopyalama
    src_msp = src_doc.modelspace()
    ents = [e for e in src_msp if getattr(e.dxf, "layer", "0") in keep]
    if not ents:
        return 0
    importer = Importer(src_doc, out_doc)
    # Importer entity listesi almaz; tek tek import_entity kullan
    for e in ents:
        try:
            importer.import_entity(e, out_doc.modelspace())
        except Exception:
            continue
    try:
        importer.finalize()
    except Exception:
        pass
    return len(ents)


def _find_panel_room(rooms: list[Room], cfg_panel: dict, poly_hint: Room | None = None) -> Room | None:
    rt_pref = cfg_panel.get("room_types") or []
    lc = [k.lower() for k in (cfg_panel.get("label_contains") or [])]
    # 1) etiket icerigi
    for r in rooms:
        low = r.label.lower()
        if any(k in low for k in lc):
            return r
    # 2) oda tipi tercihi
    for rt in rt_pref:
        for r in rooms:
            if r.room_type == rt:
                return r
    # 3) fallback oda tipleri
    for rt in cfg_panel.get("fallback_room_types") or []:
        for r in rooms:
            if r.room_type == rt:
                return r
    # 4) en buyuk oda
    if rooms:
        return max(rooms, key=lambda r: r.polygon.area)
    return None


def build_discipline(src_doc, out_doc, disc_name: str, cfg: Rules,
                     overrides: dict | None = None,
                     ref_doc=None,
                     rooms: list | None = None,
                     symbol_lib=None) -> DisciplinePlan:
    """Tek disiplin ciktisini olusturur.

    src_doc: mimari (bos) proje; out_doc: bu disipline ait yeni cizim.
    ref_doc: opsiyonel referans proje — ogrenilen sembol bloklari buradan
    out_doc'a aktarilir (böylece ornekteki gercek semboller korunur).
    """
    dc = cfg["disciplines"][disc_name]
    ov = overrides or {}
    # metre tanimli sabitleri cizim birimine cevir (mm icin 1000)
    u = float(cfg.get("_draw_per_m", 1.0) or 1.0)
    layers = dict(dc.get("layers", {}))
    colors = dict(dc.get("colors", {}))
    # kural tablosundan gelen degisiklikler (ogrenme/disiplin bazli)
    for k, v in (ov.get("layers") or {}).items():
        layers[k] = v
    for k, v in (ov.get("colors") or {}).items():
        colors[k] = v
    # layer yoksa varsayilan ada dus
    for key in ("device", "cable", "panel", "text", "switch"):
        if key in layers and not _layer_exists(out_doc, layers[key]):
            out_doc.layers.add(layers[key])
            if key in colors:
                try:
                    out_doc.layers.get(layers[key]).dxf.color = colors[key]
                except Exception:
                    pass
        elif key not in layers:
            layers[key] = disc_name.upper()
            out_doc.layers.add(layers[key])

    plan = DisciplinePlan(
        name=disc_name,
        title=dc.get("title", disc_name.upper()),
        layers=layers,
        colors=colors,
    )

    # taban mimari kopyalama
    base_layers = _base_layers(src_doc, cfg)
    _copy_base(src_doc, out_doc, base_layers)

    msp = out_doc.modelspace()
    # odalar parametre ile geldiyse (buyuk projelerde her disiplinde yeniden
    # tarmamak icin) onu kullan; yoksa burada hesapla.
    if rooms is None:
        rooms = detect_rooms(src_doc)
    ensure_symbols(out_doc, colors.get("device", 7))

    # sembol kütüphanesi: cihaz tipi -> blok adı (kural tablosu veya otomatik)
    sym_map = dict(cfg.get("symbols") or {})
    if symbol_lib is not None:
        for dev in dc.get("devices", []):
            t = dev.get("type")
            if t and t not in sym_map:
                bn = symbol_lib.match(t)
                if bn:
                    sym_map[t] = bn
        for t, bn in sym_map.items():
            symbol_lib.import_block(bn, out_doc)

    # ogrenilen/tercih edilen sembol bloklarini referanstan aktar
    wanted_blocks: list[str] = []
    for dev in dc.get("devices", []):
        sym = dev.get("symbol")
        if sym:
            wanted_blocks.append(sym)
    pblk = (dc.get("panel") or {}).get("symbol")
    if pblk:
        wanted_blocks.append(pblk)
    if ref_doc is not None and wanted_blocks:
        try:
            imp = Importer(ref_doc, out_doc)
            for bname in wanted_blocks:
                if bname in ref_doc.blocks and bname not in out_doc.blocks:
                    imp.import_block(bname)
            imp.finalize()
        except Exception:
            pass

    # --- pano yerlesimi ---
    panel_cfg = dc.get("panel") or {}
    panel_room = _find_panel_room(rooms, panel_cfg)
    panel_block = panel_cfg.get("symbol") or "CAD_PANO"
    if panel_room is not None:
        ppos = panel_room.polygon.centroid
        tag = make_counter(panel_cfg.get("numbering", "PN{n:02d}"))()
        plan.panels.append({"pos": ppos, "room": panel_room.name, "tag": tag,
                            "block": panel_block, "name": panel_cfg.get("name", "PANO")})
        _insert_device(out_doc, msp, panel_block, ppos, layers["panel"],
                       colors.get("panel", 7),
                       tag=tag, rotation=0.0, layer_text=layers.get("text"),
                       scale=_block_scale(symbol_lib, panel_block, "panel", u))

    # --- engeller: kapılar ve kolonlar ---
    try:
        _us = float(cfg.get("_unit_scale", 1.0) or 1.0)
        doors = obs.find_doors(src_doc, _us)
        columns = obs.find_columns(src_doc, _us)
    except Exception:
        doors, columns = [], []

    # --- cihaz yerlesimi ---
    for dev in dc.get("devices", []):
        dtype = dev.get("type", "device")
        symbol = (sym_map.get(dtype) or dev.get("symbol")
                  or FALLBACK_SYMBOL.get(dtype, "CAD_PRIZ"))
        mode = dev.get("mode", "wall")
        inset = float(dev.get("inset", 0.15))
        numbering_tpl = dev.get("numbering", "{n:02d}")
        # disiplin bazli sayac
        counter = make_counter(numbering_tpl)
        for room in rooms:
            n = ov.get("counts", {}).get(dtype, {}).get(room.name) if ov else None
            if n is None:
                n = resolve_count(dev, room.room_type, room.polygon.area * (cfg.get("_area_scale", 1.0)))
            if n <= 0:
                continue
            pts = place_devices(room.polygon, n, mode, inset,
                                float(cfg.get("_draw_per_m", 1.0) or 1.0))
            # kapı karsisina / kolon icine cihaz koyma
            if doors or columns:
                pts = obs.filter_points(pts, doors, columns,
                                        float(cfg.get("_draw_per_m", 1.0) or 1.0))
                if not pts:
                    continue
            for p in pts:
                rot = camera_rotation(p, room.polygon) if dtype == "kamera" else 0.0
                tag = counter(room.name)
                plan.devices.append({"type": dtype, "pos": p, "room": room.name,
                                     "tag": tag, "rotation": rot, "symbol": symbol,
                                     "name": dev.get("name", dtype)})
                lay = layers.get("switch") if dtype == "anahtar" else layers["device"]
                col = colors.get("switch") if dtype == "anahtar" else colors.get("device", 7)
                _insert_device(out_doc, msp, symbol, p, lay, col, tag=tag,
                               rotation=rot, layer_text=layers.get("text"),
                               scale=_block_scale(symbol_lib, symbol, dtype, u))

    # --- baglanti cizgileri ---
    if dc.get("routing", {}).get("enabled", True) and plan.panels and plan.devices:
        routes = build_routes(plan.panels[0]["pos"], [d["pos"] for d in plan.devices])
        plan.routes = routes
        plan.total_cable_m = total_length(routes)
        cable_layer = layers.get("cable", layers["device"])
        for r in routes:
            msp.add_lwpolyline(
                [(x, y) for x, y in r.points],
                dxfattribs={"layer": cable_layer, "color": colors.get("cable", 7)},
            )

    # --- cizim listesi ---
    if dc.get("schedule", {}).get("enabled", True):
        sd = ScheduleData(
            title=dc["schedule"].get("title", f"{plan.title} MALZEME LİSTESİ"),
            columns=["Etiket", "Cihaz", "Oda"],
        )
        for d in sorted(plan.devices, key=lambda x: x["tag"]):
            sd.rows.append(ScheduleRow(tag=d["tag"], device_name=d["name"], room=d["room"]))
        sd.summary = [
            ("Toplam cihaz", f"{len(plan.devices)} adet"),
            ("Toplam kablo", f"{plan.total_cable_m:.1f} m"),
        ]
        plan.schedule = sd
        _origin = _schedule_origin(src_doc, rooms, u)
        draw_schedule(msp, sd, _origin, layer=layers.get("text", layers["device"]),
                      color=colors.get("text", 7), scale=u)

    # Türkiye mevzuatı kısa "Uygulama Notları" (istege bagli)
    if dc.get("notes_in_drawing", True):
        notes = regulations.notes_for(disc_name)
        if notes:
            x0, y0 = _origin
            _add_notes(msp, (x0, y0 - 1.2 * u),
                       f"{dc.get('title', disc_name)} — UYGULAMA NOTLARI",
                       notes, layers.get("text", layers["device"]),
                       colors.get("text", 7), scale=u)

    return plan


def _add_notes(msp, origin: Vec2, title: str, notes: list[str],
               layer: str, color: int, scale: float = 1.0) -> None:
    """Ciktiya kisa yonetmelik notu metni ekler (MTEXT)."""
    try:
        mt = msp.add_mtext(
            "\n".join([title, ""] + [f"• {n}" for n in notes]),
            dxfattribs={"layer": layer, "color": color,
                        "char_height": 0.16 * scale},
        )
        mt.dxf.insert = origin
        mt.dxf.attachment_point = 7  # sol alt
    except Exception:
        pass


def _schedule_origin(src_doc, rooms: list[Room], scale: float = 1.0) -> Vec2:
    """Cizim listesi icin bos alan baslangici (mimari disinda, sagda)."""
    if rooms:
        xs = [p[0] for r in rooms for p in r.polygon.points]
        ys = [p[1] for r in rooms for p in r.polygon.points]
        return (max(xs) + 5.0 * scale, max(ys))
    return (0.0, 0.0)


def _block_scale(symbol_lib, block: str, device_type: str, draw_per_m: float) -> float:
    """Sembol blogunun cizime olcek katsayisi.

    Kullanici kutuphanesindeki blok icin blok boyutu ile tipik cihaz boyu
    karsilastirilir (kutuphane m/cm/mm fark etmez). CAD_* bloklar metre
    tanimlidir, bu yuzden draw_per_m ile olceklenir.
    """
    if symbol_lib is not None:
        try:
            return symbol_lib.block_scale(block, device_type, draw_per_m)
        except Exception:
            pass
    return draw_per_m


def _insert_device(doc, msp, block: str, pos: Vec2, layer: str, color: int,
                   tag: str = "", rotation: float = 0.0,
                   layer_text: str | None = None, scale: float = 1.0):
    """Blok yerlestir + etiket yazisi ekle."""
    # blok yoksa otomatik sembol olustur
    if block not in doc.blocks:
        ensure_symbols(doc, color)
        if block not in doc.blocks:
            block = "CAD_PRIZ"
    ins = msp.add_blockref(block, pos, dxfattribs={"layer": layer, "color": color})
    try:
        ins.dxf.rotation = rotation
    except Exception:
        pass
    try:
        ins.dxf.xscale = scale
        ins.dxf.yscale = scale
    except Exception:
        pass
    if tag and layer_text:
        _add_label(doc, msp, pos, tag, layer_text, color, scale)


def _add_label(doc, msp, pos: Vec2, text: str, layer: str, color: int,
               scale: float = 1.0):
    # etiketin cam referansini etkilememesi icin text'i oda disina kaydir
    t = msp.add_text(text, dxfattribs={"layer": layer, "color": color,
                                       "height": 0.25 * scale})
    t.set_placement((pos[0] + 0.35 * scale, pos[1] + 0.35 * scale),
                    align=TextEntityAlignment.LEFT)
