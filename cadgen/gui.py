"""CADGen grafik arayuzu — sekmeli, yönetmelikli, kural duzenleyici.

Sekmeler:
  Girdiler    dosya secimi, disiplin secimi
  Kurallar    disiplin bazli kilit kurallar + JSON duzenleme
  Calistir    tek tikla uretim + canli durum
  Talimatlar  Türkiye mevzuati kılavuzu (7 disiplin)

Not: Tkinter nesnelerine baska thread'den dokunulmaz; is parcasi kuyruga
yazar, ana dongu (after/poll) okur.
"""
from __future__ import annotations

import json
import queue
import threading
import tkinter as tk
from pathlib import Path
from tkinter import filedialog, messagebox, scrolledtext, ttk

from . import regulations
from .pipeline import DEFAULT_DISCIPLINES, run_pipeline
from .rules import Rules, default_rules, load_rules, save_rules

DISC_TITLES = {
    "priz": "Priz", "data": "Data", "yangin": "Yangın", "anons": "Anons",
    "aydinlatma": "Aydınlatma", "cctv": "CCTV", "zayif": "Zayıf Akım",
}
DISC_ICONS = {
    "priz": "🔌", "data": "🖧", "yangin": "🚨", "anons": "🔊",
    "aydinlatma": "💡", "cctv": "📷", "zayif": "📡",
}

# Renk paleti
ARKA = "#eef2f7"
PANEL = "#ffffff"
BASLIK = "#1c3d5a"
VURGU = "#e8712d"
YESIL = "#2f8f5b"
KIZIL = "#c0392b"
GRI = "#5b6b7b"
KARANLIK = "#1e2a38"

FONT = ("Segoe UI", 10)
FONT_B = ("Segoe UI", 10, "bold")
FONT_T = ("Segoe UI", 13, "bold")
MONO = ("Consolas", 9)


class App(tk.Tk):
    def __init__(self):
        super().__init__()
        self.title("CADGen — Otomatik Tesisat Çizim Üretici")
        self.geometry("980x700")
        self.configure(bg=ARKA)

        self.ref_var = tk.StringVar()
        self.arch_var = tk.StringVar()
        self.out_var = tk.StringVar()
        self.rules_var = tk.StringVar()
        self.symbols_var = tk.StringVar()
        self.learn_var = tk.BooleanVar(value=True)
        self.dwg_var = tk.BooleanVar(value=True)
        self.disc_vars: dict[str, tk.BooleanVar] = {
            d: tk.BooleanVar(value=True) for d in DEFAULT_DISCIPLINES
        }
        self.help_var = tk.StringVar(value="priz")

        self._queue: queue.Queue = queue.Queue()
        self._running = False
        self._setup_style()
        self._build()
        self.after(100, self._poll_queue)

    # ---------------------------------------------------------------- still
    def _setup_style(self):
        st = ttk.Style(self)
        try:
            st.theme_use("clam")
        except Exception:
            pass
        st.configure(".", background=ARKA, foreground="#222", font=FONT)
        st.configure("TFrame", background=ARKA)
        st.configure("Panel.TFrame", background=PANEL)
        st.configure("Card.TFrame", background=PANEL)
        st.configure("TLabel", background=ARKA, font=FONT)
        st.configure("Panel.TLabel", background=PANEL)
        st.configure("Card.TLabel", background=PANEL)
        st.configure("Title.TLabel", background=ARKA, foreground=BASLIK, font=FONT_T)
        st.configure("Sub.TLabel", background=ARKA, foreground=GRI)
        st.configure("CardHead.TLabel", background=PANEL, foreground=BASLIK,
                     font=FONT_B)
        st.configure("TCheckbutton", background=ARKA, font=FONT)
        st.configure("Panel.TCheckbutton", background=PANEL, font=FONT)
        st.configure("TButton", font=FONT, padding=5)
        st.configure("Accent.TButton", background=VURGU, foreground="white",
                     font=FONT_B, padding=8)
        st.configure("Green.TButton", background=YESIL, foreground="white",
                     font=FONT_B, padding=8)
        st.configure("TNotebook", background=ARKA)
        st.configure("TNotebook.Tab", font=FONT_B, padding=(14, 8))
        st.map("TNotebook.Tab",
               background=[("selected", PANEL), ("!selected", ARKA)],
               foreground=[("selected", BASLIK), ("!selected", GRI)])
        st.configure("Horizontal.TProgressbar", troughcolor="#d5dde6",
                     background=VURGU, thickness=16)
        st.configure("TLabelframe", background=PANEL, font=FONT_B)
        st.configure("TLabelframe.Label", background=ARKA, foreground=BASLIK,
                     font=FONT_B)

    # ------------------------------------------------------------- pencere
    def _build(self):
        self._build_header()
        nb = ttk.Notebook(self)
        nb.pack(fill="both", expand=True, padx=10, pady=(0, 8))
        self.tab_inputs = ttk.Frame(nb, style="Panel.TFrame")
        self.tab_rules = ttk.Frame(nb, style="Panel.TFrame")
        self.tab_run = ttk.Frame(nb, style="Panel.TFrame")
        self.tab_help = ttk.Frame(nb, style="Panel.TFrame")
        nb.add(self.tab_inputs, text="   📁  Girdiler")
        nb.add(self.tab_rules, text="   ⚙️  Kurallar")
        nb.add(self.tab_run, text="   ▶️  Çalıştır")
        nb.add(self.tab_help, text="   📖  Talimatlar")
        self._build_inputs()
        self._build_rules()
        self._build_run()
        self._build_help()

    def _build_header(self):
        h = ttk.Frame(self, style="Panel.TFrame")
        h.pack(fill="x", padx=10, pady=(10, 4))
        h.configure(style="Panel.TFrame")
        ttk.Label(h, text="🏗️  CADGen", style="Title.TLabel").pack(side="left", padx=14, pady=10)
        ttk.Label(h,
                  text="Referans projeden öğrenir, mimari projeye 7 ayrı disiplin çizer",
                  style="Sub.TLabel").pack(side="left", padx=6)

    # ------------------------------------------------------------- girdiler
    def _build_inputs(self):
        t = self.tab_inputs
        pad = {"padx": 12, "pady": 6}

        kutu = ttk.LabelFrame(t, text="Dosyalar", padding=12)
        kutu.pack(fill="x", **pad)
        rows = [
            ("Referans proje (DWG/DXF):", self.ref_var, "file"),
            ("Mimari proje (DWG/DXF):", self.arch_var, "file"),
            ("Çıktı klasörü:", self.out_var, "dir"),
            ("Kural tablosu (JSON, opsiyonel):", self.rules_var, "json"),
            ("Sembol kütüphanesi (DWG/DXF, opsiyonel):", self.symbols_var, "file"),
        ]
        for i, (label, var, tip) in enumerate(rows):
            ttk.Label(kutu, text=label, style="Panel.TLabel").grid(
                row=i, column=0, sticky="w", padx=(0, 8), pady=4)
            ttk.Entry(kutu, textvariable=var, width=58).grid(
                row=i, column=1, sticky="we", pady=4)
            ttk.Button(kutu, text="Seç…", width=8,
                       command=lambda v=var, tp=tip: self._pick(v, tp)).grid(
                row=i, column=2, padx=(8, 0), pady=4)
        kutu.columnconfigure(1, weight=1)

        sec = ttk.LabelFrame(t, text="Seçenekler", padding=12)
        sec.pack(fill="x", **pad)
        ttk.Checkbutton(sec, text="Referanstan kural öğren (önerilen)",
                        variable=self.learn_var,
                        style="Panel.TCheckbutton").grid(row=0, column=0, sticky="w")
        ttk.Checkbutton(sec, text="DWG çıktısı (ODA yoksa otomatik DXF)",
                        variable=self.dwg_var,
                        style="Panel.TCheckbutton").grid(row=0, column=1, sticky="w", padx=20)

        dframe = ttk.LabelFrame(t, text="Disiplinler", padding=12)
        dframe.pack(fill="both", expand=True, **pad)
        inner = ttk.Frame(dframe, style="Panel.TFrame")
        inner.pack(fill="both", expand=True)
        for i, d in enumerate(DEFAULT_DISCIPLINES):
            ttk.Checkbutton(inner, text=f"{DISC_ICONS[d]}  {DISC_TITLES[d]}",
                            variable=self.disc_vars[d],
                            style="Panel.TCheckbutton").grid(
                row=i // 4, column=i % 4, sticky="w", padx=14, pady=6)

    def _pick(self, var: tk.StringVar, tip: str):
        if tip == "file":
            f = filedialog.askopenfilename(
                filetypes=[("CAD dosyaları", "*.dwg *.dxf"), ("DXF", "*.dxf"),
                           ("DWG", "*.dwg")])
            if f:
                var.set(f)
        elif tip == "dir":
            d = filedialog.askdirectory()
            if d:
                var.set(d)
        elif tip == "json":
            f = filedialog.askopenfilename(filetypes=[("JSON", "*.json")])
            if f:
                var.set(f)

    # -------------------------------------------------------------- kurallar
    def _build_rules(self):
        t = self.tab_rules
        pad = {"padx": 12, "pady": 6}
        ttk.Label(t, text="Disiplin bazlı kilit kurallar (Türkiye mevzuatı)",
                  style="Title.TLabel").pack(anchor="w", **pad)

        c = ttk.Frame(t, style="Panel.TFrame")
        c.pack(fill="both", expand=True, padx=12, pady=6)
        sol = ttk.Frame(c, style="Panel.TFrame")
        sol.pack(side="left", fill="y", padx=(0, 8))
        ttk.Label(sol, text="Disiplin", style="CardHead.TLabel").pack(anchor="w", pady=(0, 4))
        self.rule_list = tk.Listbox(sol, width=22, height=14, font=FONT,
                                    activestyle="none", selectbackground=BASLIK,
                                    selectforeground="white")
        for d in DEFAULT_DISCIPLINES:
            self.rule_list.insert("end", f"{DISC_ICONS[d]}  {DISC_TITLES[d]}")
        self.rule_list.pack(fill="y")
        self.rule_list.bind("<<ListboxSelect>>", self._show_rule)

        sag = ttk.LabelFrame(c, text="Kilit Kurallar", padding=12)
        sag.pack(side="left", fill="both", expand=True)
        self.rule_text = scrolledtext.ScrolledText(sag, wrap="word", height=18,
                                                   font=FONT, bg="#fbfdff")
        self.rule_text.pack(fill="both", expand=True)

        bar = ttk.Frame(t, style="Panel.TFrame")
        bar.pack(fill="x", padx=12, pady=6)
        ttk.Button(bar, text="Kural Tablosunu Düzenle (JSON)",
                   command=self._edit_rules).pack(side="left")
        ttk.Button(bar, text="Yönetmelik Kılavuzunu Aç",
                   command=lambda: self.tab_rules.master.select(3)).pack(side="left", padx=8)

        self._show_rule(None)

    def _show_rule(self, _ev=None):
        sel = self.rule_list.curselection()
        if not sel:
            return
        d = DEFAULT_DISCIPLINES[sel[0]]
        v = regulations.TR_RULES[d]
        txt = [f"{v['title']}", "=" * 46, "",
               "DAYANAK:", ]
        txt += [f"   • {r}: {regulations.TR_REFERENCES[r]}" for r in v["refs"]]
        txt += ["", "KILIT KURALLAR:"]
        txt += [f"   {i}. {k}" for i, k in enumerate(v["rules"], 1)]
        self.rule_text.delete("1.0", "end")
        self.rule_text.insert("1.0", "\n".join(txt))

    # ------------------------------------------------------------ calistir
    def _build_run(self):
        t = self.tab_run
        pad = {"padx": 12, "pady": 6}
        bar = ttk.Frame(t, style="Panel.TFrame")
        bar.pack(fill="x", **pad)
        self.run_btn = ttk.Button(bar, text="▶  ÇALIŞTIR", style="Accent.TButton",
                                  command=self._run)
        self.run_btn.pack(side="left")
        ttk.Button(bar, text="📂 Çıktıyı Aç", command=self._open_out).pack(side="left", padx=10)
        ttk.Label(bar, text="Tek tık: dosyaları seç, ÇALIŞTIR'a bas.",
                  style="Sub.TLabel").pack(side="right")

        self.progress = ttk.Progressbar(t, mode="determinate")
        self.progress.pack(fill="x", padx=12, pady=6)

        kutu = ttk.LabelFrame(t, text="Durum", padding=8)
        kutu.pack(fill="both", expand=True, padx=12, pady=6)
        self.log = scrolledtext.ScrolledText(kutu, height=16, wrap="word",
                                             font=MONO, bg=KARANLIK, fg="#9fe8b0",
                                             insertbackground="white")
        self.log.pack(fill="both", expand=True)
        self.log.insert("1.0",
                        "Hazır. Girdiler sekmesinden dosyaları seçip ÇALIŞTIR'a basın.\n"
                        "DXF girdi → anında; DWG girdi → ODA File Converter gerekir.\n")

    # ------------------------------------------------------------ yardim
    def _build_help(self):
        t = self.tab_help
        pad = {"padx": 12, "pady": 6}
        ust = ttk.Frame(t, style="Panel.TFrame")
        ust.pack(fill="x", **pad)
        ttk.Label(ust, text="Türkiye Mevzuatı Kılavuzu", style="Title.TLabel").pack(side="left")
        ttk.Label(ust, text="Disiplin:", style="Panel.TLabel").pack(side="left", padx=(18, 4))
        cb = ttk.Combobox(ust, textvariable=self.help_var, state="readonly",
                          values=[DISC_TITLES[d] for d in DEFAULT_DISCIPLINES], width=18)
        cb.pack(side="left")
        cb.bind("<<ComboboxSelected>>", self._show_help)
        ttk.Button(ust, text="Tümünü Göster", command=self._show_help_all).pack(side="left", padx=10)

        self.help_text = scrolledtext.ScrolledText(t, wrap="word", font=FONT,
                                                   bg="#fbfdff", height=30)
        self.help_text.pack(fill="both", expand=True, padx=12, pady=6)
        self._show_help(None)

    def _show_help(self, _ev=None):
        baslik = self.help_var.get()
        d = next((k for k, v in DISC_TITLES.items() if v == baslik), "priz")
        self.help_text.delete("1.0", "end")
        self.help_text.insert("1.0", regulations.talimatlar(d))

    def _show_help_all(self):
        self.help_text.delete("1.0", "end")
        self.help_text.insert("1.0", regulations.tum_talimatlar())

    # --------------------------------------------------------------- islem
    def _edit_rules(self):
        path = self.rules_var.get().strip() or str(Path(self.out_var.get() or ".")
                                                / "rules.json")
        rules = load_rules(path) if Path(path).exists() else default_rules()
        win = tk.Toplevel(self)
        win.title("Kural Tablosu (JSON)")
        win.geometry("980x640")
        txt = scrolledtext.ScrolledText(win, wrap="none", font=MONO)
        txt.pack(fill="both", expand=True)
        txt.insert("1.0", json.dumps(rules, ensure_ascii=False, indent=2))

        def save():
            try:
                data = json.loads(txt.get("1.0", "end"))
            except Exception as exc:
                messagebox.showerror("Hata", f"JSON geçersiz: {exc}")
                return
            save_rules(data, path)
            self.rules_var.set(path)
            win.destroy()
            messagebox.showinfo("Kaydedildi", f"Kural tablosu kaydedildi:\n{path}")

        bar = ttk.Frame(win)
        bar.pack(fill="x")
        ttk.Button(bar, text="Kaydet", command=save).pack(side="left", padx=6, pady=4)
        ttk.Button(bar, text="Kapat", command=win.destroy).pack(side="left")

    def _run(self):
        ref = self.ref_var.get().strip()
        arch = self.arch_var.get().strip()
        out = self.out_var.get().strip()
        if not (ref and arch and out):
            messagebox.showwarning("Eksik girdi",
                                   "Lütfen referans, mimari ve çıktı klasörünü girin.")
            return
        discs = [d for d in DEFAULT_DISCIPLINES if self.disc_vars[d].get()]
        if not discs:
            messagebox.showwarning("Disiplin yok", "En az bir disiplin seçin.")
            return
        self._log("─" * 60)
        self._log(f"Başladı: {len(discs)} disiplin")
        self.progress["value"] = 0
        self.progress.configure(mode="indeterminate")
        self.progress.start(15)
        self._running = True
        self.run_btn.configure(state="disabled")
        self._oda_kontrol(ref, arch)

        def worker():
            try:
                res = run_pipeline(
                    reference=ref, architecture=arch, output_dir=out,
                    rules_path=self.rules_var.get().strip() or None,
                    symbols_path=self.symbols_var.get().strip() or None,
                    disciplines=discs, learn=self.learn_var.get(),
                    want_dwg=self.dwg_var.get(),
                    progress=lambda m, f: self._queue.put(("progress", m, f)),
                )
                self._queue.put(("done", res, None))
            except Exception as exc:
                self._queue.put(("error", None, exc))

        threading.Thread(target=worker, daemon=True).start()

    def _oda_kontrol(self, ref: str, arch: str):
        try:
            from . import dwgio
            girdi_dwg = (Path(ref).suffix.lower() == ".dwg"
                         or Path(arch).suffix.lower() == ".dwg")
            oda = dwgio.find_oda()
            if girdi_dwg:
                if oda:
                    self._log(f"ODA bulundu: {oda}")
                else:
                    self._log("[UYARI] Girdi DWG ama ODA File Converter bulunamadı.")
                    self._log("  Çözüm 1: DWG'yi BricsCAD'te açıp DXF kaydedin.")
                    self._log("  Çözüm 2: ODA kurun: "
                              "https://www.opendesign.com/guestfiles/oda_file_converter")
        except Exception:
            pass

    # --------------------------------------------------- kuyruk / ana dongu
    def _poll_queue(self):
        try:
            while True:
                kind, payload, extra = self._queue.get_nowait()
                if kind == "progress":
                    self._log(payload)
                    try:
                        self.progress.stop()
                        self.progress.configure(mode="determinate",
                                                value=max(2, min(98, extra * 100)))
                    except Exception:
                        pass
                elif kind == "done":
                    self._finish(payload)
                elif kind == "error":
                    self._fail(extra)
        except queue.Empty:
            pass
        self.after(100, self._poll_queue)

    def _log(self, msg: str):
        self.log.insert("end", msg + "\n")
        self.log.see("end")

    def _finish(self, res):
        self._running = False
        self.run_btn.configure(state="normal")
        self.progress.stop()
        self.progress.configure(mode="determinate", value=100)
        self._log("")
        for line in res.summary_lines():
            self._log(line)
        messagebox.showinfo("Tamamlandı",
                            f"{len(res.output_files)} dosya üretildi:\n{self.out_var.get()}")

    def _fail(self, exc):
        self._running = False
        self.run_btn.configure(state="normal")
        self.progress.stop()
        self.progress.configure(mode="determinate", value=0)
        self._log(f"\n[HATA] {exc}")
        messagebox.showerror("Hata", str(exc))

    def _open_out(self):
        import os
        import subprocess
        d = self.out_var.get().strip()
        if not d:
            return
        path = Path(d)
        try:
            if path.exists():
                if os.name == "nt":
                    os.startfile(path)  # noqa: S606
                else:
                    subprocess.Popen(["open" if os.uname().sysname == "Darwin"
                                      else "xdg-open", str(path)])
            else:
                messagebox.showwarning("Klasör yok", d)
        except Exception as exc:
            messagebox.showerror("Hata", str(exc))


def launch() -> int:
    app = App()
    app.mainloop()
    return 0


if __name__ == "__main__":
    raise SystemExit(launch())
