"""VeriSonuç penceresi.

Sonuçlar bu pencerededir. Tarayıcı açılmaz. Excel ve HTML yalnız
'Dışa Aktar' ile yazılır.
"""

from __future__ import annotations

import os
import queue
import subprocess
import sys
import threading
from pathlib import Path

from verisonuc import __version__
from verisonuc.degerlendir import sayim_satirlari
from verisonuc.katalog import DENEY_AD, ETIKET

BASLIK = "VeriSonuç"

try:
    import tkinter as tk
    from tkinter import filedialog, messagebox, ttk
    from matplotlib.backends.backend_tkagg import FigureCanvasTkAgg
    TK_VAR = True
except Exception:  # pragma: no cover - tk yoksa
    tk = None
    ttk = None
    filedialog = None
    messagebox = None
    FigureCanvasTkAgg = None
    TK_VAR = False


def klasor_ac(yol: Path) -> None:
    if sys.platform == "win32":
        os.startfile(yol)  # type: ignore[attr-defined]
    elif sys.platform == "darwin":
        subprocess.run(["open", str(yol)], check=False)
    else:
        subprocess.run(["xdg-open", str(yol)], check=False)


if TK_VAR:
    class VeriSonucPencere(tk.Tk):
        def __init__(self):
            super().__init__()
            self.title(BASLIK)
            self.geometry("1100x740")
            self.minsize(920, 600)
            self._menu()
            self.rapor = None
            self.cikti: Path | None = None
            self.kuyruk: queue.Queue = queue.Queue()
            self.iptal = threading.Event()
            self.calisiyor = False
            self._iid_kayit: dict[str, list] = {}
            self._kur()
            self.after(120, self._kuyruk)

        def _menu(self):
            cubuk = tk.Menu(self)
            self.config(menu=cubuk)
            ayar = tk.Menu(cubuk, tearoff=0)
            cubuk.add_cascade(label="Ayarlar", menu=ayar)
            ayar.add_command(label="Tesseract'ı Göster...", command=self._tesseract_goster)
            ayar.add_command(label="SPT düzeltmeleri...", command=self._spt_ayar)

        def _kur(self):
            ust = ttk.Frame(self, padding=8)
            ust.pack(fill="x")
            ttk.Label(ust, text="Veri raporu PDF").grid(row=0, column=0, sticky="w")
            self.pdf_var = tk.StringVar()
            ttk.Entry(ust, textvariable=self.pdf_var, width=78).grid(row=0, column=1, sticky="ew", padx=4)
            ttk.Button(ust, text="Seç…", command=self._pdf_sec).grid(row=0, column=2)
            ttk.Label(ust, text="Dışa aktarma klasörü").grid(row=1, column=0, sticky="w", pady=4)
            self.klasor_var = tk.StringVar()
            ttk.Entry(ust, textvariable=self.klasor_var, width=78).grid(row=1, column=1, sticky="ew", padx=4)
            ttk.Button(ust, text="Seç…", command=self._klasor_sec).grid(row=1, column=2)
            ar = ttk.Frame(ust)
            ar.grid(row=2, column=1, sticky="w", pady=4)
            ttk.Label(ar, text="İlk sayfa").pack(side="left")
            self.ilk_var = tk.StringVar()
            ttk.Entry(ar, textvariable=self.ilk_var, width=6).pack(side="left", padx=(4, 12))
            ttk.Label(ar, text="Son sayfa").pack(side="left")
            self.son_var = tk.StringVar()
            ttk.Entry(ar, textvariable=self.son_var, width=6).pack(side="left", padx=4)
            ttk.Label(ar, text="(boş = tümü)").pack(side="left", padx=8)
            dugme = ttk.Frame(ust)
            dugme.grid(row=3, column=1, sticky="w", pady=4)
            self.ozet_btn = ttk.Button(dugme, text="Özetle", command=self._ozetle)
            self.ozet_btn.pack(side="left")
            self.dur_btn = ttk.Button(dugme, text="Durdur", command=self._durdur, state="disabled")
            self.dur_btn.pack(side="left", padx=6)
            self.ilerleme = ttk.Progressbar(ust, mode="determinate", length=420)
            self.ilerleme.grid(row=4, column=1, sticky="w", pady=4)
            self.durum = ttk.Label(ust, text="Hazır.")
            self.durum.grid(row=5, column=1, sticky="w")
            ust.columnconfigure(1, weight=1)

            sayac = ttk.Frame(self, padding=(8, 0))
            sayac.pack(fill="x")
            self.sayac_var = tk.StringVar(value="Sayfa: —    Kayıt: —    Şüpheli: —    Sondaj: —")
            ttk.Label(sayac, textvariable=self.sayac_var, font=("Segoe UI", 11, "bold")).pack(side="left")

            self.defter = ttk.Notebook(self)
            self.defter.pack(fill="both", expand=True, padx=8, pady=6)

            self._rapor_ozeti_sekmesi()
            self._deney_sekmesi()
            self._tum_sekmesi()
            self._jeo_sekmesi()
            self._kontrol_sekmesi()
            self._grafik_sekmesi()
            self.gunluk = self._metin_sekmesi("Günlük")
            self._profil_sekmesi()
            self._profil_yuklu = False
            self.defter.bind("<<NotebookTabChanged>>", self._sekme_degisti)

            alt = ttk.Frame(self, padding=8)
            alt.pack(fill="x")
            self.aktar_btn = ttk.Button(alt, text="Dışa Aktar", command=self._aktar, state="disabled")
            self.aktar_btn.pack(side="left")
            self.profil_btn = ttk.Button(
                alt, text="3B Profil", command=self._profil_sekmesine, state="disabled",
            )
            self.profil_btn.pack(side="left", padx=6)
            self.klasor_btn = ttk.Button(alt, text="Klasörü Aç", command=self._klasoru_ac, state="disabled")
            self.klasor_btn.pack(side="left", padx=6)
            ttk.Label(alt, text=f"Sürüm {__version__}").pack(side="right")

        def _metin_sekmesi(self, ad):
            cer = ttk.Frame(self.defter)
            self.defter.add(cer, text=ad)
            yazi = tk.Text(cer, wrap="word", height=8)
            kaydir = ttk.Scrollbar(cer, command=yazi.yview)
            yazi.configure(yscrollcommand=kaydir.set)
            yazi.pack(side="left", fill="both", expand=True)
            kaydir.pack(side="right", fill="y")
            return yazi

        def _rapor_ozeti_sekmesi(self):
            cer = ttk.Frame(self.defter)
            self.defter.add(cer, text="Rapor Özeti")
            cer.columnconfigure(0, weight=1)
            cer.rowconfigure(1, weight=3, minsize=160)
            cer.rowconfigure(2, weight=2, minsize=100)
            self.ozet_metin = tk.Text(cer, wrap="word", height=6)
            self.ozet_metin.grid(row=0, column=0, sticky="ew")
            katalog = ttk.Frame(cer)
            katalog.grid(row=1, column=0, sticky="nsew")
            yer = ttk.Frame(cer)
            yer.grid(row=2, column=0, sticky="nsew")
            self.ozet_tablo = self._yatay_tablo(katalog, "Deney türleri — satıra tıklayınca tablo açılır", 8)
            self.ozet_tablo.bind("<<TreeviewSelect>>", self._ozet_tik)
            self.matris = self._yatay_tablo(yer, "Hangi deney nerede", 4)
            self._ozet_hedef = {}

        def _tum_sekmesi(self):
            cer = ttk.Frame(self.defter)
            self.defter.add(cer, text="Tüm Sonuçlar")
            cer.columnconfigure(0, weight=1)
            cer.rowconfigure(0, weight=1, minsize=120)
            cer.rowconfigure(1, weight=3, minsize=180)
            ust = ttk.Frame(cer)
            alt = ttk.Frame(cer)
            ust.grid(row=0, column=0, sticky="nsew")
            alt.grid(row=1, column=0, sticky="nsew")
            self.ozet_agac = self._yatay_tablo(ust, "Sondaj özeti", 5)
            self.tum_agac = self._yatay_tablo(alt, "Derinlik satırları", 12)

        def _jeo_sekmesi(self):
            cer = ttk.Frame(self.defter)
            self.defter.add(cer, text="Jeofizik")
            cer.columnconfigure(0, weight=1)
            cer.rowconfigure(0, weight=2, minsize=140)
            cer.rowconfigure(1, weight=2, minsize=160)
            ust = ttk.Frame(cer)
            ust.grid(row=0, column=0, sticky="nsew")
            self.jeo_agac = self._yatay_tablo(ust, "Jeofizik tabloları", 8)
            self.jeo_defter = ttk.Notebook(cer)
            self.jeo_defter.grid(row=1, column=0, sticky="nsew")
            self.jeo_vs = ttk.Frame(self.jeo_defter)
            self.jeo_rho = ttk.Frame(self.jeo_defter)
            self.jeo_defter.add(self.jeo_vs, text="Vs — derinlik")
            self.jeo_defter.add(self.jeo_rho, text="Özdirenç — derinlik")

        def _profil_sekmesi(self):
            self.profil_cer = ttk.Frame(self.defter)
            self.defter.add(self.profil_cer, text="3B Profil")
            ttk.Label(
                self.profil_cer,
                text="Özetle dedikten sonra bu sekme açılınca profil yüklenir.",
                wraplength=720,
            ).pack(anchor="w", padx=8, pady=8)

        def _yatay_tablo(self, ebeveyn, baslik, height):
            ttk.Label(ebeveyn, text=baslik).pack(anchor="w", padx=4)
            cerceve = ttk.Frame(ebeveyn)
            cerceve.pack(fill="both", expand=True)
            yatay = ttk.Scrollbar(cerceve, orient="horizontal")
            dikey = ttk.Scrollbar(cerceve, orient="vertical")
            agac = ttk.Treeview(
                cerceve, show="headings", height=height,
                xscrollcommand=yatay.set, yscrollcommand=dikey.set,
            )
            yatay.configure(command=agac.xview)
            dikey.configure(command=agac.yview)
            agac.tag_configure("supheli", background="#FDE68A")
            agac.tag_configure("yok", foreground="#6B7280")
            dikey.pack(side="right", fill="y")
            yatay.pack(side="bottom", fill="x")
            agac.pack(side="left", fill="both", expand=True)
            return agac

        def _agac_baslik(self, agac, basliklar):
            agac["columns"] = [f"c{i}" for i in range(len(basliklar))]
            for i, ad in enumerate(basliklar):
                agac.heading(f"c{i}", text=ad)
                agac.column(f"c{i}", width=max(70, min(160, len(str(ad)) * 9)), anchor="w")

        def _deney_sekmesi(self):
            cer = ttk.Frame(self.defter)
            self.defter.add(cer, text="Deneyler")
            sol = ttk.Frame(cer)
            sol.pack(side="left", fill="y")
            self.agac = ttk.Treeview(sol, show="tree", height=24)
            self.agac.pack(side="left", fill="y")
            kay = ttk.Scrollbar(sol, command=self.agac.yview)
            kay.pack(side="right", fill="y")
            self.agac.configure(yscrollcommand=kay.set)
            self.agac.bind("<<TreeviewSelect>>", self._secim)
            sag = ttk.Frame(cer)
            sag.pack(side="left", fill="both", expand=True, padx=(6, 0))
            kolon = ("deney", "sondaj", "derinlik", "parametre", "deger", "birim", "sayfa", "guven", "not")
            self.detay = ttk.Treeview(sag, columns=kolon, show="headings", height=22)
            baslik = {
                "deney": "Deney", "sondaj": "Sondaj", "derinlik": "Derinlik",
                "parametre": "Parametre", "deger": "Değer", "birim": "Birim",
                "sayfa": "Sayfa", "guven": "Güven", "not": "Not",
            }
            gen = {"deney": 110, "sondaj": 70, "derinlik": 90, "parametre": 140,
                   "deger": 80, "birim": 60, "sayfa": 50, "guven": 50, "not": 280}
            for k in kolon:
                self.detay.heading(k, text=baslik[k])
                self.detay.column(k, width=gen[k], anchor="w")
            self.detay.tag_configure("supheli", background="#FDE68A")
            kay2 = ttk.Scrollbar(sag, command=self.detay.yview)
            self.detay.configure(yscrollcommand=kay2.set)
            self.detay.pack(side="left", fill="both", expand=True)
            kay2.pack(side="right", fill="y")

        def _kontrol_sekmesi(self):
            cer = ttk.Frame(self.defter)
            self.defter.add(cer, text="Kontrol Edilmeli")
            kolon = ("sayfa", "deney", "sondaj", "derinlik", "parametre", "deger", "neden")
            self.kontrol = ttk.Treeview(cer, columns=kolon, show="headings")
            baslik = {
                "sayfa": "Sayfa", "deney": "Deney", "sondaj": "Sondaj", "derinlik": "Derinlik",
                "parametre": "Parametre", "deger": "Değer", "neden": "Neden",
            }
            gen = {"sayfa": 60, "deney": 120, "sondaj": 80, "derinlik": 90, "parametre": 140, "deger": 90, "neden": 420}
            for k in kolon:
                self.kontrol.heading(k, text=baslik[k])
                self.kontrol.column(k, width=gen[k], anchor="w")
            self.kontrol.tag_configure("supheli", background="#FDE68A")
            kay = ttk.Scrollbar(cer, command=self.kontrol.yview)
            self.kontrol.configure(yscrollcommand=kay.set)
            self.kontrol.pack(side="left", fill="both", expand=True)
            kay.pack(side="right", fill="y")

        def _grafik_sekmesi(self):
            cer = ttk.Frame(self.defter)
            self.defter.add(cer, text="Grafikler")
            self.grafik_defter = ttk.Notebook(cer)
            self.grafik_defter.pack(fill="both", expand=True)
            self.grafik_cerceve = {}
            for ad in ("SPT N — derinlik", "w / LL / PL — derinlik", "Casagrande"):
                f = ttk.Frame(self.grafik_defter)
                self.grafik_defter.add(f, text=ad)
                self.grafik_cerceve[ad] = f

        def _tesseract_dosya_sec(self) -> bool:
            from verisonuc.ayarlar import tesseract_kaydet
            from verisonuc.ocr_motor import tesseract_durum, tesseract_hazirla
            yol = filedialog.askopenfilename(
                title="tesseract.exe seçin",
                filetypes=[("Tesseract", "tesseract.exe"), ("Program", "*.exe"), ("Tüm dosyalar", "*.*")],
            )
            if not yol:
                return False
            if Path(yol).name.lower() != "tesseract.exe":
                messagebox.showwarning(BASLIK, "tesseract.exe dosyasını seçin.")
                return False
            tesseract_kaydet(yol)
            tesseract_hazirla(yol)
            durum, metin = tesseract_durum()
            if durum == "hazir":
                messagebox.showinfo(BASLIK, f"Tesseract kaydedildi:\n{yol}")
                self._log(f"Tesseract: {yol}")
                return True
            messagebox.showwarning(BASLIK, metin or "Bu dosya Tesseract olarak kullanılamadı.")
            return False

        def _tesseract_goster(self):
            self._tesseract_dosya_sec()

        def _tesseract_diyalog(self, metin: str, yedek: bool) -> str:
            pencere = tk.Toplevel(self)
            pencere.title(BASLIK)
            pencere.transient(self)
            pencere.grab_set()
            sonuc = {"v": "vazgec"}
            ttk.Label(pencere, text=metin, wraplength=480, justify="left").pack(padx=12, pady=12)
            dugme = ttk.Frame(pencere)
            dugme.pack(pady=(0, 12))

            def goster():
                if self._tesseract_dosya_sec():
                    sonuc["v"] = "bulundu"
                    pencere.destroy()

            def yedekle():
                sonuc["v"] = "yedek"
                pencere.destroy()

            ttk.Button(dugme, text="Tesseract'ı Göster...", command=goster).pack(side="left", padx=4)
            if yedek:
                ttk.Button(dugme, text="Yedekle devam", command=yedekle).pack(side="left", padx=4)
            ttk.Button(dugme, text="Vazgeç", command=pencere.destroy).pack(side="left", padx=4)
            self.wait_window(pencere)
            return sonuc["v"]

        def _pdf_sec(self):
            yol = filedialog.askopenfilename(
                title="Veri raporu PDF",
                filetypes=[("PDF", "*.pdf"), ("Tüm dosyalar", "*.*")],
            )
            if not yol:
                return
            self.pdf_var.set(yol)
            if not self.klasor_var.get().strip():
                self.klasor_var.set(str(Path(yol).parent))

        def _klasor_sec(self):
            yol = filedialog.askdirectory(title="Dışa aktarma klasörü")
            if yol:
                self.klasor_var.set(yol)

        def _aralik(self):
            def sayi(metin):
                metin = metin.strip()
                if not metin:
                    return None
                return int(metin)
            try:
                return sayi(self.ilk_var.get()), sayi(self.son_var.get())
            except ValueError:
                raise ValueError("Sayfa numarası sayı olmalıdır.")

        def _log(self, metin: str):
            self.gunluk.insert("end", metin + "\n")
            self.gunluk.see("end")

        def _ozetle(self):
            pdf = self.pdf_var.get().strip()
            if not pdf:
                messagebox.showerror(BASLIK, "Önce veri raporu PDF dosyasını seçin.")
                return
            if not Path(pdf).is_file():
                messagebox.showerror(BASLIK, f"Dosya bulunamadı:\n{pdf}")
                return
            try:
                ilk, son = self._aralik()
            except ValueError as e:
                messagebox.showerror(BASLIK, str(e))
                return
            from verisonuc.ocr_motor import motor_sec, tesseract_durum
            _motor, uyari = motor_sec("otomatik")
            if _motor != "tesseract":
                secim = self._tesseract_diyalog(uyari or "Okuyucu bulunamadı.", yedek=_motor == "rapid")
                if secim == "vazgec":
                    return
                if secim == "bulundu":
                    durum, _metin = tesseract_durum()
                    if durum != "hazir":
                        return
                    _motor, uyari = "tesseract", ""
            self.iptal.clear()
            self.calisiyor = True
            self.ozet_btn.configure(state="disabled")
            self.dur_btn.configure(state="normal")
            self.aktar_btn.configure(state="disabled")
            self.ilerleme.configure(value=0)
            self._log(f"Başladı: {pdf}")
            threading.Thread(target=self._is, args=(pdf, ilk, son), daemon=True).start()

        def _is(self, pdf, ilk, son):
            from verisonuc.ozetle import ozetle
            try:
                def ilerleme(bitti, toplam, mesaj):
                    self.kuyruk.put(("ilerleme", bitti, toplam, mesaj))
                rapor, uyari = ozetle(pdf, ilerleme=ilerleme, iptal=self.iptal, ilk=ilk, son=son)
                self.kuyruk.put(("bitti", rapor, uyari))
            except Exception as e:
                self.kuyruk.put(("hata", e))

        def _durdur(self):
            self.iptal.set()
            self.durum.configure(text="Durduruluyor…")
            self._log("Durdurma istendi. İşlenen sayfalar pencerede kalır.")

        def _kuyruk(self):
            try:
                while True:
                    oge = self.kuyruk.get_nowait()
                    if oge[0] == "ilerleme":
                        _t, bitti, toplam, mesaj = oge
                        self.ilerleme.configure(maximum=max(1, toplam), value=bitti)
                        self.durum.configure(text=mesaj)
                    elif oge[0] == "bitti":
                        self._goster(oge[1])
                    elif oge[0] == "hata":
                        self._hata(oge[1])
            except queue.Empty:
                pass
            self.after(120, self._kuyruk)

        def _hata(self, e: Exception):
            self.calisiyor = False
            self.ozet_btn.configure(state="normal")
            self.dur_btn.configure(state="disabled")
            self.durum.configure(text="Hata.")
            self._log(str(e))
            messagebox.showerror(BASLIK, str(e) or "Beklenmeyen bir hata oluştu.")

        def _goster(self, rapor):
            self.rapor = rapor
            self.calisiyor = False
            self.ozet_btn.configure(state="normal")
            self.dur_btn.configure(state="disabled")
            self.aktar_btn.configure(state="normal")
            self.profil_btn.configure(state="normal")
            self._ozet_doldur()
            self._agac_doldur()
            self._kontrol_doldur()
            self._tum_doldur()
            self._jeo_doldur()
            self._grafik_ciz()
            self._profil_yuklu = False
            for cocuk in self.profil_cer.winfo_children():
                cocuk.destroy()
            ttk.Label(self.profil_cer, text="Sekme açılınca profil bu pencerenin içinde yüklenir.", wraplength=720).pack(anchor="w", padx=8, pady=8)
            self.durum.configure(text="Özet hazır. İlk ekran Rapor Özeti. 3B profil son sekmede.")
            self._log(f"Bitti. Kayıt {len(rapor.kayitlar)}, şüpheli {len(rapor.supheli_degerler())}.")
            self.defter.select(0)

        def _agac_doldur(self):
            self.agac.delete(*self.agac.get_children())
            self._iid_kayit.clear()
            rapor = self.rapor
            kok_d = self.agac.insert("", "end", text="Deney türleri", open=True)
            for _kod, ad, n, _ns, _sup in sayim_satirlari(rapor):
                if n == 0:
                    continue
                grup = [k for k in rapor.kayitlar if k.deney_adi == ad]
                did = self.agac.insert(kok_d, "end", text=f"{ad} ({n})", open=False)
                self._iid_kayit[did] = grup
                for sondaj in sorted({k.sondaj or "—" for k in grup}):
                    alt = [k for k in grup if (k.sondaj or "—") == sondaj]
                    sid = self.agac.insert(did, "end", text=f"{sondaj} ({len(alt)})")
                    self._iid_kayit[sid] = alt
            kok_s = self.agac.insert("", "end", text="Sondajlar", open=True)
            for sondaj in rapor.sondajlar():
                hepsi = [k for k in rapor.kayitlar if k.sondaj == sondaj]
                sid = self.agac.insert(kok_s, "end", text=f"{sondaj} ({len(hepsi)})")
                self._iid_kayit[sid] = hepsi
                for ad in DENEY_AD.values():
                    alt = [k for k in hepsi if k.deney_adi == ad]
                    if not alt:
                        continue
                    aid = self.agac.insert(sid, "end", text=f"{ad} ({len(alt)})")
                    self._iid_kayit[aid] = alt

        def _satirlar(self, kayitlar):
            for k in kayitlar:
                for _a, d in k.degerler.items():
                    yield k, d

        def _secim(self, _olay=None):
            sec = self.agac.selection()
            self.detay.delete(*self.detay.get_children())
            if not sec:
                return
            for k, d in self._satirlar(self._iid_kayit.get(sec[0], [])):
                etiket = ("supheli",) if d.isaret else ()
                self.detay.insert("", "end", tags=etiket, values=(
                    k.deney_adi, k.sondaj or "", k.derinlik_yazi(),
                    ETIKET.get(d.alan, d.etiket), d.gorunen(), d.birim, d.sayfa,
                    f"{d.guven:.0f}", d.neden,
                ))

        def _kontrol_doldur(self):
            self.kontrol.delete(*self.kontrol.get_children())
            for k, d in self.rapor.supheli_degerler():
                self.kontrol.insert("", "end", tags=("supheli",), values=(
                    d.sayfa, k.deney_adi, k.sondaj or "", k.derinlik_yazi(),
                    d.etiket, d.gorunen(), d.neden,
                ))

        def _grafik_ciz(self):
            from verisonuc.grafik import casagrande_figur, kivam_figur, spt_figur
            cizimler = {
                "SPT N — derinlik": spt_figur(self.rapor),
                "w / LL / PL — derinlik": kivam_figur(self.rapor),
                "Casagrande": casagrande_figur(self.rapor),
            }
            for ad, fig in cizimler.items():
                cer = self.grafik_cerceve[ad]
                for cocuk in cer.winfo_children():
                    cocuk.destroy()
                tuval = FigureCanvasTkAgg(fig, master=cer)
                tuval.draw()
                tuval.get_tk_widget().pack(fill="both", expand=True)

        def _aktar(self):
            if self.rapor is None:
                messagebox.showinfo(BASLIK, "Önce Özetle düğmesine basın.")
                return
            klasor = self.klasor_var.get().strip()
            if not klasor:
                messagebox.showerror(BASLIK, "Dışa aktarma klasörünü seçin.")
                return
            from verisonuc.ozetle import disa_aktar
            try:
                excel, html = disa_aktar(self.rapor, klasor)
            except Exception as e:
                messagebox.showerror(BASLIK, f"Dosyalar yazılamadı:\n{e}")
                return
            self.cikti = Path(klasor)
            self.klasor_btn.configure(state="normal")
            self._log(f"Excel: {excel}")
            self._log(f"HTML: {html}")
            messagebox.showinfo(
                BASLIK,
                "Dosyalar kaydedildi. Tarayıcı açılmadı.\n\n"
                f"Excel (ZeminProfil3D aktarımı):\n{excel}\n\n"
                f"HTML:\n{html}\n\n"
                "Aktarım sayfasındaki sütunlar: Deney, Sondaj, Derinlik_m, Parametre, Deger, Birim, Sayfa.",
            )

        def _ozet_doldur(self):
            from verisonuc.rapor_ozeti import metin_yaz, rapor_ozeti
            ozet = rapor_ozeti(self.rapor)
            self.sayac_var.set(
                f"Sayfa: {len(self.rapor.sayfalar)}    Kayıt: {len(self.rapor.kayitlar)}    "
                f"Şüpheli: {len(self.rapor.supheli_degerler())}    Sondaj: {ozet.sondaj_sayisi}"
            )
            self.ozet_metin.delete("1.0", "end")
            self.ozet_metin.insert("end", metin_yaz(ozet))
            self.ozet_tablo.delete(*self.ozet_tablo.get_children())
            self._ozet_hedef.clear()
            baslik = ["Grup", "Deney", "Sayı", "Sondajlar", "Derinlik", "Sonuç (min–ortanca–maks)", "?", "Sayfa"]
            self._agac_baslik(self.ozet_tablo, baslik)
            for s in ozet.satirlar:
                iid = self.ozet_tablo.insert("", "end", values=(
                    s.grup, s.ad, s.sayi if s.sayi else "yok", s.sondajlar, s.derinlik,
                    s.aralik, s.supheli, ", ".join(str(p) for p in s.sayfalar[:8]),
                ), tags=("yok",) if s.sayi == 0 else ())
                self._ozet_hedef[iid] = s
            self.matris.delete(*self.matris.get_children())
            self._agac_baslik(self.matris, ozet.matris_baslik)
            for satir in ozet.matris:
                self.matris.insert("", "end", values=satir)

        def _ozet_tik(self, _olay=None):
            sec = self.ozet_tablo.selection()
            if not sec:
                return
            satir = self._ozet_hedef.get(sec[0])
            if satir is None or satir.sayi == 0:
                return
            if satir.hedef == "jeofizik":
                self.defter.select(self.jeo_agac.master.master)
                return
            self.defter.select(self.agac.master.master)
            for kok in self.agac.get_children(""):
                if not str(self.agac.item(kok, "text")).startswith("Deney"):
                    continue
                for cid in self.agac.get_children(kok):
                    if str(self.agac.item(cid, "text")).startswith(satir.deney_adi):
                        self.agac.selection_set(cid)
                        self.agac.see(cid)
                        self._secim()
                        return

        def _tum_doldur(self):
            from verisonuc.topla import sondaj_ozeti, tum_sonuclar
            for agac, uret in ((self.ozet_agac, sondaj_ozeti), (self.tum_agac, tum_sonuclar)):
                agac.delete(*agac.get_children())
                baslik, satirlar = uret(self.rapor)
                self._agac_baslik(agac, baslik)
                for satir in satirlar:
                    sup = str(satir[-1]).lower() == "evet" or any(str(h).startswith("?") for h in satir)
                    agac.insert("", "end", values=satir, tags=("supheli",) if sup else ())

        def _jeo_doldur(self):
            from verisonuc.grafik import ozdirenc_figur, vs_figur
            kayitlar = [k for k in self.rapor.kayitlar if k.deney == "jeofizik"]
            kolon = ["Yöntem", "Sondaj", "Derinlik", "Vs", "Vp", "Vs30", "Özdirenç", "f0", "T0", "H/V", "Grafik", "Sayfa", "?"]
            self.jeo_agac.delete(*self.jeo_agac.get_children())
            self._agac_baslik(self.jeo_agac, kolon)
            for k in kayitlar:
                def g(alan):
                    d = k.degerler.get(alan)
                    return d.gorunen() if d else ""
                self.jeo_agac.insert("", "end", values=(
                    g("yontem"), k.sondaj or "", k.derinlik_yazi(), g("vs"), g("vp"), g("vs30"),
                    g("ozdirenc"), g("f0"), g("t0"), g("hv"), g("grafik"), str(k.sayfa),
                    "evet" if k.supheli else "",
                ), tags=("supheli",) if k.supheli else ())
            self._figur_koy(self.jeo_vs, vs_figur(self.rapor))
            self._figur_koy(self.jeo_rho, ozdirenc_figur(self.rapor))

        def _figur_koy(self, cer, fig):
            for cocuk in cer.winfo_children():
                cocuk.destroy()
            tuval = FigureCanvasTkAgg(fig, master=cer)
            tuval.draw()
            tuval.get_tk_widget().pack(fill="both", expand=True)

        def _spt_ayar(self):
            from verisonuc.ayarlar import SPT_VARSAYILAN, spt_ayar, spt_kaydet
            guncel = spt_ayar()
            pencere = tk.Toplevel(self)
            pencere.title("SPT düzeltmeleri")
            ttk.Label(
                pencere,
                text="Ham N değişmez. N60 ve (N1)60 ayrı, türetilmiş sütunlardır. Varsayılan enerji %60.",
                wraplength=420,
            ).pack(padx=12, pady=8)
            alanlar = {}
            for anahtar, etiket in (
                ("enerji_orani_yuzde", "Enerji oranı (%)"),
                ("delgi_cap_mm", "Delgi çapı (mm)"),
                ("cs", "CS"),
                ("gamma_kN_m3", "γ varsayılan (kN/m³)"),
            ):
                satir = ttk.Frame(pencere)
                satir.pack(fill="x", padx=12, pady=2)
                ttk.Label(satir, text=etiket, width=28).pack(side="left")
                deg = tk.StringVar(value=str(guncel.get(anahtar, SPT_VARSAYILAN[anahtar])))
                ttk.Entry(satir, textvariable=deg, width=10).pack(side="left")
                alanlar[anahtar] = deg

            def kaydet():
                try:
                    deger = {k: float(v.get().replace(",", ".")) for k, v in alanlar.items()}
                except ValueError:
                    messagebox.showerror(BASLIK, "SPT ayarları sayı olmalıdır.", parent=pencere)
                    return
                spt_kaydet(deger)
                pencere.destroy()

            ttk.Button(pencere, text="Kaydet", command=kaydet).pack(pady=8)

        def _sekme_degisti(self, _olay=None):
            try:
                ad = self.defter.tab(self.defter.select(), "text")
            except Exception:
                return
            if ad == "3B Profil":
                self._profil_yukle()

        def _profil_sekmesine(self):
            if self.rapor is None:
                messagebox.showinfo(BASLIK, "Önce Özetle düğmesine basın.")
                return
            self.defter.select(self.profil_cer)

        def _profil_yukle(self):
            if self.rapor is None or self._profil_yuklu:
                return
            self._profil_yuklu = True
            for cocuk in self.profil_cer.winfo_children():
                cocuk.destroy()
            try:
                from zeminprofil3d.sekme import ProfilSekmesi
            except ImportError:
                ProfilSekmesi = None
            if ProfilSekmesi is None:
                ttk.Label(self.profil_cer, text="3B bileşen bulunamadı.", wraplength=720).pack(anchor="w", padx=8)
                return
            try:
                sekme = ProfilSekmesi(self.profil_cer)
                sekme.pack(fill="both", expand=True)
                sekme.yukle_sonuc(self.rapor)
                self._log("3B profil bellekten yüklendi.")
            except Exception as e:
                ttk.Label(self.profil_cer, text=f"Profil açılamadı:\n{e}", wraplength=720).pack(anchor="w", padx=8)
                self._log(f"3B profil: {e}")

        def _klasoru_ac(self):
            if self.cikti and self.cikti.is_dir():
                klasor_ac(self.cikti)


def main() -> int:
    if not TK_VAR:
        print("Pencere açılamadı. Python kurulumunda tkinter (Tcl/Tk) eksik.")
        return 1
    pencere = VeriSonucPencere()
    pencere.mainloop()
    return 0
