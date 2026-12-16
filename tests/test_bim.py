"""BIM/AAC (mahal blokları, cm cizim) ve sembol kutuphanesi testleri."""
import ezdxf
import pytest

from cadgen.rooms import detect_rooms, infer_room_type
from cadgen.pipeline import _detect_unit_scale
from cadgen.symbollib import SymbolLibrary


def _mahal_doc(tmp_path, name="bim.dxf", insunits=0):
    """cm cinsinden, 'mahal' bloklu mimari plan."""
    doc = ezdxf.new("R2018")
    doc.header["$INSUNITS"] = insunits
    msp = doc.modelspace()
    doc.layers.add("area")
    doc.layers.add("text_room")
    doc.layers.add("wall")
    # oda siniri (cm): 50 x 40 m
    msp.add_lwpolyline([(0, 0), (5000, 0), (5000, 4000), (0, 4000)],
                       close=True, dxfattribs={"layer": "area"})
    # duvar kesitleri (cm): 30 cm kalinlik
    msp.add_lwpolyline([(0, 0), (30, 0), (30, 4000), (0, 4000)],
                       close=True, dxfattribs={"layer": "wall"})
    # mahal blogu
    blk = doc.blocks.new(name="mahal")
    blk.add_lwpolyline([(-60, -30), (60, -30), (60, 30), (-60, 30)], close=True)
    blk.add_attdef("MAHAL", text="ODA", insert=(0, 0))
    blk.add_attdef("M²", text="0 m²", insert=(0, -40))
    ins = msp.add_blockref("mahal", (2500, 2000),
                           dxfattribs={"layer": "text_room"})
    ins.add_attrib("MAHAL", "SALON", insert=(2500, 2000))
    ins.add_attrib("M²", "2000m²", insert=(2500, 1960))
    p = tmp_path / name
    doc.saveas(p)
    return doc, p


def test_cm_unit_from_room_area(tmp_path):
    doc, _ = _mahal_doc(tmp_path)
    # 5000x4000 cm = 2000 m2; etiket 2000 m2 -> birim cm
    assert _detect_unit_scale(doc) == 0.01


def test_cm_unit_from_features(tmp_path):
    doc, _ = _mahal_doc(tmp_path, insunits=0)
    # alan etiketi yoksa duvar kalinligi (30) cm isareti verir
    for e in doc.modelspace():
        if e.dxftype() == "INSERT":
            for a in e.attribs:
                if (a.dxf.tag or "").upper().startswith("M"):
                    a.dxf.text = ""
    assert _detect_unit_scale(doc) == 0.01


def test_mahal_label_is_room(tmp_path):
    doc, _ = _mahal_doc(tmp_path)
    rooms = detect_rooms(doc, area_scale=0.01)
    assert len(rooms) == 1
    assert rooms[0].label == "SALON"
    assert rooms[0].room_type == "salon"
    assert abs(rooms[0].polygon.area / 1e4 - 2000.0) < 1.0


def test_opening_label_is_not_room(tmp_path):
    """'TAVANDA DELİK' gibi etiketler oda sayilmaz."""
    doc, _ = _mahal_doc(tmp_path)
    for e in doc.modelspace():
        if e.dxftype() == "INSERT":
            for a in e.attribs:
                if (a.dxf.tag or "").upper() == "MAHAL":
                    a.dxf.text = "TAVANDA DELİK"
    rooms = detect_rooms(doc, area_scale=0.01)
    assert rooms == []


def test_turkish_dotted_capital_matches():
    assert infer_room_type("KORİDOR") == "koridor"
    assert infer_room_type("ELEKTRİK ODASI") == "pano"
    assert infer_room_type("OFİS") == "ofis"
    assert infer_room_type("ÇİKOLATA ÜRETİM HATTI") == "depo_makine"


def _library(path):
    doc = ezdxf.new("R2018")
    doc.header["$INSUNITS"] = 4  # mm
    for name, size in (("PRIZ-TEK", 100), ("DEDEKTOR-DUMAN", 130),
                       ("KAMERA-IP", 200), ("HOPARLOR", 200)):
        b = doc.blocks.new(name=name)
        h = size / 2
        b.add_lwpolyline([(-h, -h), (h, -h), (h, h), (-h, h)], close=True)
        b.add_circle((0, 0), size * 0.2)
    doc.saveas(path)
    return SymbolLibrary(ezdxf.readfile(path), path)


def test_symbol_match(tmp_path):
    lib = _library(tmp_path / "lib.dxf")
    assert lib.match("priz_1g") == "PRIZ-TEK"
    assert lib.match("dedektor") == "DEDEKTOR-DUMAN"
    assert lib.match("kamera") == "KAMERA-IP"
    assert lib.match("hoparlor") == "HOPARLOR"
    assert lib.match("panel") is None


def test_symbol_scale_self_calibrates(tmp_path):
    """Kutuphane mm cinsinden çizilmis; cm plan icin olcek kendiliğinden."""
    lib = _library(tmp_path / "lib.dxf")
    # 100 mm'lik priz, 10 cm gorunmeli: 0.10 m * 100 (cm/m) / 141.4 = 0.0707
    s = lib.block_scale("PRIZ-TEK", "priz_1g", 100.0)
    assert 0.05 < s < 0.10
    # mm plan icin de ayni gercek boyu vermeli
    s_mm = lib.block_scale("PRIZ-TEK", "priz_1g", 1000.0)
    assert 0.5 < s_mm < 1.0


def test_pipeline_uses_symbol_library(tmp_path):
    from cadgen.pipeline import run_pipeline
    _doc, arch = _mahal_doc(tmp_path, "arch.dxf")
    # referans: ayni plan (kurallar icin)
    ref = tmp_path / "ref.dxf"
    _doc.saveas(ref)
    lib = _library(tmp_path / "lib.dxf")
    out = tmp_path / "cikti"
    out.mkdir()
    res = run_pipeline(ref, arch, out, disciplines=["priz"], learn=True,
                       want_dwg=False, symbols_path=str(lib.source))
    d = ezdxf.readfile(out / "priz.dxf")
    blocks = {e.dxf.name for e in d.modelspace()
              if e.dxftype() == "INSERT" and e.dxf.layer == "E-PRIZ"}
    assert "PRIZ-TEK" in blocks
    assert res.rules["symbols"]["priz_1g"] == "PRIZ-TEK"
