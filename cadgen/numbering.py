"""Cihaz numaralandirmasi: sablon (orn. 'P{n:02d}') uygulamasi."""
from __future__ import annotations


def format_tag(template: str, n: int, room_name: str = "") -> str:
    """'P{n:02d}' gibi sablonlari formatlar; {room} oda adi ile degistirilir."""
    try:
        tag = template.format(n=n, room=room_name)
    except (KeyError, IndexError, ValueError):
        tag = f"{template}{n}"
    return tag


def make_counter(template: str):
    """Sablon icin artan sayac uretir."""
    state = {"n": 0}

    def next_tag(room_name: str = "") -> str:
        state["n"] += 1
        return format_tag(template, state["n"], room_name)

    return next_tag
