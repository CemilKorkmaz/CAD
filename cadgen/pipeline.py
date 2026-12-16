"""Ana hat: girdi oku -> ogren -> kural birlestir -> 7 disiplin ciktisi uret."""
from __future__ import annotations

import json
import math
import re
import shutil
import tempfile
from dataclasses import dataclass, field
from pathlib import Path

import ezdxf

from . import disciplines as disc
from . import dwgio
from .learn import LearnResult, apply_learning, learn_reference
from .rooms import detect_rooms
from .rules import Rules, default_rules, load_rules, save_rules

DEFAULT_DISCIPLINES = ["priz", "data", "yangin", "anons", "aydinlatma", "cctv", "zayif"]


@dataclass
class PipelineResult:
    discipline_plans: dict[str, disc.DisciplinePlan] = field(default_factory=dict)
    output_files: list[Path] = field(default_factory=list)
    learn: LearnResult | None = None
    rules: Rules | None = None
    messages: list[str] = field(default_factory=list)

    def summary_lines(self) -> list[str]:
        lines = list(self.messages)
        if self.learn:
            lines.extend(self.learn.summary_lines())
        lines.append("-" * 40)
        lines.append("CIKTILAR:")
        for f in self.output_files:
            lines.append(f"  {f}")
        return lines


_UNIT_CHOICES: list[tuple[float, str]] = [
    (0.001, "mm"), (0.01, "cm"), (1.0, "m"),
]

# Oda adi taşıyabilecek blok nitelikli attribute etiketleri
_AREA_ATTR_TAGS = ("M2", "M²", "M3", "M³", "AREA", "ALAN")


def _detect_unit_scale(doc) -> float:
    """Cizim birimi -> metre katsayisi.

    Oncelikler:
    1) $INSUNITS (Revit/AAC cikti arsivlerinde siklikla 0 gelir),
    2) oda alan etiketleri (m2) ile kapali cokgen alanlarinin karsilastirmasi
       (BIM arsivlerde en guvenilir isaret),
    3) tipik mimari olculer (duvar kalinligi, kapi genisligi, metin boyu),
    4) koordinat boyutu.

    Not: ezdxf.bbox.extents() butun INSERT bloklarini recursion ile tek tek
    ayristirir; 800+ blok iceren bir mimari plan icin bu on saniyeler surer.
    """
    try:
        iu = int(doc.header.get("$INSUNITS", 0) or 0)
    except Exception:
        iu = 0
    if iu in (1, 2, 4, 5, 6, 7):
        # 1=inch 2=feet 4=mm 5=cm 6=m 7=km
        return {1: 0.0254, 2: 0.3048, 4: 0.001, 5: 0.01, 6: 1.0,
                7: 1000.0}[iu]
    s = _infer_scale_from_room_areas(doc)
    if s is not None:
        return s
    return _infer_scale_from_features(doc)


def _parse_area(text: str) -> float | None:
    """'1306.87m2' / '453,19 m²' gibi ifadelerden sayi alir."""
    if not text:
        return None
    m = re.search(r"(\d+(?:[.,]\d+)?)\s*(m2|m\u00b2|m3|m\u00b3|qm)?",
                  text, re.IGNORECASE)
    if not m:
        return None
    if not (m.group(2) or "").strip():
        return None
    try:
        return float(m.group(1).replace(",", "."))
    except Exception:
        return None


def _infer_scale_from_room_areas(doc) -> float | None:
    """Oda alan etiketi (m2) ile kapali cokgen alanini karsilastirarak
    olcek cikarir. BIM/AAC arsivlerde birim kesin bilinmediginde en
    guvenilir yol; ornek: KORIDOR etiketi 427,35 m2, yatay duzen 11495x2070
    birim ise birim cm dir."""
    try:
        msp = doc.modelspace()
    except Exception:
        return None
    polys: list[tuple[float, tuple]] = []
    labels: list[tuple[float, float, float]] = []
    for e in msp:
        try:
            t = e.dxftype()
        except Exception:
            continue
        try:
            if t == "LWPOLYLINE" and e.closed:
                pts = [(q[0], q[1]) for q in e.get_points("xy")]
                if len(pts) < 3:
                    continue
                xs = [q[0] for q in pts]
                ys = [q[1] for q in pts]
                w = max(xs) - min(xs)
                h = max(ys) - min(ys)
                if w <= 0 or h <= 0:
                    continue
                polys.append((abs(_shoelace(pts)), (min(xs), min(ys),
                                                  max(xs), max(ys))))
            elif t == "INSERT":
                for a in getattr(e, "attribs", []) or []:
                    tag = (a.dxf.tag or "").upper()
                    txt = (a.dxf.text or "").strip()
                    if tag in _AREA_ATTR_TAGS:
                        v = _parse_area(txt) or _leading_number(txt)
                        if v and v > 0:
                            labels.append((v, a.dxf.insert.x, a.dxf.insert.y))
            elif t == "TEXT":
                txt = (e.dxf.text or "").strip()
                v = _parse_area(txt)
                if v and v > 0:
                    labels.append((v, e.dxf.insert.x, e.dxf.insert.y))
        except Exception:
            continue
    if len(polys) < 3 or len(labels) < 3:
        return None
    # her etiket icin icinde bulundugu en kucuk cokgeni bul
    ratios: list[float] = []
    for area_m2, lx, ly in labels:
        best = None
        for pa, (x0, y0, x1, y1) in polys:
            if x0 <= lx <= x1 and y0 <= ly <= y1 and (best is None or pa < best):
                best = pa
        if best and best > 0:
            ratios.append(area_m2 / best)
    if len(ratios) < 3:
        return None
    ratios.sort()
    med = ratios[len(ratios) // 2]
    if med <= 0:
        return None
    # med = s^2 ise s = sqrt(med); en yakin adayi sec
    target = math.sqrt(med)
    best_s, best_d = None, 1e18
    for s, _name in _UNIT_CHOICES:
        d = abs(math.log(max(target, 1e-12) / s))
        if d < best_d:
            best_d, best_s = d, s
    # kabul edilebilir sine girmezse None (daha sonra olcucuye duser)
    return best_s if best_d < 0.75 else None


def _leading_number(text: str) -> float | None:
    m = re.search(r"\d+(?:[.,]\d+)?", text or "")
    if not m:
        return None
    try:
        return float(m.group(0).replace(",", "."))
    except Exception:
        return None


def _shoelace(pts: list[tuple[float, float]]) -> float:
    s = 0.0
    n = len(pts)
    for i in range(n):
        x1, y1 = pts[i]
        x2, y2 = pts[(i + 1) % n]
        s += x1 * y2 - x2 * y1
    return s / 2.0


def _typical(x: float, lo: float, hi: float, w: float) -> float:
    """x tipik araliktaysa +w, disarida ise logaritmik ceza."""
    if x <= 0:
        return -w
    if lo <= x <= hi:
        return w
    d = math.log(max(x / lo, hi / x))
    return w * max(-1.0, 1.0 - d)


def _infer_scale_from_features(doc) -> float:
    """Insap edilmis bina olcülerinden birim cikarimi (duvar/kapi/metin)."""
    dim = _fast_dim(doc)
    try:
        msp = doc.modelspace()
    except Exception:
        msp = None
    walls: list[float] = []
    doors: list[float] = []
    texts: list[float] = []
    if msp is not None:
        for e in msp:
            try:
                t = e.dxftype()
                if t == "LWPOLYLINE" and e.closed:
                    pts = [(q[0], q[1]) for q in e.get_points("xy")]
                    xs = [q[0] for q in pts]
                    ys = [q[1] for q in pts]
                    w = max(xs) - min(xs)
                    h = max(ys) - min(ys)
                    if w <= 0 or h <= 0:
                        continue
                    lo, hi = min(w, h), max(w, h)
                    ly = (e.dxf.layer or "").lower()
                    if hi / lo >= 3.0:
                        if any(k in ly for k in ("wall", "duvar")):
                            walls.append(lo)
                        elif any(k in ly for k in ("door", "kapi", "frame",
                                                   "glass", "pencere")):
                            doors.append(lo)
                elif t == "ARC":
                    r = e.dxf.radius
                    if r and r > 0:
                        doors.append(r)
                elif t in ("TEXT", "MTEXT"):
                    h = e.dxf.height or 0
                    if h and h > 0:
                        texts.append(h)
            except Exception:
                continue
    feats: list[tuple[str, float]] = []
    if walls:
        feats.append(("wall", _median(walls)))
    if doors:
        feats.append(("door", _median(doors)))
    if texts:
        feats.append(("text", _median(texts)))
    best_s, best_score = 1.0, -1e18
    for s, _name in _UNIT_CHOICES:
        score = 0.0
        for kind, v in feats:
            m = v * s
            if kind == "wall":
                score += _typical(m, 0.10, 0.60, 3.0)
            elif kind == "door":
                score += _typical(m, 0.50, 1.60, 2.0)
            elif kind == "text":
                score += _typical(m, 0.0018, 0.06, 0.5)
        score += _typical(dim * s, 3.0, 400.0, 0.5)
        if score > best_score:
            best_score, best_s = score, s
    return best_s


def _median(vals: list[float]) -> float:
    v = sorted(vals)
    n = len(v)
    if n == 0:
        return 0.0
    return v[n // 2] if n % 2 else 0.5 * (v[n // 2 - 1] + v[n // 2])


def _fast_dim(doc) -> float:
    """Disassemble etmeden hizli bir sekilde cizimin yaklasik boyunu verir."""
    try:
        mn = doc.header.get("$EXTMIN")
        mx = doc.header.get("$EXTMAX")
        if mn is not None and mx is not None:
            dx = abs(float(mx[0]) - float(mn[0]))
            dy = abs(float(mx[1]) - float(mn[1]))
            d = max(dx, dy)
            # ezdxf $EXTMIN/$EXTMAX'i bazen doldurmaz (devasa deger); makul
            # disi ise varlik taramasina gec
            if 0.0 < d < 1e7:
                return d
    except Exception:
        pass
    # $EXTMIN yoksa ham varlik noktalarindan hesapla
    xs: list[float] = []
    ys: list[float] = []
    try:
        msp = doc.modelspace()
    except Exception:
        return 0.0
    for e in msp:
        try:
            t = e.dxftype()
            if t == "LWPOLYLINE":
                for p in e.get_points("xy"):
                    xs.append(p[0]); ys.append(p[1])
            elif t == "LINE":
                xs.append(e.dxf.start.x); ys.append(e.dxf.start.y)
                xs.append(e.dxf.end.x); ys.append(e.dxf.end.y)
            elif t == "INSERT":
                xs.append(e.dxf.insert.x); ys.append(e.dxf.insert.y)
        except Exception:
            continue
    if not xs:
        return 0.0
    return max(max(xs) - min(xs), max(ys) - min(ys))


def run_pipeline(reference: str | Path,
                 architecture: str | Path,
                 output_dir: str | Path,
                 rules_path: str | Path | None = None,
                 disciplines: list[str] | None = None,
                 learn: bool = True,
                 want_dwg: bool = True,
                 overrides: dict | None = None,
                 symbols_path: str | Path | None = None,
                 progress=None) -> PipelineResult:
    """Tum is akisini calistirir.

    progress: opsiyonel callback (adim_aciklamasi: str, oran: float 0..1).
    """
    res = PipelineResult()
    out_dir = Path(output_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    work = Path(tempfile.mkdtemp(prefix="cadgen_", dir=out_dir))

    def report(msg: str, frac: float):
        res.messages.append(msg)
        if progress:
            progress(msg, frac)

    def sub(msg: str, frac: float):
        """Ic asama mesaji: hem kuyruga yaz, hem ilgili orana guncelle."""
        res.messages.append(msg)
        if progress:
            progress(msg, frac)

    # 1) girdileri oku
    report(f"Referans proje okunuyor: {Path(reference).name}", 0.05)
    try:
        ref_doc, _ = dwgio.load_drawing(
            reference, work, progress=lambda m: sub(m, 0.07))
    except Exception as exc:
        res.messages.append(f"[HATA] Referans proje okunamadi: {exc}")
        raise
    report(f"Mimari proje okunuyor: {Path(architecture).name}", 0.15)
    try:
        arch_doc, _ = dwgio.load_drawing(
            architecture, work, progress=lambda m: sub(m, 0.22))
    except Exception as exc:
        res.messages.append(f"[HATA] Mimari proje okunamadi: {exc}")
        raise

    # 2) kurallar
    base_rules = load_rules(rules_path) if rules_path else default_rules()
    unit_scale = _detect_unit_scale(arch_doc)
    ref_scale = _detect_unit_scale(ref_doc)
    base_rules["units"] = {0.001: "mm", 0.01: "cm", 1.0: "m",
                           0.0254: "inch", 0.3048: "ft"}.get(unit_scale, "m")
    base_rules["_area_scale"] = unit_scale ** 2
    # yerlesim/metin boyutlari metre tanimlidir; cizim birimi / metre
    # (mm cizim icin 1000, m cizim icin 1)
    base_rules["_draw_per_m"] = (1.0 / unit_scale) if unit_scale else 1.0
    base_rules["_unit_scale"] = unit_scale

    # 2.5) sembol kütüphanesi (opsiyonel)
    symbol_lib = None
    if symbols_path:
        try:
            from .symbollib import load_library
            symbol_lib = load_library(
                symbols_path, work,
                progress=lambda m: sub(m, 0.28))
            for dname, dc in base_rules["disciplines"].items():
                for dev in dc.get("devices", []):
                    t = dev.get("type")
                    if not t:
                        continue
                    bn = symbol_lib.match(t)
                    if bn:
                        base_rules.setdefault("symbols", {})[t] = bn
            sub(f"  {len(base_rules.get('symbols') or {})} sembol eslesti", 0.29)
        except Exception as exc:
            res.messages.append(f"[UYARI] Sembol kütüphanesi kullanılamadı: {exc}")
            symbol_lib = None

    # 3) ogrenme
    if learn:
        report("Referans projeden kurallar ogreniliyor...", 0.30)
        lr = learn_reference(ref_doc, base_rules,
                             progress=lambda m: sub(m, 0.35),
                             area_scale=ref_scale)
        if progress:
            sub(f"  {len(lr.rooms)} oda bulundu; katman eslemesi ve cihaz dagilimi alindi",
                0.38)
        res.learn = lr
        if progress:
            for line in lr.summary_lines():
                res.messages.append(line)
        merged = apply_learning(base_rules, lr)
        # ogrenilen katman adlarini kural tablosundakilerle birlestir
        for d, cfg in base_rules["disciplines"].items():
            if d in lr.layer_map:
                cfg["layers"]["device"] = lr.layer_map[d]
            if d in lr.panel_layers:
                cfg["layers"]["panel"] = lr.panel_layers[d]
        res.rules = merged
    else:
        res.rules = base_rules

    # ogrenme/duzenleme ciktisi: kural tablosunu kaydet
    rules_out = out_dir / "rules_learned.json"
    save_rules(res.rules, rules_out)
    res.output_files.append(rules_out)
    report(f"Kural tablosu kaydedildi: {rules_out}", 0.40)

    # 4) disiplin ciktilari
    discs = disciplines or DEFAULT_DISCIPLINES
    n = len(discs)
    # mimari odalari bir kez hesapla (buyuk projelerde 7 disiplin x tekrar tik)
    report("Mimari proje odalari hazirlaniyor...", 0.42)
    try:
        arch_rooms = detect_rooms(arch_doc, area_scale=unit_scale)
        sub(f"  {len(arch_rooms)} oda tespit edildi", 0.44)
    except Exception as exc:
        res.messages.append(f"[UYARI] mimari oda tespiti basarisiz: {exc}")
        arch_rooms = []
    for i, dname in enumerate(discs):
        frac = 0.40 + 0.55 * (i + 1) / n
        cfg = res.rules["disciplines"].get(dname)
        if cfg is None:
            report(f"[UYARI] bilinmeyen disiplin atlandi: {dname}", frac)
            continue
        if not cfg.get("enabled", True):
            report(f"{dname}: devre disi (kullanici kurali)", frac)
            continue
        report(f"{dname.upper()} ciktisi olusturuluyor...", frac)
        # her disiplin icin yeni cizim
        out_doc = ezdxf.new("R2018", setup=True)
        # mimari katmanlari ve stilleri kopyala
        _copy_doc_settings(arch_doc, out_doc)
        try:
            plan = disc.build_discipline(arch_doc, out_doc, dname, res.rules,
                                         overrides=overrides, ref_doc=ref_doc,
                                         rooms=arch_rooms, symbol_lib=symbol_lib)
        except Exception as exc:  # tek disiplin hata verirse devam et
            report(f"[HATA] {dname} olusturulamadi: {exc}", frac)
            continue
        res.discipline_plans[dname] = plan
        out_doc.header["$INSUNITS"] = arch_doc.header.get("$INSUNITS", 6)
        fname = f"{dname}.dwg"
        out_path = out_dir / fname
        saved = dwgio.save_drawing(out_doc, out_path, want_dwg=want_dwg,
                                   work_dir=work)
        res.output_files.append(saved)
        # kablo uzunlugu cizim biriminde tutulur; metreye cevir
        plan.total_cable_m *= unit_scale
        if saved.suffix.lower() != ".dwg":
            sub(f"    (DWG yerine {saved.suffix.upper()} yazildi: ODA File Converter yok)",
                frac)
        report(f"  -> {saved}  ({len(plan.devices)} cihaz, "
               f"{plan.total_cable_m:.1f} m kablo)", frac)

    # 5) ogrenme ozeti
    report("Bitti.", 1.0)
    shutil.rmtree(work, ignore_errors=True)
    return res


def _copy_doc_settings(src_doc, out_doc) -> None:
    """Mimari cizimin katman/stil/ltype tanimlarini ciktiya aktarir."""
    for layer in src_doc.layers:
        nm = layer.dxf.name
        try:
            out_doc.layers.add(nm)
            out_doc.layers.get(nm).dxf.color = layer.dxf.color
        except Exception:
            pass
    for style in src_doc.styles:
        nm = style.dxf.name
        try:
            out_doc.styles.add(nm, font=style.dxf.font, width=style.dxf.width)
        except Exception:
            pass
    for ltype in src_doc.linetypes:
        nm = ltype.dxf.name
        try:
            out_doc.linetypes.add(nm, pattern=ltype.dxf.pattern)
        except Exception:
            pass
