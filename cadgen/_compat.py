"""Ezdxf uyusumu: numpy yoksa C uzantili hizli matematigi kapatip saf Python
matematige duser (PyInstaller'da C dosyalarina ihtiyac kalmaz).

Modul, `import ezdxf` once `cadgen` icinde cagrilmalidir.
"""
from __future__ import annotations

import os


def configure_ezdxf() -> None:
    """Numpy kurulu degilse ezdxf'nin C uzantilarini devre disi birakir.

    ezdxf/acc/__init__.py yalniz 'vector' modulunu deneyip USE_C_EXT belirler;
    'ezdxf.math._ctypes' ise numpy bagimli 'matrix44' dahil tum C modullerini
    import eder. Numpy yoksa ikinci import patlar. EZDXF_DISABLE_C_EXT=1 ile
    ikisi de saf Python yolunu kullanir ve hata olusmaz.
    """
    if os.environ.get("EZDXF_DISABLE_C_EXT", "").lower() in ("1", "true", "yes"):
        return
    try:
        import numpy  # noqa: F401
    except Exception:
        os.environ["EZDXF_DISABLE_C_EXT"] = "1"
