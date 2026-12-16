"""Ana hat: girdi oku -> ogren -> kural birlestir -> 7 disiplin ciktisi uret."""
from __future__ import annotations

import json
import math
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


def _detect_unit_scale(doc) -> float:
    """Cizim birimi -> metre katsayisi.

    INSUNITS yeterli degilse (Revit/AAC cikti arsivlerinde siklikla 0 gelir)
    koordinat boyutuna bakilir: bir kat plani metre cinsinden genelde
    birkaç yuz m, milimetre cinsinden ise binlerce mm civaridir.

    Not: ezdxf.bbox.extents() butun INSERT bloklarini recursion ile
    tek tek ayristirir; 800+ blok iceren bir mimari plan icin bu
    on saniyeler surer. Bunun yerine once $EXTMIN/$EXTMAX'e, sonra
    ham (disassemble edilmemis) varlik noktalarina bakilir.
    """
    try:
        iu = int(doc.header.get("$INSUNITS", 0) or 0)
    except Exception:
        iu = 0
    if iu in (1, 2, 4, 5, 6, 7):
        # 1=inch 2=feet 4=mm 5=cm 6=m 7=km
        return {1: 0.0254, 2: 0.3048, 4: 0.001, 5: 0.01, 6: 1.0,
                7: 1000.0}[iu]
    # birim belirtilmemis: koordinat boyutuna gore karar
    dim = _fast_dim(doc)
    if dim > 1000.0:      # binlerce birim -> milimetre
        return 0.001
    if dim > 100.0:       # yuzlerce birim -> santimetre (nadir)
        return 0.01
    return 1.0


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
                                         rooms=arch_rooms)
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
