"""Tkinter grafik arayuzu: girdi secimi, kural duzenleme, calistir, log."""
from __future__ import annotations

import json
import queue
import threading
import tkinter as tk
from pathlib import Path
from tkinter import filedialog, messagebox, scrolledtext, ttk

from .pipeline import DEFAULT_DISCIPLINES, run_pipeline
from .rules import Rules, default_rules, load_rules, save_rules

# Kullanici dostu disiplin isimleri
DISC_TITLES = {
    "priz": "Priz", "data": "Data", "yangin": "Yangın", "anons": "Anons",
    "aydinlatma": "Aydınlatma", "cctv": "CCTV", "zayif": "Zayıf Akım",
}


class App(tk.Tk):
    def __init__(self):
        super().__init__()
        self.title("CADGen — Otomatik Tesisat Çizim Üretici")
        self.geometry("900x640")
        self.ref_var = tk.StringVar()
        self.arch_var = tk.StringVar()
        self.out_var = tk.StringVar()
        self.rules_var = tk.StringVar()
        self.learn_var = tk.BooleanVar(value=True)
        self.dwg_var = tk.BooleanVar(value=True)
        self.disc_vars: dict[str, tk.BooleanVar] = {
            d: tk.BooleanVar(value=True) for d in DEFAULT_DISCIPLINES
        }
        # Tkinter thread-guvenli: is parcasi kuyruga yazar, ana dongu okur.
        # (Tkinter nesnelerine baska bir thread'den dokunmak donmelere yol acar.)
        self._queue: queue.Queue = queue.Queue()
        self._running = False
        self._build()
        self.after(100, self._poll_queue)

    def _build(self):
        pad = {"padx": 6, "pady": 3}
        frm = ttk.LabelFrame(self, text="Girdiler")
        frm.pack(fill="x", **pad)
        rows = [
            ("Referans proje (DWG/DXF):", self.ref_var, [("DWG", ".dwg"), ("DXF", ".dxf")]),
            ("Mimari proje (DWG/DXF):", self.arch_var, [("DWG", ".dwg"), ("DXF", ".dxf")]),
            ("Çıktı klasörü:", self.out_var, None),
            ("Kural tablosu (JSON, opsiyonel):", self.rules_var,
             [("JSON", ".json")]),
        ]
        for i, (label, var, ftypes) in enumerate(rows):
            ttk.Label(frm, text=label).grid(row=i, column=0, sticky="w")
            ttk.Entry(frm, textvariable=var, width=60).grid(row=i, column=1, sticky="we")
            if ftypes is not None:
                def pick(var=var, ftypes=ftypes):
                    f = filedialog.askopenfilename(
                        filetypes=[("Dosyalar", " ".join(f"*{e}" for _, e in ftypes))])
                    if f:
                        var.set(f)
            else:
                def pick(var=var):
                    d = filedialog.askdirectory()
                    if d:
                        var.set(d)
            ttk.Button(frm, text="Seç...", command=pick).grid(row=i, column=2)
        frm.columnconfigure(1, weight=1)

        opt = ttk.LabelFrame(self, text="Seçenekler")
        opt.pack(fill="x", **pad)
        ttk.Checkbutton(opt, text="Referanstan kural öğren (önerilen)",
                        variable=self.learn_var).grid(row=0, column=0, sticky="w")
        ttk.Checkbutton(opt, text="DWG çıktısı (ODA File Converter gerekir; yoksa DXF)",
                        variable=self.dwg_var).grid(row=0, column=1, sticky="w")
        discf = ttk.Frame(opt)
        discf.grid(row=1, column=0, columnspan=2, sticky="w")
        ttk.Label(discf, text="Disiplinler:").pack(side="left")
        for d in DEFAULT_DISCIPLINES:
            ttk.Checkbutton(discf, text=DISC_TITLES.get(d, d),
                            variable=self.disc_vars[d]).pack(side="left", padx=4)

        btn = ttk.Frame(self)
        btn.pack(fill="x", **pad)
        self.run_btn = ttk.Button(btn, text="Çalıştır", command=self._run)
        self.run_btn.pack(side="left")
        ttk.Button(btn, text="Kural Tablosunu Düzenle (JSON)",
                   command=self._edit_rules).pack(side="left", padx=6)
        ttk.Button(btn, text="Çıktıyı Aç", command=self._open_out).pack(side="left")
        self.progress = ttk.Progressbar(btn, mode="determinate")
        self.progress.pack(side="left", fill="x", expand=True, padx=8)
        ttk.Label(btn, text="Tek buton yeterli: girdileri seç, Çalıştır'a bas.",
                  foreground="#555").pack(side="right", padx=6)

        logf = ttk.LabelFrame(self, text="Durum")
        logf.pack(fill="both", expand=True, **pad)
        self.log = scrolledtext.ScrolledText(logf, height=14, wrap="word")
        self.log.pack(fill="both", expand=True)

    # --- eylemler ---
    def _edit_rules(self):
        path = self.rules_var.get().strip()
        if not path:
            path = str(Path(self.out_var.get() or ".") / "rules.json")
        rules = load_rules(path) if Path(path).exists() else default_rules()
        win = tk.Toplevel(self)
        win.title("Kural Tablosu")
        win.geometry("1000x640")
        txt = scrolledtext.ScrolledText(win, wrap="none")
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
        self.log.delete("1.0", "end")
        self.progress["value"] = 0
        self.progress.configure(mode="indeterminate")
        self.progress.start(15)
        self._running = True
        self.run_btn.configure(state="disabled")

        # DWG girdisi secildiyse ODA durumunu onceden bildir (sasirmamasi icin)
        try:
            from . import dwgio
            girdi_dwg = (Path(ref).suffix.lower() == ".dwg"
                         or Path(arch).suffix.lower() == ".dwg")
            oda = dwgio.find_oda()
            if girdi_dwg:
                if oda:
                    self.log.insert("end", f"  ODA bulundu: {oda}\n")
                else:
                    self.log.insert("end",
                        "[UYARI] Girdi DWG ama ODA File Converter bulunamadi.\n"
                        "  -> DWG acilamayacak. Iki cozum:\n"
                        "     1) DWG dosyasini BricsCAD'te acip DXF olarak kaydedin "
                        "(File > Save As > DXF) ve DXF'yi secin. (en kolayi)\n"
                        "     2) ODA File Converter kurun: "
                        "https://www.opendesign.com/guestfiles/oda_file_converter\n")
                self.log.see("end")
        except Exception:
            pass

        def worker():
            try:
                res = run_pipeline(
                    reference=ref, architecture=arch, output_dir=out,
                    rules_path=self.rules_var.get().strip() or None,
                    disciplines=discs, learn=self.learn_var.get(),
                    want_dwg=self.dwg_var.get(),
                    progress=lambda m, f: self._queue.put(("progress", m, f)),
                )
                self._queue.put(("done", res, None))
            except Exception as exc:
                self._queue.put(("error", None, exc))

        threading.Thread(target=worker, daemon=True).start()

    # --- thread-guvenli iletisim: kuyruk -> ana dongu ---
    def _poll_queue(self):
        try:
            while True:
                kind, payload, extra = self._queue.get_nowait()
                if kind == "progress":
                    self.log.insert("end", payload + "\n")
                    self.log.see("end")
                elif kind == "done":
                    self._finish(payload)
                elif kind == "error":
                    self._fail(extra)
        except queue.Empty:
            pass
        self.after(100, self._poll_queue)

    def _finish(self, res):
        self._running = False
        self.run_btn.configure(state="normal")
        self.progress.stop()
        self.progress.configure(mode="determinate", value=100)
        self.log.insert("end", "\n" + "\n".join(res.summary_lines()) + "\n")
        self.log.see("end")
        messagebox.showinfo("Tamamlandı",
                            f"{len(res.output_files)} dosya üretildi:\n{self.out_var.get()}")

    def _fail(self, exc):
        self._running = False
        self.run_btn.configure(state="normal")
        self.progress.stop()
        self.progress.configure(mode="determinate", value=0)
        self.log.insert("end", f"\n[HATA] {exc}\n")
        self.log.see("end")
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
                    subprocess.Popen(["xdg-open", str(path)])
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
