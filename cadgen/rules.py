"""Kural modeli: 7 disiplin icin varsayilan kurallar + yukleme/kaydetme/ogrenme birlestirme.

rules.json kullanici tarafindan duzenlenebilir; ogrenme sonrasi
rules_learned.json olusturulur ve bir sonraki calistirmada --rules ile
kullanilabilir.
"""
from __future__ import annotations

import copy
import json
from pathlib import Path
from typing import Any

Rules = dict[str, Any]

DEFAULT_RULES: Rules = {
    "version": 1,
    "units": "m",
    "base_layers": [],  # bos birakilirsa mimarinin tum katmanlari kopyalanir
    "disciplines": {
        "priz": {
            "enabled": True,
            "title": "PRİZ",
            "index": 1,
            "layers": {"device": "E-PRIZ", "cable": "E-PRIZ-KBL",
                       "panel": "E-PRIZ-PANO", "text": "E-PRIZ-YAZI"},
            "colors": {"device": 1, "cable": 1, "panel": 1, "text": 7},
            "panel": {"room_types": ["pano"], "label_contains": ["pano"],
                      "fallback_room_types": ["koridor", "giris", "salon"],
                      "name": "PRİZ PANOSU", "symbol": "CAD_PANO"},
            "devices": [
                {
                    "type": "priz_1g",
                    "name": "Priz 1G",
                    "symbol": "CAD_PRIZ",
                    "mode": "wall",
                    "inset": 0.15,
                    "count_by_room": {
                        "*": 4, "salon": 6, "mutfak": 6, "yatak": 4, "cocuk": 4,
                        "ofis": 6, "toplanti": 6, "koridor": 2, "giris": 2,
                        "banyo": 2, "wc": 1, "depo": 1, "bilinmeyen": 0,
                    },
                    "numbering": "P{n:02d}",
                },
            ],
            "routing": {"enabled": True},
            "schedule": {"enabled": True, "title": "PRİZ MALZEME LİSTESİ"},
        },
        "data": {
            "enabled": True,
            "title": "DATA",
            "index": 2,
            "layers": {"device": "E-DATA", "cable": "E-DATA-KBL",
                       "panel": "E-DATA-RACK", "text": "E-DATA-YAZI"},
            "colors": {"device": 5, "cable": 5, "panel": 5, "text": 7},
            "panel": {"room_types": ["pano", "depo"], "label_contains": ["data", "rack", "sunucu"],
                      "fallback_room_types": ["ofis", "depo", "koridor"],
                      "name": "DATA RACK", "symbol": "CAD_RACK"},
            "devices": [
                {
                    "type": "data_rj45",
                    "name": "RJ45 Data Noktası",
                    "symbol": "CAD_DATA",
                    "mode": "wall",
                    "inset": 0.15,
                    "count_by_room": {
                        "*": 2, "salon": 4, "ofis": 6, "toplanti": 6,
                        "yatak": 2, "cocuk": 2, "mutfak": 1, "koridor": 1,
                        "bilinmeyen": 0,
                    },
                    "numbering": "D{n:02d}",
                },
            ],
            "routing": {"enabled": True},
            "schedule": {"enabled": True, "title": "DATA MALZEME LİSTESİ"},
        },
        "yangin": {
            "enabled": True,
            "title": "YANGIN",
            "index": 3,
            "layers": {"device": "E-YANGIN", "cable": "E-YANGIN-KBL",
                       "panel": "E-YANGIN-PANO", "text": "E-YANGIN-YAZI"},
            "colors": {"device": 30, "cable": 30, "panel": 30, "text": 7},
            "panel": {"room_types": ["giris", "pano"], "label_contains": ["yangin", "yangın"],
                      "fallback_room_types": ["giris", "koridor"],
                      "name": "YANGIN PANELİ (FACP)", "symbol": "CAD_PANO"},
            "devices": [
                {
                    "type": "dedektor",
                    "name": "Duman Dedektörü",
                    "symbol": "CAD_DEDEKTOR",
                    "mode": "ceiling",
                    "inset": 0.0,
                    "count_by_room": {"*": 1, "salon": 3, "mutfak": 2, "ofis": 3,
                                      "toplanti": 2, "koridor": 3, "bilinmeyen": 0},
                    "numbering": "YD{n:02d}",
                },
                {
                    "type": "cagri_butonu",
                    "name": "Çağrı Butonu",
                    "symbol": "CAD_CAGRI",
                    "mode": "wall",
                    "inset": 0.15,
                    "count_by_room": {"*": 0, "giris": 1, "koridor": 1, "salon": 1,
                                      "ofis": 1, "bilinmeyen": 0},
                    "numbering": "YB{n:02d}",
                },
                {
                    "type": "sesli_uyari",
                    "name": "Sesli Uyarı Cihazı",
                    "symbol": "CAD_SES",
                    "mode": "ceiling",
                    "inset": 0.0,
                    "count_by_room": {"*": 0, "koridor": 2, "giris": 1, "salon": 1,
                                      "ofis": 1, "bilinmeyen": 0},
                    "numbering": "YS{n:02d}",
                },
            ],
            "routing": {"enabled": True},
            "schedule": {"enabled": True, "title": "YANGIN MALZEME LİSTESİ"},
        },
        "anons": {
            "enabled": True,
            "title": "ANONS",
            "index": 4,
            "layers": {"device": "E-ANONS", "cable": "E-ANONS-KBL",
                       "panel": "E-ANONS-PANO", "text": "E-ANONS-YAZI"},
            "colors": {"device": 6, "cable": 6, "panel": 6, "text": 7},
            "panel": {"room_types": ["pano", "depo"], "label_contains": ["anons", "amfi", "rack"],
                      "fallback_room_types": ["depo", "koridor"],
                      "name": "ANONS AMFİSİ", "symbol": "CAD_RACK"},
            "devices": [
                {
                    "type": "hoparlor",
                    "name": "Hoparlör",
                    "symbol": "CAD_HOPARLOR",
                    "mode": "ceiling",
                    "inset": 0.0,
                    "count_by_room": {"*": 0, "bilinmeyen": 0},
                    "count_by_area_m2": 45.0,  # her 45 m2'de 1 adet (min 1)
                    "numbering": "H{n:02d}",
                },
            ],
            "routing": {"enabled": True},
            "schedule": {"enabled": True, "title": "ANONS MALZEME LİSTESİ"},
        },
        "aydinlatma": {
            "enabled": True,
            "title": "AYDINLATMA",
            "index": 5,
            "layers": {"device": "E-AYDINLATMA", "cable": "E-AYDINLATMA-KBL",
                       "panel": "E-AYDINLATMA-PANO", "text": "E-AYDINLATMA-YAZI",
                       "switch": "E-AYDINLATMA-SW"},
            "colors": {"device": 2, "cable": 2, "panel": 2, "text": 7, "switch": 2},
            "panel": {"room_types": ["pano"], "label_contains": ["pano", "elektrik"],
                      "fallback_room_types": ["koridor", "giris"],
                      "name": "AYDINLATMA PANOSU", "symbol": "CAD_PANO"},
            "devices": [
                {
                    "type": "armatur",
                    "name": "Armatür",
                    "symbol": "CAD_ARMATUR",
                    "mode": "ceiling",
                    "inset": 0.0,
                    "count_by_room": {"*": 0, "bilinmeyen": 0},
                    "count_by_area_m2": 12.0,
                    "numbering": "L{n:02d}",
                },
                {
                    "type": "anahtar",
                    "name": "Anahtar",
                    "symbol": "CAD_ANAHTAR",
                    "mode": "wall",
                    "inset": 0.15,
                    "count_by_room": {"*": 1, "bilinmeyen": 0},
                    "numbering": "S{n:02d}",
                },
            ],
            "routing": {"enabled": True},
            "schedule": {"enabled": True, "title": "AYDINLATMA MALZEME LİSTESİ"},
        },
        "cctv": {
            "enabled": True,
            "title": "CCTV",
            "index": 6,
            "layers": {"device": "E-CCTV", "cable": "E-CCTV-KBL",
                       "panel": "E-CCTV-NVR", "text": "E-CCTV-YAZI"},
            "colors": {"device": 8, "cable": 8, "panel": 8, "text": 7},
            "panel": {"room_types": ["pano", "depo"], "label_contains": ["cctv", "nvr", "rack", "guvenlik"],
                      "fallback_room_types": ["depo", "ofis"],
                      "name": "NVR / CCTV PANOSU", "symbol": "CAD_RACK"},
            "devices": [
                {
                    "type": "kamera",
                    "name": "Kamera",
                    "symbol": "CAD_KAMERA",
                    "mode": "corner",
                    "inset": 0.45,
                    "count_by_room": {"*": 0, "giris": 1, "koridor": 2, "depo": 1,
                                      "salon": 1, "mutfak": 1, "ofis": 1, "bilinmeyen": 0},
                    "numbering": "KM{n:02d}",
                },
            ],
            "routing": {"enabled": True},
            "schedule": {"enabled": True, "title": "CCTV MALZEME LİSTESİ"},
        },
        "zayif": {
            "enabled": True,
            "title": "ZAYIF AKIM",
            "index": 7,
            "layers": {"device": "E-ZAYIF", "cable": "E-ZAYIF-KBL",
                       "panel": "E-ZAYIF-PANO", "text": "E-ZAYIF-YAZI"},
            "colors": {"device": 4, "cable": 4, "panel": 4, "text": 7},
            "panel": {"room_types": ["pano", "depo"], "label_contains": ["zayif", "zayıf", "telefon"],
                      "fallback_room_types": ["depo", "koridor"],
                      "name": "ZAYIF AKIM PANOSU", "symbol": "CAD_PANO"},
            "devices": [
                {
                    "type": "zayif_nokta",
                    "name": "Zayıf Akım Noktası (TV/Tel/İnterkom)",
                    "symbol": "CAD_ZAYIF",
                    "mode": "wall",
                    "inset": 0.15,
                    "count_by_room": {"*": 1, "salon": 3, "yatak": 2, "cocuk": 2,
                                      "ofis": 2, "toplanti": 1, "bilinmeyen": 0},
                    "numbering": "Z{n:02d}",
                },
            ],
            "routing": {"enabled": True},
            "schedule": {"enabled": True, "title": "ZAYIF AKIM MALZEME LİSTESİ"},
        },
    },
}


def default_rules() -> Rules:
    return copy.deepcopy(DEFAULT_RULES)


def load_rules(path: str | Path) -> Rules:
    p = Path(path)
    if not p.exists():
        return default_rules()
    with open(p, "r", encoding="utf-8") as f:
        data = json.load(f)
    return merge_rules(default_rules(), data)


def save_rules(rules: Rules, path: str | Path) -> None:
    p = Path(path)
    p.parent.mkdir(parents=True, exist_ok=True)
    with open(p, "w", encoding="utf-8") as f:
        json.dump(rules, f, ensure_ascii=False, indent=2)


def merge_rules(base: Rules, override: Rules) -> Rules:
    """override icindeki degerleri base'e kopyalar (disciplin/device seviyesinde derin)."""
    out = copy.deepcopy(base)
    for k, v in override.items():
        if k != "disciplines":
            out[k] = v
    for dname, dover in (override.get("disciplines") or {}).items():
        dbase = out["disciplines"].get(dname)
        if dbase is None:
            out["disciplines"][dname] = copy.deepcopy(dover)
            continue
        for k, v in dover.items():
            if k == "devices":
                continue
            dbase[k] = v
        # cihazlari type'a gore birlestir
        base_devs = {d.get("type"): d for d in dbase.get("devices", [])}
        for dev in dover.get("devices", []):
            t = dev.get("type")
            if t in base_devs:
                base_devs[t].update(dev)
            else:
                dbase.setdefault("devices", []).append(copy.deepcopy(dev))
    return out


def resolve_count(device: dict, room_type: str, room_area: float) -> int:
    """Oda tipi / alana gore cihaz sayisi.

    count_by_room onceliklidir; count_by_area_m2 tanimliysa (alan bazli cihaz:
    armatur, hoparlor) orneklem sayisi alandan hesaplanir ve cbr sifir ise
    alan kurali tek basina gecerli olur.
    """
    import math

    cbr = device.get("count_by_room") or {}
    if room_type in cbr:
        n = int(cbr[room_type])
    elif "*" in cbr:
        n = int(cbr["*"])
    else:
        n = 0
    area_mode = device.get("count_by_area_m2")
    if area_mode and room_area > 0:
        n_area = max(1, math.ceil(room_area / float(area_mode)))
        n = n_area if n == 0 else max(n, n_area)
    return int(max(0, n))
