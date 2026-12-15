import ezdxf

from cadgen.rooms import detect_rooms, infer_room_type, normalize_label


def _poly(msp, pts, layer="MIMARI"):
    msp.add_lwpolyline(pts, close=True, dxfattribs={"layer": layer})


def _label(msp, x, y, text, layer="YAZI"):
    t = msp.add_text(text, dxfattribs={"layer": layer, "height": 0.2, "insert": (x, y)})


def test_normalize_and_infer():
    assert normalize_label("SALON 12,5 m2") == "SALON"
    assert infer_room_type("SALON") == "salon"
    assert infer_room_type("Ebeveyn Banyosu") == "ebveyn"
    assert infer_room_type("Mutfak") == "mutfak"
    assert infer_room_type("Yatak Odası 2") == "yatak"
    assert infer_room_type("Hol") == "koridor"
    assert infer_room_type("Deniz Manzaralı Oda") == "bilinmeyen"


def test_detect_rooms_labels():
    doc = ezdxf.new("R2018")
    msp = doc.modelspace()
    _poly(msp, [(0, 0), (10, 0), (10, 8), (0, 8)])
    _poly(msp, [(0, 0), (5, 0), (5, 4), (0, 4)])
    _poly(msp, [(5, 0), (10, 0), (10, 4), (5, 4)])
    _label(msp, 2, 2, "SALON")
    _label(msp, 7, 2, "MUTFAK")
    rooms = detect_rooms(doc)
    assert len(rooms) == 2
    labels = sorted(r.name for r in rooms)
    assert labels == ["MUTFAK", "SALON"]
    # dis kabuk cizgisi algilanmamali
    shell = [r for r in rooms if r.name == ""]
    assert not shell


def test_shell_filter_drops_outer():
    doc = ezdxf.new("R2018")
    msp = doc.modelspace()
    _poly(msp, [(0, 0), (20, 0), (20, 20), (0, 20)])      # dis kabuk (etiketli)
    _poly(msp, [(1, 1), (9, 1), (9, 9), (1, 9)])          # ic oda 1
    _poly(msp, [(11, 1), (19, 1), (19, 9), (11, 9)])      # ic oda 2
    _label(msp, 5, 5, "ODA 1")
    _label(msp, 15, 5, "ODA 2")
    _label(msp, 10, 15, "DIS CEPHE")
    rooms = detect_rooms(doc)
    names = [r.name for r in rooms]
    assert "DIS CEPHE" not in names
    assert "ODA 1" in names and "ODA 2" in names
