"""Yerlesim icin standart sembol blogu uretimi (ezdxf).

Referans projeden ogrenilen ozel bloklar pipeline tarafindan import edilir;
buradaki bloklar varsayilan/yer tutucu sembollerdir.
"""
from __future__ import annotations

import math

import ezdxf
from ezdxf.enums import TextEntityAlignment

# Disiplin bazli sembol tipi -> blok adi (varsayilan)
DEFAULT_SYMBOLS: dict[str, str] = {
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


def _text(msp, pos, height, content, color: int | None = None):
    attribs = {"height": height, "insert": pos}
    if color is not None:
        attribs["color"] = color
    t = msp.add_text(content, dxfattribs=attribs)
    t.set_placement(pos, align=TextEntityAlignment.MIDDLE_CENTER)
    return t


def ensure_symbols(doc: ezdxf.document.Drawing, color: int = 7) -> None:
    """Gerekli tum sembol bloklarini doc icinde tanimlar (varsa dokunmaz)."""
    names = {b.name for b in doc.blocks}
    builders = {
        "CAD_PRIZ": _b_priz,
        "CAD_DATA": _b_data,
        "CAD_DEDEKTOR": _b_dedektor,
        "CAD_CAGRI": _b_cagri,
        "CAD_SES": _b_ses,
        "CAD_HOPARLOR": _b_hoparlor,
        "CAD_ARMATUR": _b_armatur,
        "CAD_ANAHTAR": _b_anahtar,
        "CAD_KAMERA": _b_kamera,
        "CAD_ZAYIF": _b_zayif,
        "CAD_PANO": _b_pano,
        "CAD_RACK": _b_rack,
    }
    for name, fn in builders.items():
        if name not in names:
            fn(doc, color)


def _new_block(doc, name: str):
    return doc.blocks.new(name=name)


def _b_priz(doc, color):
    blk = _new_block(doc, "CAD_PRIZ")
    blk.add_circle((0, 0), 0.12, dxfattribs={"color": color})
    blk.add_line((-0.12, 0), (0.12, 0), dxfattribs={"color": color})
    _text(blk, (0, 0.28), 0.14, "P", color)


def _b_data(doc, color):
    blk = _new_block(doc, "CAD_DATA")
    s = 0.10
    blk.add_lwpolyline(
        [(-s, -s), (s, -s), (s, s), (-s, s)], close=True, dxfattribs={"color": color}
    )
    blk.add_line((0, -s), (0, s), dxfattribs={"color": color})
    _text(blk, (0, 0.26), 0.14, "D", color)


def _b_dedektor(doc, color):
    blk = _new_block(doc, "CAD_DEDEKTOR")
    blk.add_circle((0, 0), 0.15, dxfattribs={"color": color})
    blk.add_circle((0, 0), 0.07, dxfattribs={"color": color})
    for ang in (0, 90, 180, 270):
        a = math.radians(ang)
        blk.add_line(
            (0.07 * math.cos(a), 0.07 * math.sin(a)),
            (0.15 * math.cos(a), 0.15 * math.sin(a)),
            dxfattribs={"color": color},
        )


def _b_cagri(doc, color):
    blk = _new_block(doc, "CAD_CAGRI")
    s = 0.10
    blk.add_lwpolyline(
        [(-s, -s), (s, -s), (s, s), (-s, s)], close=True, dxfattribs={"color": color}
    )
    blk.add_line((-s, s), (s, -s), dxfattribs={"color": color})
    _text(blk, (0, 0.26), 0.13, "YB", color)


def _b_ses(doc, color):
    blk = _new_block(doc, "CAD_SES")
    blk.add_circle((0, 0), 0.13, dxfattribs={"color": color})
    blk.add_arc((0, 0), 0.20, -40, 40, dxfattribs={"color": color})
    blk.add_arc((0, 0), 0.26, -40, 40, dxfattribs={"color": color})


def _b_hoparlor(doc, color):
    blk = _new_block(doc, "CAD_HOPARLOR")
    # hoparlor konisi: dikdortgen + ucgen
    blk.add_lwpolyline(
        [(-0.20, -0.07), (-0.06, -0.07), (-0.06, 0.07), (-0.20, 0.07)],
        close=True, dxfattribs={"color": color},
    )
    blk.add_lwpolyline(
        [(-0.06, -0.14), (0.16, -0.24), (0.16, 0.24), (-0.06, 0.14)],
        close=True, dxfattribs={"color": color},
    )
    _text(blk, (0, 0.38), 0.13, "H", color)


def _b_armatur(doc, color):
    blk = _new_block(doc, "CAD_ARMATUR")
    blk.add_circle((0, 0), 0.15, dxfattribs={"color": color})
    r = 0.15 / math.sqrt(2)
    blk.add_line((-r, -r), (r, r), dxfattribs={"color": color})
    blk.add_line((-r, r), (r, -r), dxfattribs={"color": color})


def _b_anahtar(doc, color):
    blk = _new_block(doc, "CAD_ANAHTAR")
    blk.add_circle((0, 0), 0.10, dxfattribs={"color": color})
    blk.add_line((0, 0), (0.14, 0.10), dxfattribs={"color": color})
    _text(blk, (0, -0.24), 0.12, "S", color)


def _b_kamera(doc, color):
    blk = _new_block(doc, "CAD_KAMERA")
    # govde + merkez (bakis -Y yonunde sayilir; yerlesimde rotasyon eklenir)
    blk.add_lwpolyline(
        [(-0.14, -0.08), (0.10, -0.08), (0.10, 0.08), (-0.14, 0.08)],
        close=True, dxfattribs={"color": color},
    )
    blk.add_lwpolyline(
        [(0.10, -0.06), (0.22, -0.10), (0.22, 0.10), (0.10, 0.06)],
        close=True, dxfattribs={"color": color},
    )
    blk.add_circle((-0.14, 0), 0.05, dxfattribs={"color": color})


def _b_zayif(doc, color):
    blk = _new_block(doc, "CAD_ZAYIF")
    s = 0.10
    blk.add_lwpolyline(
        [(-s, -s), (s, -s), (s, s), (-s, s)], close=True, dxfattribs={"color": color}
    )
    _text(blk, (0, 0), 0.13, "Z", color)


def _b_pano(doc, color):
    blk = _new_block(doc, "CAD_PANO")
    blk.add_lwpolyline(
        [(-1.0, -0.4), (1.0, -0.4), (1.0, 0.4), (-1.0, 0.4)],
        close=True, dxfattribs={"color": color},
    )
    blk.add_line((-1.0, 0.15), (1.0, 0.15), dxfattribs={"color": color})
    _text(blk, (0, -0.12), 0.22, "PANO", color)


def _b_rack(doc, color):
    blk = _new_block(doc, "CAD_RACK")
    blk.add_lwpolyline(
        [(-0.5, -0.5), (0.5, -0.5), (0.5, 0.5), (-0.5, 0.5)],
        close=True, dxfattribs={"color": color},
    )
    for y in (-0.25, 0.0, 0.25):
        blk.add_line((-0.4, y), (0.4, y), dxfattribs={"color": color})
    _text(blk, (0, 0.72), 0.18, "RACK", color)
