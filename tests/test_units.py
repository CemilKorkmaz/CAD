"""Birim (mm/m) ve olcekli yerlesim testleri.

Revit/AAC cikti arsivlerinde $INSUNITS siklikla 0 gelir ve koordinatlar
milimetredir. Program metre tanimli sabitleri (inset, margin, sembol olcegi,
yazı yuksekligi) cizim birimine cevirmeli; aksi halde mm cizimlerde
tedbirsiz yerlesim ve cot boyutlu semboller ortaya cikar.
"""
import ezdxf
import pytest

from cadgen.geometry import Polygon
from cadgen.placement import place_devices
from cadgen.pipeline import _detect_unit_scale, _fast_dim


def _mm_doc(tmp_path, name="mm.dxf"):
    doc = ezdxf.new("R2018")
    doc.header["$INSUNITS"] = 0  # belirtilmemis (Revit/AAC durumu)
    msp = doc.modelspace()
    msp.add_lwpolyline([(0, 0), (5000, 0), (5000, 4000), (0, 4000)],
                       close=True, dxfattribs={"layer": "MIMARI"})
    p = tmp_path / name
    doc.saveas(p)
    return doc, p


def test_detect_unit_scale_mm_without_insunits(tmp_path):
    doc, _ = _mm_doc(tmp_path)
    # $EXTMIN/$EXTMAX ezdxf tarafindan yazilir; boyut binlerce birim -> mm
    assert _detect_unit_scale(doc) == 0.001


def test_detect_unit_scale_insunits_mm(tmp_path):
    doc, _ = _mm_doc(tmp_path)
    doc.header["$INSUNITS"] = 4  # mm
    assert _detect_unit_scale(doc) == 0.001


def test_detect_unit_scale_insunits_m(tmp_path):
    doc = ezdxf.new("R2018")
    doc.header["$INSUNITS"] = 6  # metre
    doc.modelspace().add_lwpolyline([(0, 0), (10, 0), (10, 8), (0, 8)],
                                    close=True)
    assert _detect_unit_scale(doc) == 1.0


def test_fast_dim_uses_header_extents(tmp_path):
    doc, _ = _mm_doc(tmp_path)
    dim = _fast_dim(doc)
    assert 4000.0 <= dim <= 5000.0


def test_interior_points_mm_scale_inside_polygon():
    """mm cizimda tavan noktalari oda icinde ve beklenebilir sayida olmali."""
    poly = Polygon(points=[(0, 0), (5000, 0), (5000, 4000), (0, 4000)])
    pts = place_devices(poly, 4, "ceiling", 0.15, scale=1000.0)
    assert len(pts) == 4
    for p in pts:
        assert poly.contains(p), f"nokta oda disinda: {p}"
        assert 350 <= p[0] <= 4650 and 350 <= p[1] <= 3650


def test_interior_points_mm_scale_hizli():
    """Once 0.5 mm adimla izgara kurulurdu (milyonlarca aday) ve OOM oldu."""
    import time
    poly = Polygon(points=[(0, 0), (20000, 0), (20000, 15000), (0, 15000)])
    t0 = time.time()
    pts = place_devices(poly, 4, "ceiling", 0.15, scale=1000.0)
    assert time.time() - t0 < 5.0
    assert len(pts) == 4


def test_inset_points_mm_scale_near_wall():
    """Duvar cihazlari (priz) duvarin 15 cm icerisinde olmali."""
    poly = Polygon(points=[(0, 0), (5000, 0), (5000, 4000), (0, 4000)])
    pts = place_devices(poly, 4, "wall", 0.15, scale=1000.0)
    assert len(pts) == 4
    # her nokta bir kenara 15 cm'den az olmali
    for x, y in pts:
        d = min(x, y, 5000 - x, 4000 - y)
        assert d <= 160.0, f"duvar cihazi kenardan cok uzak: {d:.0f} mm"


def test_metre_cizimde_degisim_yok():
    """metre cizimlerde (scale=1) eski davranis korunmali."""
    poly = Polygon(points=[(0, 0), (5, 0), (5, 4), (0, 4)])
    pts = place_devices(poly, 2, "ceiling", 0.15, scale=1.0)
    assert len(pts) == 2
    for p in pts:
        assert poly.contains(p)


def _mm_pair(tmp_path):
    """mm cinsinden iki odali mimari + referans proje ($INSUNITS=0)."""
    def build(path, ref):
        doc = ezdxf.new("R2018")
        doc.header["$INSUNITS"] = 0
        msp = doc.modelspace()
        doc.layers.add("MIMARI")
        doc.layers.add("E-PRIZ")
        msp.add_lwpolyline([(0, 0), (10000, 0), (10000, 8000), (0, 8000)],
                           close=True, dxfattribs={"layer": "MIMARI"})
        msp.add_lwpolyline([(0, 0), (5000, 0), (5000, 4000), (0, 4000)],
                           close=True, dxfattribs={"layer": "MIMARI"})
        msp.add_text("SALON", dxfattribs={"layer": "MIMARI", "height": 200,
                                          "insert": (2000, 2000)})
        msp.add_text("MUTFAK", dxfattribs={"layer": "MIMARI", "height": 200,
                                           "insert": (7000, 2000)})
        if ref:
            blk = doc.blocks.new(name="BLK_PRIZ_1G")
            blk.add_circle((0, 0), 120)
            msp.add_blockref("BLK_PRIZ_1G", (300, 300),
                             dxfattribs={"layer": "E-PRIZ"})
            msp.add_blockref("BLK_PRIZ_1G", (4700, 300),
                             dxfattribs={"layer": "E-PRIZ"})
        doc.saveas(path)
        return path
    return (build(tmp_path / "mm_ref.dxf", True),
            build(tmp_path / "mm_arch.dxf", False))


def test_pipeline_mm_end_to_end(tmp_path):
    from cadgen.pipeline import run_pipeline
    ref, arch = _mm_pair(tmp_path)
    out = tmp_path / "cikti"
    out.mkdir()
    res = run_pipeline(ref, arch, out, disciplines=["priz"], learn=True,
                       want_dwg=False)
    assert res.rules["units"] == "mm"
    assert res.rules["_draw_per_m"] == 1000.0
    dxf = out / "priz.dxf"
    assert dxf.exists()
    doc = ezdxf.readfile(dxf)
    ins = [e for e in doc.modelspace()
           if e.dxftype() == "INSERT" and e.dxf.layer == "E-PRIZ"]
    assert ins, "hic priz cikmadi"
    # semboller mm cizimda 1000 ile olceklendig
    assert all(abs(e.dxf.xscale - 1000.0) < 1e-6 for e in ins)
    # kablo metredir (ham mm degil)
    assert res.discipline_plans["priz"].total_cable_m < 1000.0
