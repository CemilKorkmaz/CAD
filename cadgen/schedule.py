"""Malzeme/cizim listeleri: cizim yapisina eklenen basit CAD tablosu."""
from __future__ import annotations

from dataclasses import dataclass, field

import ezdxf

from .geometry import Vec2

ROW_H = 0.32
TEXT_H = 0.20
PAD = 0.10


@dataclass
class ScheduleRow:
    tag: str
    device_name: str
    room: str


@dataclass
class ScheduleData:
    title: str
    columns: list[str]
    rows: list[ScheduleRow] = field(default_factory=list)
    summary: list[tuple[str, str]] = field(default_factory=list)  # (etiket, deger)


def draw_schedule(msp, data: ScheduleData, origin: Vec2,
                  col_widths: list[float] | None = None,
                  layer: str = "0", color: int = 7,
                  scale: float = 1.0) -> Vec2:
    """Tabloyu origin (sol alt) noktasina cizer; alt siniri dondurur.

    row_h/text_h/pad metre tanimlidir; scale = cizim birimi / metre.
    """
    if not data.columns:
        return origin
    row_h = ROW_H * scale
    text_h = TEXT_H * scale
    pad = PAD * scale
    n = len(data.columns)
    if col_widths is None:
        # otomatik genislik
        col_widths = []
        for ci, cname in enumerate(data.columns):
            w = max(len(cname) * text_h * 0.6, 1.2 * scale)
            for r in data.rows:
                val = (r.tag, r.device_name, r.room)[ci] if ci < 3 else ""
                w = max(w, len(str(val)) * text_h * 0.6 + 0.2 * scale)
            col_widths.append(max(1.0 * scale, w))
    total_w = sum(col_widths)

    x0, y = origin
    line_attribs = {"layer": layer, "color": color}
    text_attribs = {"layer": layer, "color": color, "height": text_h}

    def hline(yy: float, xa: float, xb: float):
        msp.add_line((xa, yy), (xb, yy), dxfattribs=line_attribs)

    def put_text(px: float, py: float, content: str, align_left: bool = True):
        t = msp.add_text(content, dxfattribs=dict(text_attribs, insert=(px, py)))
        from ezdxf.enums import TextEntityAlignment
        t.set_placement((px, py),
                        align=TextEntityAlignment.LEFT if align_left
                        else TextEntityAlignment.MIDDLE_CENTER)

    # baslik
    hline(y + row_h, x0, x0 + total_w)
    put_text(x0 + pad, y + row_h * 0.3, data.title)
    hline(y, x0, x0 + total_w)
    y -= row_h

    # kolon basliklari
    hline(y, x0, x0 + total_w)
    cx = x0
    for i, cname in enumerate(data.columns):
        put_text(cx + pad, y + row_h * 0.3, cname)
        cx += col_widths[i]
        msp.add_line((cx, y), (cx, y + row_h), dxfattribs=line_attribs)
    y -= row_h

    # satirlar
    for r in data.rows:
        hline(y, x0, x0 + total_w)
        vals = [r.tag, r.device_name, r.room]
        cx = x0
        for i in range(n):
            v = vals[i] if i < len(vals) else ""
            put_text(cx + pad, y + row_h * 0.3, str(v))
            cx += col_widths[i]
            if i < n - 1:
                msp.add_line((cx, y), (cx, y + row_h), dxfattribs=line_attribs)
        y -= row_h

    # ozet
    if data.summary:
        hline(y, x0, x0 + total_w)
        put_text(x0 + pad, y + row_h * 0.3, data.summary[0][0])
        put_text(x0 + total_w - pad - len(str(data.summary[0][1])) * text_h * 0.6,
                 y + row_h * 0.3, str(data.summary[0][1]))
        y -= row_h
        for label, value in data.summary[1:]:
            hline(y, x0, x0 + total_w)
            put_text(x0 + pad, y + row_h * 0.3, label)
            put_text(x0 + total_w - pad - len(str(value)) * text_h * 0.6,
                     y + row_h * 0.3, str(value))
            y -= row_h
    hline(y, x0, x0 + total_w)
    # dis cerceve sol
    msp.add_line((x0, y), (x0, origin[1] + row_h), dxfattribs=line_attribs)
    msp.add_line((x0 + total_w, y), (x0 + total_w, origin[1] + row_h),
                 dxfattribs=line_attribs)
    return (x0, y)
