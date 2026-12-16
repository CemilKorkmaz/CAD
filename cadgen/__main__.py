"""Komut satiri arayuzu: python -m cadgen ... veya cadgen ..."""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

from .pipeline import DEFAULT_DISCIPLINES, run_pipeline


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(
        prog="cadgen",
        description="Referans BricsCAD projesinden ogrenip mimari projeye "
                    "7 disiplinli tesisat cizimleri uretir.",
    )
    p.add_argument("--reference", "-r", required=True,
                   help="Referans (ogrnek) proje: DWG veya DXF")
    p.add_argument("--architecture", "-a", required=True,
                   help="Mimari (bos) proje: DWG veya DXF")
    p.add_argument("--output", "-o", required=True,
                   help="Cikti klasoru")
    p.add_argument("--rules", help="Kural tablosu (JSON). Verilmezse varsayilan + ogrenme")
    p.add_argument("--symbols",
                   help="Sembol kütüphanesi (DWG/DXF): cihazlar bu bloklardan kullanilir")
    p.add_argument("--disciplines", nargs="*", default=DEFAULT_DISCIPLINES,
                   help="Uretilecek disiplinler (varsayilan: priz data yangin anons "
                        "aydinlatma cctv zayif)")
    p.add_argument("--no-learn", action="store_true",
                   help="Ogrenmeyi kapat (sadece kural tablosunu kullan)")
    p.add_argument("--dxf-only", action="store_true",
                   help="DWG yerine DXF ciktisi (ODA gerekmez)")
    p.add_argument("--gui", action="store_true",
                   help="Grafik arayuzu ac (CADGen.exe ayni isi yapar)")
    args = p.parse_args(argv)

    if args.gui:
        print("Grafik arayüz açılıyor... (Not: CADGen.exe bununla aynı programdır; "
              "GUI'yi istiyorsanız doğrudan CADGen.exe'yi çalıştırmanız yeterli.)",
              file=sys.stderr)
        from .gui import launch
        return launch()

    def progress(msg: str, frac: float):
        bar = int(frac * 30)
        print(f"\r[{'#' * bar}{'.' * (30 - bar)}] {msg}", end="", flush=True)

    try:
        res = run_pipeline(
            reference=args.reference,
            architecture=args.architecture,
            output_dir=args.output,
            rules_path=args.rules,
            disciplines=args.disciplines,
            learn=not args.no_learn,
            symbols_path=args.symbols,
            want_dwg=not args.dxf_only,
            progress=progress,
        )
    except Exception as exc:
        print(f"\n[HATA] {exc}", file=sys.stderr)
        return 1
    print()
    for line in res.summary_lines():
        print(line)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
