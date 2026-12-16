"""ZeminProfil3D penceresi. Çizimler sekmenin içindedir; tarayıcı açılmaz.

Tkinter yalnız pencere açılırken yüklenir.
"""

from __future__ import annotations

import ctypes
import queue
import sys
import threading
import traceback
from pathlib import Path

from zeminprofil3d import __version__
from zeminprofil3d.gorunum import WebGorunum
from zeminprofil3d.schema import Secenek, VeriHatasi, deney_adi

_YONTEM = (("Doğrusal", "dogrusal"), ("IDW", "idw"), ("Kriging", "kriging"))
_ESLEME = (("Birime göre", "birim"), ("USCS sınıfına göre", "sinif"), ("Sıraya göre", "sira"))
_SUTUN = (
    ("no", "Sondaj No", 88, False),
    ("y", "Y (Doğu, m)", 108, True),
    ("x", "X (Kuzey, m)", 108, True),
    ("enlem", "Enlem", 96, True),
    ("boylam", "Boylam", 96, True),
    ("kot", "Kot (m)", 72, True),
    ("derinlik", "Derinlik (m)", 88, True),
    ("yass", "YASS (m)", 72, True),
    ("sistem", "Sistem", 168, True),
    ("dilim", "Dilim", 52, True),
)


def _dpi() -> None:
    if sys.platform != "win32":
        return
    try:
        ctypes.windll.shcore.SetProcessDpiAwareness(1)
    except Exception:
        try:
            ctypes.windll.user32.SetProcessDPIAware()
        except Exception:
            pass
    try:
        ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID("zeminprofil3d.arayuz")
    except Exception:
        pass


def _acilamadi(metin: str) -> None:
    if sys.platform == "win32":
        try:
            ctypes.windll.user32.MessageBoxW(None, metin, "ZeminProfil3D", 0x00000010)
            return
        except Exception:
            pass
    print(metin, file=sys.stderr)


class Arayuz:
    def __init__(self, tk, ttk, filedialog, messagebox, acilis: list[str] | None = None, cerceve=None):
        self.tk = tk
        self.ttk = ttk
        self.filedialog = filedialog
        self.messagebox = messagebox
        self._kuyruk: queue.Queue = queue.Queue()
        self._mesgul = False
        self._saha = None
        self._sahne = None
        self._bilgi = {"3b": [], "plan": [], "kesit": [], "matris": []}
        self._kesit_sira: list[str] = []
        self._deney_var: dict = {}
        self._kilit = False
        self._webview = WebGorunum()
        self._webview_nesil = 0
        self._webview_hwnd = None
        self._hesap_nesil = 0
        self._duzen = None
        self._gomulu = cerceve is not None
        self.dosya = tk.StringVar()

        if cerceve is None:
            _dpi()
            self.pencere = tk.Tk()
            self.kok = self.pencere
            self.pencere.title("ZeminProfil3D")
            self.pencere.minsize(1100, 700)
            self.pencere.protocol("WM_DELETE_WINDOW", self._kapat)
        else:
            self.kok = cerceve
            self.pencere = cerceve.winfo_toplevel()
        import tkinter.font as tkfont

        aileler = set(tkfont.families())
        self.aile = "Segoe UI" if "Segoe UI" in aileler else tkfont.nametofont("TkDefaultFont").cget("family")
        stil = ttk.Style()
        stil.configure("Bas.TLabel", font=(self.aile, 16, "bold"), foreground="#1F4E79")
        stil.configure("TButton", padding=(8, 4))

        from matplotlib.backends.backend_tkagg import FigureCanvasTkAgg, NavigationToolbar2Tk
        from matplotlib.figure import Figure

        self._Figure = Figure
        self._Canvas = FigureCanvasTkAgg
        self._Toolbar = NavigationToolbar2Tk
        self._yerlestir()
        self.kok.bind("<Configure>", self._boyutlandi, add="+")
        self.pencere.after(120, self._kuyruk_isle)
        if not self._gomulu:
            self._log(f"ZeminProfil3D {__version__}. Sonuçlar bu pencerede görünür.")
        if acilis and not self._gomulu:
            self.pencere.after(200, lambda: self.yukle_excel(acilis[0]))

    def _yerlestir(self) -> None:
        tk, ttk = self.tk, self.ttk
        ust = ttk.Frame(self.kok, padding=(10, 8, 10, 0))
        if not self._gomulu:
            ust.pack(fill="x")
        ttk.Label(ust, text="ZeminProfil3D", style="Bas.TLabel").pack(side="left")
        ttk.Entry(ust, textvariable=self.dosya).pack(side="left", fill="x", expand=True, padx=8)
        ttk.Button(ust, text="Aç", command=self._ac).pack(side="left")
        ttk.Button(ust, text="VeriSonuç'tan Aç", command=self._verisonuctan).pack(side="left", padx=(6, 0))
        ttk.Button(ust, text="Örnek veri", command=self._ornek).pack(side="left", padx=(6, 0))
        ttk.Button(ust, text="Boş şablon", command=self._sablon).pack(side="left", padx=(6, 0))

        govde = ttk.Panedwindow(self.kok, orient="horizontal")
        self._govde = govde
        sol = ttk.Frame(govde, padding=4)
        sag = ttk.Frame(govde, padding=4)
        govde.add(sol, weight=0)
        govde.add(sag, weight=1)
        dugme = ttk.Frame(sol)
        dugme.pack(side="bottom", fill="x", pady=(6, 0))
        ttk.Button(dugme, text="Profili Oluştur", command=self._hesapla).pack(side="left")
        ttk.Button(dugme, text="Kesit", command=self._kesit_goster).pack(side="left", padx=6)
        ttk.Button(dugme, text="Matris", command=self._matris).pack(side="left")
        ttk.Button(dugme, text="Dışa Aktar", command=self._disa_aktar).pack(side="left", padx=6)

        ttk.Label(sol, text="Sondajlar  ·  hücreye çift tıklayın").pack(anchor="w")
        tablo_cer = ttk.Frame(sol)
        tablo_cer.pack(fill="x", pady=(4, 6))
        self.agac = ttk.Treeview(tablo_cer, columns=[s[0] for s in _SUTUN], show="headings", height=5)
        for anahtar, baslik, gen, _duzen in _SUTUN:
            self.agac.heading(anahtar, text=baslik)
            self.agac.column(anahtar, width=gen, anchor="center", stretch=False)
        kaydir = ttk.Scrollbar(tablo_cer, orient="vertical", command=self.agac.yview)
        self.agac.configure(yscrollcommand=kaydir.set)
        self.agac.pack(side="left", fill="both", expand=True)
        kaydir.pack(side="right", fill="y")
        self.agac.bind("<Double-1>", self._hucre_duzenle)
        ttk.Button(sol, text="Koordinatları kaydet", command=self._kaydet).pack(anchor="w", pady=(0, 8))

        self.katman_var = tk.BooleanVar(value=True)
        self.yuzey_var = tk.BooleanVar(value=True)
        self.yass_var = tk.BooleanVar(value=True)
        self.jeo_var = tk.BooleanVar(value=True)
        self.hepsi_var = tk.BooleanVar(value=True)
        for metin, degisken in (
            ("Kuyu ve katmanlar", self.katman_var),
            ("Katman yüzeyleri", self.yuzey_var),
            ("Yeraltı suyu (YASS)", self.yass_var),
            ("Jeofizik", self.jeo_var),
        ):
            ttk.Checkbutton(sol, text=metin, variable=degisken, command=self._filtre).pack(anchor="w")

        satir = ttk.Frame(sol)
        satir.pack(fill="x", pady=(6, 0))
        ttk.Label(satir, text="Yüzey").pack(side="left")
        self.yontem = tk.StringVar(value="IDW")
        kutu = ttk.Combobox(satir, textvariable=self.yontem, values=[a for a, _ in _YONTEM], state="readonly", width=12)
        kutu.pack(side="left", padx=4)
        kutu.bind("<<ComboboxSelected>>", lambda _e: self._hesapla())
        self.esleme = tk.StringVar(value="Birime göre")
        es = ttk.Combobox(satir, textvariable=self.esleme, values=[a for a, _ in _ESLEME], state="readonly", width=18)
        es.pack(side="left")
        es.bind("<<ComboboxSelected>>", lambda _e: self._hesapla())

        ab = ttk.Frame(sol)
        ab.pack(fill="x", pady=(6, 0))
        ttk.Label(ab, text="Düşey abartı").pack(side="left")
        self.abarti = tk.DoubleVar(value=3)
        self.abarti_yazi = tk.StringVar(value="3")
        olcek = ttk.Scale(ab, from_=1, to=8, variable=self.abarti, command=self._abarti_etiket)
        olcek.pack(side="left", fill="x", expand=True, padx=6)
        olcek.bind("<ButtonRelease-1>", self._abarti_birak)
        ttk.Label(ab, textvariable=self.abarti_yazi, width=3).pack(side="left")

        ttk.Label(sol, text="Deneyler").pack(anchor="w", pady=(8, 0))
        self.deney_cer = ttk.Frame(sol)
        self.deney_cer.pack(fill="x")
        self.ata_cer = ttk.LabelFrame(sol, text="Atanmamış deneyler")
        self.ata_cer.pack(fill="x", pady=(6, 0))
        ttk.Label(sol, text="Şüpheli (?)").pack(anchor="w", pady=(6, 0))
        self.suphe = tk.Text(sol, height=2, wrap="word", font=(self.aile, 9))
        self.suphe.pack(fill="x")
        self.suphe.insert("1.0", "Şüpheli değer yok.")
        self.suphe.configure(state="disabled")

        self.defter = ttk.Notebook(sag)
        self.defter.pack(fill="both", expand=True)
        self.sekme = {}
        self.figur = {}
        self.tuval = {}
        self.bilgi_kutu = {}
        for anahtar, baslik in (
            ("3b", "3B Profil"),
            ("kesit", "Kesit"),
            ("matris", "Derinlik-Deney Matrisi"),
            ("plan", "Plan"),
        ):
            sayfa = ttk.Frame(self.defter)
            self.defter.add(sayfa, text=baslik)
            self.sekme[anahtar] = sayfa
            if anahtar == "kesit":
                self._kesit_seridi(sayfa)
            alan = ttk.Frame(sayfa)
            alan.pack(fill="both", expand=True)
            fig = self._Figure(figsize=(8, 5.6), dpi=100)
            tuval = self._Canvas(fig, master=alan)
            tuval.get_tk_widget().pack(fill="both", expand=True)
            if anahtar == "3b":
                self.toolbar = self._Toolbar(tuval, alan, pack_toolbar=False)
                self.toolbar.update()
                self.toolbar.pack(fill="x")
                self.webview_cerceve = ttk.Frame(alan)
                self.alan3 = alan
            self.figur[anahtar] = fig
            self.tuval[anahtar] = tuval
            kutu = tk.Text(sayfa, height=5, wrap="word", relief="flat", background="#F4F7FB", font=(self.aile, 10))
            kutu.pack(fill="x")
            kutu.insert("1.0", "Ayrıntı için noktanın üzerine gelin veya tıklayın.")
            kutu.configure(state="disabled")
            self.bilgi_kutu[anahtar] = kutu
            tuval.mpl_connect("motion_notify_event", lambda e, a=anahtar: self._ustunde(a, e))
            tuval.mpl_connect("button_release_event", lambda e, a=anahtar: self._tikla(a, e))
        self.tuval["3b"].mpl_connect("scroll_event", self._tekerlek)
        ipucu = ttk.Label(
            self.sekme["3b"],
            text="Sol tuş: döndür   ·   Orta tuş: kaydır   ·   Sağ tuş veya tekerlek: yakınlaştır   ·   Y doğu, X kuzey",
        )
        ipucu.pack(anchor="w", padx=4)

        alt = ttk.Frame(self.kok, padding=(10, 0, 10, 8))
        alt.pack(side="bottom", fill="x")
        self._govde.pack(fill="both", expand=True, padx=8, pady=8)
        self.durum = tk.StringVar(value="Hazır")
        ttk.Label(alt, textvariable=self.durum).pack(anchor="w")
        from tkinter.scrolledtext import ScrolledText

        self.gunluk = ScrolledText(alt, height=4, font=(self.aile, 9), wrap="word")
        self.gunluk.pack(fill="x")

    def calistir(self) -> None:
        self.pencere.mainloop()

    def _secenek(self) -> Secenek:
        yontem = dict(_YONTEM).get(self.yontem.get(), "idw")
        esleme = dict(_ESLEME).get(self.esleme.get(), "birim")
        if self.hepsi_var.get():
            deneyler = None
        else:
            deneyler = frozenset(tur for tur, var in self._deney_var.items() if var.get())
        return Secenek(
            katmanlar=bool(self.katman_var.get()),
            deneyler=deneyler,
            jeofizik=bool(self.jeo_var.get()),
            yass=bool(self.yass_var.get()),
            yuzeyler=bool(self.yuzey_var.get()),
            yontem=yontem,
            abarti=float(self.abarti.get() or 3),
            esleme=esleme,
        )

    def _verisonuctan(self) -> None:
        yol = self.filedialog.askopenfilename(
            title="VeriSonuç Excel",
            filetypes=[("Excel", "*.xlsx"), ("Tüm dosyalar", "*.*")],
        )
        if yol:
            self._yukle(Path(yol))

    def _ac(self) -> None:
        yol = self.filedialog.askopenfilename(
            title="VeriSonuç veya şablon",
            filetypes=[("Excel", "*.xlsx"), ("Tüm dosyalar", "*.*")],
        )
        if yol:
            self._yukle(Path(yol))

    def _sablon(self) -> None:
        yol = self.filedialog.asksaveasfilename(
            title="Boş şablon",
            defaultextension=".xlsx",
            initialfile="zeminprofil3d_sablon.xlsx",
            filetypes=[("Excel", "*.xlsx")],
        )
        if not yol:
            return
        from zeminprofil3d.sablon import sablon_yaz

        try:
            sablon_yaz(yol)
        except OSError as exc:
            self._hata(VeriHatasi(f"Şablon yazılamadı.\n\n{exc}"))
            return
        self.messagebox.showinfo("ZeminProfil3D", f"Boş şablon kaydedildi:\n{yol}\n\nSondaj satırlarını doldurup Aç ile getirin.")

    def _ornek(self) -> None:
        yol = self.filedialog.asksaveasfilename(
            title="Örnek saha",
            defaultextension=".xlsx",
            initialfile="ornek_saha.xlsx",
            filetypes=[("Excel", "*.xlsx")],
        )
        if not yol:
            return
        from zeminprofil3d.ornek import ornek_yaz

        try:
            ornek_yaz(yol)
        except OSError as exc:
            self._hata(VeriHatasi(f"Örnek yazılamadı.\n\n{exc}"))
            return
        self._yukle(Path(yol))

    def yukle_excel(self, yol) -> None:
        self._yukle(Path(yol))

    def yukle_sonuc(self, sonuc) -> None:
        """VeriSonuç raporu, tablo sözlüğü veya Saha. Excel yazılmaz."""
        from zeminprofil3d.bellek import saha_sonuctan

        try:
            saha = saha_sonuctan(sonuc)
        except VeriHatasi as exc:
            self._hata(exc)
            return
        self._saha_goster(saha, "VeriSonuç")

    def temizle(self) -> None:
        self._hesap_nesil += 1
        self._webview_nesil += 1
        self._mesgul = False
        self._webview.kapat()
        self._webview_geri()
        self._saha = None
        self._sahne = None
        self._kesit_sira = []
        if hasattr(self, "kesit_liste"):
            self.kesit_liste.delete(0, "end")
        self._bilgi = {k: [] for k in self._bilgi}
        self.agac.delete(*self.agac.get_children())
        self._bos_figur()
        self._yazi(self.suphe, "Şüpheli değer yok.")
        for cocuk in self.ata_cer.winfo_children():
            cocuk.destroy()
        for cocuk in self.deney_cer.winfo_children():
            cocuk.destroy()
        self.durum.set("Hazır")
        self._log("Profil temizlendi.")

    def _bos_figur(self) -> None:
        """Eksen silinmez. Sonraki yükleme aynı tuvale çizer; WebView kalkmış olur."""
        import matplotlib.pyplot as plt  # noqa: F401
        from mpl_toolkits.mplot3d import Axes3D  # noqa: F401

        for anahtar, fig in self.figur.items():
            fig.clear()
            if anahtar == "3b":
                eksen = fig.add_subplot(111, projection="3d")
                eksen.set_title("Profil temizlendi")
            else:
                fig.add_subplot(111)
            self.tuval[anahtar].draw()

    def _boyutlandi(self, _olay=None) -> None:
        tuval = self.tuval.get("3b") if hasattr(self, "tuval") else None
        if tuval is not None:
            try:
                tuval.draw_idle()
            except Exception:
                pass

    def _yukle(self, yol: Path) -> None:
        from zeminprofil3d.koordinat import yerel_oner
        from zeminprofil3d.oku import saha_oku

        try:
            saha = saha_oku(yol)
        except VeriHatasi as exc:
            self._hata(exc)
            return
        saha.uyarilar.extend(yerel_oner(saha.sondajlar))
        self.dosya.set(str(yol))
        self._saha_goster(saha, yol.name)

    def _saha_goster(self, saha, ad: str) -> None:
        self._saha = saha
        self._kesit_sira = []
        self._tablo_doldur()
        self._deney_kutulari()
        self.gunluk.configure(state="normal")
        self.gunluk.delete("1.0", "end")
        self.gunluk.configure(state="disabled")
        self._log(f"Açıldı: {ad}  ·  {len(saha.sondajlar)} sondaj, {len(saha.deneyler)} deney")
        for uyari in saha.uyarilar:
            self._log(uyari)
        self._suphe_doldur()
        self._ata_doldur()
        from zeminprofil3d.schema import YEREL_ETIKET

        lokal = [s.no for s in saha.sondajlar if (s.koordinat_sistemi or "") in {YEREL_ETIKET, "lokal"}]
        if lokal:
            self.messagebox.showwarning(
                "ZeminProfil3D",
                "Koordinatı olmayan kuyular yerel bir noktaya kondu.\n"
                "Tabloda Y (doğu), X (kuzey) ve kotu yazıp Profili Oluştur'a basın.\n\n"
                + "\n".join(lokal),
            )
        self._hesapla()

    def _tablo_doldur(self) -> None:
        from zeminprofil3d.metin import tr_sayi

        self.agac.delete(*self.agac.get_children())
        for i, s in enumerate(self._saha.sondajlar):
            self.agac.insert("", "end", iid=str(i), values=(
                s.no,
                _hucre_bayrak(s, "Y", s.y_dogu, tr_sayi),
                _hucre_bayrak(s, "X", s.x_kuzey, tr_sayi),
                _hucre(s.enlem, lambda v: tr_sayi(v, 6)),
                _hucre(s.boylam, lambda v: tr_sayi(v, 6)),
                _hucre_bayrak(s, "Kot", s.kot_m, tr_sayi),
                _hucre_bayrak(s, "Derinlik", s.derinlik_m, tr_sayi),
                _hucre_bayrak(s, "YASS", s.yass_m, tr_sayi),
                s.koordinat_sistemi,
                _hucre(s.dilim, lambda v: tr_sayi(v, 0)),
            ))

    def _hucre_duzenle(self, event) -> None:
        if self._mesgul or self.agac.identify("region", event.x, event.y) != "cell":
            return
        kolon = self.agac.identify_column(event.x)
        satir = self.agac.identify_row(event.y)
        if not satir:
            return
        indeks = int(kolon.replace("#", "")) - 1
        anahtar, _baslik, _gen, duzenlenir = _SUTUN[indeks]
        if not duzenlenir:
            return
        kutu = self.agac.bbox(satir, kolon)
        if not kutu:
            return
        if self._duzen is not None:
            self._duzen.destroy()
        x, y, w, h = kutu
        giris = self.ttk.Entry(self.agac)
        giris.place(x=x, y=y, width=w, height=h)
        giris.insert(0, self.agac.set(satir, anahtar))
        giris.focus()
        giris.selection_range(0, "end")

        def bitir(_e=None):
            self.agac.set(satir, anahtar, giris.get().strip())
            giris.destroy()
            self._duzen = None

        giris.bind("<Return>", bitir)
        giris.bind("<Escape>", lambda _e: giris.destroy())
        self.pencere.after(150, lambda: giris.winfo_exists() and giris.bind("<FocusOut>", bitir))
        self._duzen = giris

    def _tablodan(self) -> None:
        from zeminprofil3d.metin import sayi

        if self._saha is None:
            return
        for iid in self.agac.get_children():
            s = self._saha.sondajlar[int(iid)]
            s.y_dogu = sayi(self.agac.set(iid, "y"))
            s.x_kuzey = sayi(self.agac.set(iid, "x"))
            s.enlem = sayi(self.agac.set(iid, "enlem"))
            s.boylam = sayi(self.agac.set(iid, "boylam"))
            s.kot_m = sayi(self.agac.set(iid, "kot"))
            s.derinlik_m = sayi(self.agac.set(iid, "derinlik"))
            s.yass_m = sayi(self.agac.set(iid, "yass"))
            s.koordinat_sistemi = self.agac.set(iid, "sistem").strip()
            s.dilim = sayi(self.agac.set(iid, "dilim"))

    def _suphe_doldur(self) -> None:
        from zeminprofil3d.olcu import supheli_listesi

        satirlar = supheli_listesi(self._saha)
        self._yazi(self.suphe, "\n".join(satirlar) if satirlar else "Şüpheli değer yok.")

    def _ata_doldur(self) -> None:
        from zeminprofil3d.schema import ATANMAMIS

        for cocuk in self.ata_cer.winfo_children():
            cocuk.destroy()
        aday = [(i, d) for i, d in enumerate(self._saha.deneyler) if d.sondaj == ATANMAMIS]
        if not aday:
            self.ttk.Label(self.ata_cer, text="Sondajı boş deney yok.").pack(anchor="w", padx=4, pady=2)
            return
        self._ata_indeks = [i for i, _d in aday]
        liste = self.tk.Listbox(self.ata_cer, height=min(4, len(aday)), exportselection=False)
        for _i, d in aday:
            der = d.orta_derinlik()
            liste.insert("end", f"{deney_adi(d.tur)} · {der if der is not None else '—'} m")
        liste.pack(fill="x", padx=4, pady=2)
        alt = self.ttk.Frame(self.ata_cer)
        alt.pack(fill="x", padx=4, pady=(0, 4))
        hedefler = [s.no for s in self._saha.sondajlar if s.no != ATANMAMIS]
        hedef = self.tk.StringVar(value=hedefler[0] if hedefler else "")
        self.ttk.Combobox(alt, textvariable=hedef, values=hedefler, width=12).pack(side="left")

        def ata():
            from zeminprofil3d.schema import Sondaj, VeriHatasi
            sec = liste.curselection()
            if not sec:
                self.messagebox.showinfo("ZeminProfil3D", "Atanacak deneyi listeden seçin.")
                return
            ad = hedef.get().strip()
            if not ad or ad == ATANMAMIS:
                self._hata(VeriHatasi("Deneyin gideceği sondajı yazın."))
                return
            if not any(s.no == ad for s in self._saha.sondajlar):
                self._saha.sondajlar.append(Sondaj(no=ad))
            for sira in sec:
                self._saha.deneyler[self._ata_indeks[sira]].sondaj = ad
            self._tablo_doldur()
            self._deney_kutulari()
            self._ata_doldur()
            self._hesapla()

        self.ttk.Button(alt, text="Sondaja ata", command=ata).pack(side="left", padx=6)

    def _deney_kutulari(self) -> None:
        for cocuk in self.deney_cer.winfo_children():
            cocuk.destroy()
        self._deney_var = {}
        self.hepsi_var.set(True)
        self.ttk.Checkbutton(
            self.deney_cer, text="Tüm deneyler", variable=self.hepsi_var, command=self._hepsi
        ).grid(row=0, column=0, columnspan=2, sticky="w")
        turler = []
        for d in self._saha.deneyler:
            if d.tur not in turler:
                turler.append(d.tur)
        for i, tur in enumerate(turler):
            var = self.tk.BooleanVar(value=True)
            self._deney_var[tur] = var
            self.ttk.Checkbutton(
                self.deney_cer, text=deney_adi(tur), variable=var, command=self._tek_deney
            ).grid(row=1 + i // 2, column=i % 2, sticky="w", padx=(0, 8))

    def _hepsi(self) -> None:
        self._kilit = True
        for var in self._deney_var.values():
            var.set(self.hepsi_var.get())
        self._kilit = False
        self._filtre()

    def _tek_deney(self) -> None:
        if self._kilit:
            return
        self.hepsi_var.set(all(v.get() for v in self._deney_var.values()))
        self._filtre()

    def _kaydet(self) -> None:
        from zeminprofil3d.oku import koordinat_kaydet

        if self._saha is None:
            self._hata(VeriHatasi("Önce bir Excel dosyası açın."))
            return
        self._tablodan()
        try:
            koordinat_kaydet(self._saha)
        except VeriHatasi as exc:
            self._hata(exc)
            return
        self.messagebox.showinfo("ZeminProfil3D", "Koordinatlar dosyaya yazıldı. Diğer sayfalar duruyor.")

    def _hesapla(self) -> None:
        if self._saha is None:
            self._hata(VeriHatasi("Önce VeriSonuç çıktısını, şablonu veya örnek veriyi açın."))
            return
        if self._mesgul:
            return
        self._tablodan()
        secenek = self._secenek()
        saha = self._saha
        self._mesgul = True
        self._hesap_nesil += 1
        nesil = self._hesap_nesil
        self.durum.set("Profil hazırlanıyor…")

        def is_parcasi():
            try:
                from zeminprofil3d.gorsel import html_metin
                from zeminprofil3d.sahne import sahne_hazirla

                sahne = sahne_hazirla(saha, secenek)
                html = html_metin(sahne, secenek) if sys.platform == "win32" else None
                self._kuyruk.put(("hazir", nesil, sahne, html))
            except Exception as exc:
                self._kuyruk.put(("hata", nesil, exc, traceback.format_exc()))

        threading.Thread(target=is_parcasi, daemon=True).start()

    def _filtre(self) -> None:
        if self._sahne is None or self._mesgul:
            return
        self._ciz()

    def _abarti_etiket(self, deger) -> None:
        self.abarti_yazi.set(str(int(round(float(deger)))))

    def _abarti_birak(self, _e=None) -> None:
        self.abarti_yazi.set(str(int(round(float(self.abarti.get())))))
        self._filtre()

    def _ciz(self) -> None:
        from zeminprofil3d.cizim import kesit_ciz, kesit_sirasi, matris_ciz, plan_ciz, profil_ciz

        secenek = self._secenek()
        self._bilgi["3b"] = profil_ciz(self.figur["3b"], self._sahne, secenek)
        self.tuval["3b"].draw_idle()
        if not self._kesit_sira:
            self._kesit_sira = [n for n in kesit_sirasi(self._sahne) if n != "Atanmamış"]
        self._kesit_liste_doldur()
        self._bilgi["kesit"] = kesit_ciz(self.figur["kesit"], self._sahne, self._kesit_sira, secenek)
        self.tuval["kesit"].draw_idle()
        self._bilgi["matris"] = matris_ciz(self.figur["matris"], self._sahne, secenek)
        self.tuval["matris"].draw_idle()
        self._bilgi["plan"] = plan_ciz(self.figur["plan"], self._sahne, secenek)
        for anahtar, tuval in self.tuval.items():
            widget = tuval.get_tk_widget()
            gen, yuk = widget.winfo_width(), widget.winfo_height()
            if gen > 80 and yuk > 80:
                self.figur[anahtar].set_size_inches(gen / self.figur[anahtar].dpi, yuk / self.figur[anahtar].dpi, forward=False)
            tuval.draw()
        self.pencere.after(120, self._ciz_sonra)

    def _ciz_sonra(self) -> None:
        if self._sahne is None:
            return
        try:
            self.tuval["3b"].draw_idle()
        except Exception:
            pass
        for uyari in self._sahne.uyarilar:
            if uyari not in self.gunluk.get("1.0", "end"):
                self._log(uyari)

    def _matris(self) -> None:
        if self._sahne is None:
            self._hesapla()
            return
        self._ciz()
        self.defter.select(self.sekme["matris"])

    def _kesit_seridi(self, sayfa) -> None:
        """Kesit hattı bu sekmenin içindedir. Ayrı pencere açılmaz."""
        tk, ttk = self.tk, self.ttk
        serit = ttk.Frame(sayfa, padding=(6, 6, 0, 6))
        serit.pack(side="left", fill="y")
        ttk.Label(serit, text="Kesit hattı").pack(anchor="w")
        ttk.Label(serit, text="Sıra, hattın yönüdür.", wraplength=140).pack(anchor="w", pady=(0, 4))
        self.kesit_liste = tk.Listbox(serit, height=12, width=16, exportselection=False)
        self.kesit_liste.pack(fill="y", expand=True)
        dugme = ttk.Frame(serit)
        dugme.pack(fill="x", pady=4)
        ttk.Button(dugme, text="Yukarı", command=lambda: self._kesit_tasi(-1)).pack(side="left")
        ttk.Button(dugme, text="Aşağı", command=lambda: self._kesit_tasi(1)).pack(side="left", padx=2)
        ttk.Button(serit, text="Çıkar", command=self._kesit_cikar).pack(anchor="w")
        ttk.Button(serit, text="Kesiti çiz", command=self._kesit_uygula).pack(anchor="w", pady=(6, 0))

    def _kesit_liste_doldur(self) -> None:
        if not hasattr(self, "kesit_liste"):
            return
        self.kesit_liste.delete(0, "end")
        for no in self._kesit_sira:
            self.kesit_liste.insert("end", no)

    def _kesit_tasi(self, yon: int) -> None:
        liste = self.kesit_liste
        sec = liste.curselection()
        if not sec:
            return
        i = sec[0]
        j = i + yon
        if j < 0 or j >= liste.size():
            return
        metin = liste.get(i)
        liste.delete(i)
        liste.insert(j, metin)
        liste.selection_set(j)

    def _kesit_cikar(self) -> None:
        sec = self.kesit_liste.curselection()
        if sec:
            self.kesit_liste.delete(sec[0])

    def _kesit_goster(self) -> None:
        if self._saha is None:
            self._hata(VeriHatasi("Önce bir dosya açın."))
            return
        self.defter.select(self.sekme["kesit"])
        if self._sahne is None:
            self._hesapla()

    def _kesit_uygula(self) -> None:
        if self._sahne is None:
            self._hata(VeriHatasi("Önce profili oluşturun."))
            return
        secilen = [self.kesit_liste.get(i) for i in range(self.kesit_liste.size())]
        if len(secilen) < 2:
            self.messagebox.showerror("ZeminProfil3D", "Kesit için en az iki sondaj bırakın.")
            return
        self._kesit_sira = secilen
        self._ciz()
        self.defter.select(self.sekme["kesit"])

    def _disa_aktar(self) -> None:
        if self._saha is None:
            self._hata(VeriHatasi("Önce bir dosya açın."))
            return
        pencere = self.tk.Toplevel(self.pencere)
        pencere.title("Dışa Aktar")
        pencere.transient(self.pencere)
        self.ttk.Label(
            pencere,
            text="Dosya kaydedilir. Tarayıcı açılmaz.\n3B ve kesit, ekrandaki değerlerle yazılır.",
            wraplength=360,
        ).pack(anchor="w", padx=12, pady=(12, 6))
        self.ttk.Button(pencere, text="Etkileşimli HTML (3B)", command=lambda: self._html_kaydet(pencere)).pack(fill="x", padx=12, pady=4)
        self.ttk.Button(pencere, text="PNG: 3B profil", command=lambda: self._rapor_png(pencere, "3b")).pack(fill="x", padx=12, pady=4)
        self.ttk.Button(pencere, text="PNG: Kesit", command=lambda: self._rapor_png(pencere, "kesit")).pack(fill="x", padx=12, pady=4)
        self.ttk.Button(pencere, text="PDF: 3B ve kesit", command=lambda: self._rapor_pdf(pencere)).pack(fill="x", padx=12, pady=(4, 12))

    def _html_kaydet(self, pencere) -> None:
        yol = self.filedialog.asksaveasfilename(
            title="HTML kaydet",
            defaultextension=".html",
            initialfile="zeminprofil3d.html",
            filetypes=[("HTML", "*.html")],
        )
        if not yol:
            return
        pencere.destroy()
        self._tablodan()
        secenek = self._secenek()
        saha = self._saha
        self.durum.set("HTML yazılıyor…")

        def is_parcasi():
            try:
                from zeminprofil3d.gorsel import html_kaydet
                from zeminprofil3d.sahne import sahne_hazirla

                sahne = sahne_hazirla(saha, secenek)
                html_kaydet(sahne, yol, secenek)
                self._kuyruk.put(("bilgi", f"HTML kaydedildi:\n{yol}"))
            except Exception as exc:
                self._kuyruk.put(("hata", exc, traceback.format_exc()))

        threading.Thread(target=is_parcasi, daemon=True).start()

    def _rapor_sahne(self):
        if self._sahne is None:
            self._hata(VeriHatasi("Önce Profili Oluştur'a basın."))
            return None
        return self._sahne, self._secenek(), list(self._kesit_sira)

    def _rapor_png(self, pencere, hangisi: str) -> None:
        from zeminprofil3d.cizim import rapor_figurleri, png_kaydet

        paket = self._rapor_sahne()
        if paket is None:
            return
        ad = "zeminprofil3d_3b.png" if hangisi == "3b" else "zeminprofil3d_kesit.png"
        yol = self.filedialog.asksaveasfilename(
            title="PNG kaydet",
            defaultextension=".png",
            initialfile=ad,
            filetypes=[("PNG", "*.png")],
        )
        if not yol:
            return
        pencere.destroy()
        sahne, secenek, sira = paket
        try:
            fig3, figk = rapor_figurleri(sahne, secenek, sira)
            png_kaydet(fig3 if hangisi == "3b" else figk, yol, dpi=160)
        except OSError as exc:
            self._hata(VeriHatasi(f"PNG yazılamadı.\n\n{exc}"))
            return
        self.messagebox.showinfo("ZeminProfil3D", f"Görüntü kaydedildi. Tarayıcı açılmadı.\n\n{yol}")

    def _rapor_pdf(self, pencere) -> None:
        from zeminprofil3d.cizim import rapor_pdf_yaz

        paket = self._rapor_sahne()
        if paket is None:
            return
        yol = self.filedialog.asksaveasfilename(
            title="PDF kaydet",
            defaultextension=".pdf",
            initialfile="zeminprofil3d_rapor.pdf",
            filetypes=[("PDF", "*.pdf")],
        )
        if not yol:
            return
        pencere.destroy()
        try:
            rapor_pdf_yaz(*paket, yol)
        except OSError as exc:
            self._hata(VeriHatasi(f"PDF yazılamadı.\n\n{exc}"))
            return
        self.messagebox.showinfo(
            "ZeminProfil3D",
            f"Rapor sayfası kaydedildi. İlk sayfa 3B, ikinci sayfa kesit. Tarayıcı açılmadı.\n\n{yol}",
        )

    def _ustunde(self, anahtar, event) -> None:
        if event.button or event.inaxes is None:
            return
        self._bilgi_goster(anahtar, event)

    def _tikla(self, anahtar, event) -> None:
        if event.inaxes is None:
            return
        self._bilgi_goster(anahtar, event)

    def _bilgi_goster(self, anahtar, event) -> None:
        from zeminprofil3d.cizim import en_yakin

        bulunan = en_yakin(event.inaxes, event.x, event.y, self._bilgi.get(anahtar) or [])
        if bulunan:
            self._yazi(self.bilgi_kutu[anahtar], bulunan.metin)

    def _tekerlek(self, event) -> None:
        ax = event.inaxes
        if ax is None or getattr(ax, "name", "") != "3d":
            return
        olcek = 0.9 if event.button == "up" else 1.1

        def zoom(al, yaz):
            a, b = al()
            orta = (a + b) / 2
            yarim = (b - a) / 2 * olcek
            yaz(orta - yarim, orta + yarim)

        zoom(ax.get_xlim, ax.set_xlim)
        zoom(ax.get_ylim, ax.set_ylim)
        zoom(ax.get_zlim, ax.set_zlim)
        self.tuval["3b"].draw_idle()

    def _kuyruk_isle(self) -> None:
        try:
            while True:
                mesaj = self._kuyruk.get_nowait()
                self._mesaj(mesaj)
        except queue.Empty:
            pass
        if self.pencere.winfo_exists():
            self.pencere.after(120, self._kuyruk_isle)

    def _mesaj(self, mesaj) -> None:
        tur = mesaj[0]
        if tur == "hazir":
            _tur, nesil, sahne, html = mesaj
            if nesil != self._hesap_nesil:
                return
            self._sahne = sahne
            self._mesgul = False
            self._ciz()
            self.defter.select(self.sekme["3b"])
            self.durum.set("Profil bu pencerede hazır. Döndürmek için sürükleyin.")
            self._log("3B profil, kesit, matris ve plan sekmelere çizildi.")
            if html and sys.platform == "win32":
                self._webview_nesil += 1
                self.durum.set("Etkileşimli 3B görünüm hazırlanıyor…")
                self._webview.goster(html, self._kuyruk, self._webview_nesil)
                self.pencere.after(20000, lambda n=self._webview_nesil: self._webview_zaman(n))
        elif tur == "hata":
            _tur, nesil, exc, *kalan = mesaj
            if nesil != self._hesap_nesil:
                return
            self._mesgul = False
            self.durum.set("Hazır")
            self._hata(exc)
            if kalan:
                self._log(kalan[0])
        elif tur == "bilgi":
            self.durum.set("Hazır")
            self.messagebox.showinfo("ZeminProfil3D", mesaj[1])
        elif tur == "webview_hwnd":
            _tur, nesil, hwnd = mesaj
            if nesil == self._webview_nesil:
                self._webview_bagla(hwnd)
        elif tur == "webview_yok":
            _tur, nesil, neden = mesaj
            if nesil == self._webview_nesil:
                self._log("Etkileşimli WebView açılamadı. Yerleşik 3B görünüm kullanılıyor.")
                if neden:
                    self._log(str(neden)[:300])
                self.durum.set("Profil bu pencerede hazır.")
        elif tur == "webview_bitti":
            _tur, nesil = mesaj
            if nesil == self._webview_nesil and self._webview_hwnd:
                self._webview_geri()

    def _webview_zaman(self, nesil: int) -> None:
        if nesil != self._webview_nesil or self._webview_hwnd or not self.pencere.winfo_exists():
            return
        self._webview.kapat()
        self._log("Etkileşimli görünüm zamanında açılmadı. Yerleşik 3B görünüm kullanılıyor.")
        self.durum.set("Profil bu pencerede hazır.")

    def _webview_bagla(self, hwnd: int) -> None:
        try:
            import ctypes

            user32 = ctypes.windll.user32
            user32.SetParent.argtypes = [ctypes.c_void_p, ctypes.c_void_p]
            user32.SetParent.restype = ctypes.c_void_p
            user32.MoveWindow.argtypes = [
                ctypes.c_void_p, ctypes.c_int, ctypes.c_int, ctypes.c_int, ctypes.c_int, ctypes.c_bool,
            ]
            if hasattr(user32, "GetWindowLongPtrW"):
                user32.GetWindowLongPtrW.argtypes = [ctypes.c_void_p, ctypes.c_int]
                user32.GetWindowLongPtrW.restype = ctypes.c_ssize_t
                user32.SetWindowLongPtrW.argtypes = [ctypes.c_void_p, ctypes.c_int, ctypes.c_ssize_t]
                user32.SetWindowLongPtrW.restype = ctypes.c_ssize_t
            self.tuval["3b"].get_tk_widget().pack_forget()
            self.toolbar.pack_forget()
            self.webview_cerceve.pack(in_=self.alan3, fill="both", expand=True)
            self.pencere.update_idletasks()
            ebeveyn = int(self.webview_cerceve.winfo_id())
            stil_no = -16
            getir = getattr(user32, "GetWindowLongPtrW", user32.GetWindowLongW)
            yaz = getattr(user32, "SetWindowLongPtrW", user32.SetWindowLongW)
            stil = getir(hwnd, stil_no)
            stil = (stil & ~0x80000000 & ~0x00C00000 & ~0x00040000) | 0x40000000 | 0x10000000
            yaz(hwnd, stil_no, stil)
            user32.SetParent(hwnd, ebeveyn)

            def boyut(_e=None, pencere=hwnd):
                w = max(self.webview_cerceve.winfo_width(), 80)
                h = max(self.webview_cerceve.winfo_height(), 80)
                user32.MoveWindow(pencere, 0, 0, int(w), int(h), True)

            self.webview_cerceve.bind("<Configure>", boyut)
            boyut()
            self._webview_hwnd = hwnd
            self.durum.set("Etkileşimli 3B görünüm pencerenin içinde.")
            self._log("WebView2 3B sekmesine yerleştirildi. Değer için noktanın üzerine gelin.")
        except Exception as exc:
            self._webview_geri()
            self._log(f"WebView pencereye alınamadı. Yerleşik görünüm kullanılıyor. {exc}")

    def _webview_geri(self) -> None:
        self._webview_hwnd = None
        if self.webview_cerceve.winfo_manager():
            self.webview_cerceve.pack_forget()
        if not self.tuval["3b"].get_tk_widget().winfo_manager():
            self.tuval["3b"].get_tk_widget().pack(in_=self.alan3, fill="both", expand=True)
            self.toolbar.pack(in_=self.alan3, fill="x")

    def _yazi(self, kutu, metin: str) -> None:
        kutu.configure(state="normal")
        kutu.delete("1.0", "end")
        kutu.insert("1.0", metin)
        kutu.configure(state="disabled")

    def _log(self, metin: str) -> None:
        self.gunluk.configure(state="normal")
        self.gunluk.insert("end", metin.rstrip() + "\n")
        self.gunluk.see("end")
        self.gunluk.configure(state="disabled")

    def _hata(self, exc: BaseException) -> None:
        if isinstance(exc, VeriHatasi):
            metin = str(exc)
        else:
            metin = f"İşlem tamamlanamadı.\n\n{exc}"
        self.messagebox.showerror("ZeminProfil3D", metin)
        self.durum.set("Hazır")

    def _kapat(self) -> None:
        self._webview.kapat()
        self.pencere.destroy()


def _hucre(deger, bicim) -> str:
    if deger is None or deger == "":
        return ""
    return bicim(deger)


def _hucre_bayrak(sondaj, alan: str, deger, bicim) -> str:
    metin = _hucre(deger, bicim)
    if not metin or alan not in getattr(sondaj, "supheli_alanlar", ()):
        return metin
    guven = getattr(sondaj, "guven", {}).get(alan)
    if guven is None:
        return "? " + metin
    from zeminprofil3d.metin import tr_sayi

    return f"? {metin} (güven {tr_sayi(guven, 0)})"


def main(argv: list[str] | None = None) -> int:
    import matplotlib

    matplotlib.use("TkAgg")
    yollar = [a for a in (sys.argv[1:] if argv is None else argv) if not str(a).startswith("-")]
    try:
        import tkinter as tk

        from zeminprofil3d.sekme import ProfilSekmesi
    except Exception as exc:
        _acilamadi("Pencere açılamadı.\n\nTkinter kurulu değil veya ekran yok.\n\n" + str(exc))
        return 1
    try:
        _dpi()
        pencere = tk.Tk()
        pencere.title("ZeminProfil3D")
        pencere.minsize(1100, 700)
        sekme = ProfilSekmesi(pencere)
        sekme.pack(fill="both", expand=True)
        pencere.protocol("WM_DELETE_WINDOW", sekme.panel._kapat)
        if yollar:
            pencere.after(200, lambda: sekme.yukle_excel(yollar[0]))
        pencere.mainloop()
    except tk.TclError as exc:
        _acilamadi("Pencere açılamadı.\n\nEkran bulunamadı.\n\n" + str(exc))
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
