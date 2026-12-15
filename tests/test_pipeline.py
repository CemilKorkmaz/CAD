import ezdxf
import pytest

from cadgen.disciplines import build_discipline
from cadgen.pipeline import run_pipeline
from cadgen.rules import default_rules


def _make_arch(path):
    """Basit iki odali mimari plan (metre cinsinden)."""
    doc = ezdxf.new("R2018")
    doc.header["$INSUNITS"] = 6  # metre
    msp = doc.modelspace()
    doc.layers.add("MIMARI")
    doc.layers.add("YAZI")
    msp.add_lwpolyline([(0, 0), (10, 0), (10, 8), (0, 8)], close=True,
                       dxfattribs={"layer": "MIMARI"})
    msp.add_lwpolyline([(0, 0), (5, 0), (5, 4), (0, 4)], close=True,
                       dxfattribs={"layer": "MIMARI"})
    msp.add_lwpolyline([(5, 0), (10, 0), (10, 4), (5, 4)], close=True,
                       dxfattribs={"layer": "MIMARI"})
    msp.add_text("SALON", dxfattribs={"layer": "YAZI", "height": 0.2,
                                      "insert": (2.0, 2.0)})
    msp.add_text("MUTFAK", dxfattribs={"layer": "YAZI", "height": 0.2,
                                       "insert": (7.0, 2.0)})
    msp.add_text("PANO", dxfattribs={"layer": "YAZI", "height": 0.2,
                                     "insert": (7.0, 6.0)})
    doc.saveas(path)


def _make_ref(path):
    """Referans proje: ayni planda priz blogu yerlesimi."""
    doc = ezdxf.new("R2018")
    doc.header["$INSUNITS"] = 6
    msp = doc.modelspace()
    doc.layers.add("MIMARI")
    doc.layers.add("E-PRIZ")
    doc.layers.add("E-PRIZ-PANO")
    msp.add_lwpolyline([(0, 0), (10, 0), (10, 8), (0, 8)], close=True,
                       dxfattribs={"layer": "MIMARI"})
    msp.add_lwpolyline([(0, 0), (5, 0), (5, 4), (0, 4)], close=True,
                       dxfattribs={"layer": "MIMARI"})
    msp.add_lwpolyline([(5, 0), (10, 0), (10, 4), (5, 4)], close=True,
                       dxfattribs={"layer": "MIMARI"})
    msp.add_text("SALON", dxfattribs={"layer": "YAZI", "height": 0.2,
                                      "insert": (2.0, 2.0)})
    msp.add_text("MUTFAK", dxfattribs={"layer": "YAZI", "height": 0.2,
                                       "insert": (7.0, 2.0)})
    msp.add_text("PANO", dxfattribs={"layer": "YAZI", "height": 0.2,
                                     "insert": (7.0, 6.0)})
    # prizler: blok ile
    blk = doc.blocks.new(name="BLK_PRIZ_1G")
    blk.add_circle((0, 0), 0.12)
    msp.add_blockref("BLK_PRIZ_1G", (0.3, 0.3),
                     dxfattribs={"layer": "E-PRIZ"})
    msp.add_blockref("BLK_PRIZ_1G", (4.7, 0.3),
                     dxfattribs={"layer": "E-PRIZ"})
    msp.add_blockref("BLK_PRIZ_1G", (0.3, 3.7),
                     dxfattribs={"layer": "E-PRIZ"})
    msp.add_blockref("BLK_PRIZ_1G", (5.3, 0.3),
                     dxfattribs={"layer": "E-PRIZ"})
    msp.add_blockref("BLK_PRIZ_1G", (9.7, 0.3),
                     dxfattribs={"layer": "E-PRIZ"})
    msp.add_blockref("BLK_PRIZ_1G", (5.3, 3.7),
                     dxfattribs={"layer": "E-PRIZ"})
    # pano blogu
    pb = doc.blocks.new(name="BLK_PANO")
    pb.add_lwpolyline([(-0.5, -0.25), (0.5, -0.25), (0.5, 0.25), (-0.5, 0.25)],
                      close=True)
    msp.add_blockref("BLK_PANO", (7.5, 6.0), dxfattribs={"layer": "E-PRIZ-PANO"})
    doc.saveas(path)


def test_build_discipline_priz(tmp_path):
    arch = tmp_path / "arch.dxf"
    _make_arch(arch)
    src = ezdxf.readfile(arch)
    out = ezdxf.new("R2018")
    cfg = default_rules()
    plan = build_discipline(src, out, "priz", cfg)
    assert plan.title == "PRİZ"
    # salon=6, mutfak=6 -> 12 priz beklenir
    assert len(plan.devices) == 12, f"beklenen 12, gelen {len(plan.devices)}"
    assert all(d["tag"].startswith("P") for d in plan.devices)
    assert plan.total_cable_m > 0
    # cizimde INSERT'ler olmali
    types = {e.dxftype() for e in out.modelspace()}
    assert "INSERT" in types
    assert "LWPOLYLINE" in types  # kablolar
    # mimari taban ciktiya aktarilmali (plan gorunmeli)
    mimari = [e for e in out.modelspace() if e.dxf.layer == "MIMARI"]
    assert len(mimari) >= 2, f"mimari taban eksik: {len(mimari)} varlik"


def test_pipeline_end_to_end(tmp_path):
    ref = tmp_path / "ref.dxf"
    arch = tmp_path / "arch.dxf"
    out = tmp_path / "out"
    _make_ref(ref)
    _make_arch(arch)
    res = run_pipeline(ref, arch, out, disciplines=["priz", "data"],
                       learn=True, want_dwg=False)
    files = {p.name for p in res.output_files}
    assert "priz.dxf" in files
    assert "data.dxf" in files
    assert "rules_learned.json" in files
    # ogrenme katman eslemesi dogru olmali
    assert res.learn.layer_map.get("priz") == "E-PRIZ"
    assert res.learn.panel_layers.get("priz") == "E-PRIZ-PANO"
    # ogrenilen gercek sembol blogu ciktiya yansimali
    doc = ezdxf.readfile(out / "priz.dxf")
    names = {e.dxf.name for e in doc.modelspace() if e.dxftype() == "INSERT"}
    assert "BLK_PRIZ_1G" in names
    assert "BLK_PANO" in names
    # katmanlar korunmali
    layers = {e.dxf.layer for e in doc.modelspace()}
    assert "E-PRIZ" in layers and "E-PRIZ-KBL" in layers


def test_pipeline_no_learn(tmp_path):
    ref = tmp_path / "ref.dxf"
    arch = tmp_path / "arch.dxf"
    out = tmp_path / "out2"
    _make_ref(ref)
    _make_arch(arch)
    res = run_pipeline(ref, arch, out, disciplines=["yangin"],
                       learn=False, want_dwg=False)
    assert (out / "yangin.dxf").exists()
    assert res.learn is None
