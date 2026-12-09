"""GEOKONTROL masaüstü penceresi. Tkinter yalnız pencere açılırken yüklenir."""

from __future__ import annotations

import argparse
import ctypes
import os
import queue
import subprocess
import sys
import threading
import traceback
from pathlib import Path

from geokontrol import __version__
from geokontrol.calistir import (
    DURUM_SIRASI,
    GuncellemeSonucu,
    KontrolCiktisi,
    KontrolHatasi,
    bos_sablon,
    depo_koku,
    dosyalari_ayir,
    guncelle,
    kontrol_calistir,
    yol_temizle,
)
from geokontrol.sonuc import DURUM_BILGI, DURUM_GECTI, DURUM_KALDI, DURUM_UYARI

_RENK = {
    DURUM_GECTI: "#1B7F4E",
    DURUM_UYARI: "#8A6D1B",
    DURUM_KALDI: "#A32020",
    DURUM_BILGI: "#1F4E79",
}
_BASLIK = "#1F4E79"


def _dpi_ayarla() -> None:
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
        ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID("geokontrol.arayuz")
    except Exception:
        pass


def _acilamadi(metin: str) -> None:
    if sys.platform == "win32":
        try:
            ctypes.windll.user32.MessageBoxW(None, metin, "GEOKONTROL", 0x00000010)
            return
        except Exception:
            pass
    print(metin, file=sys.stderr)


def _arguman_yollari(argv: list[str] | None) -> list[str]:
    if argv is None:
        argv = sys.argv[1:]
    if any(str(a).startswith("-") for a in argv):
        parser = argparse.ArgumentParser(
            prog="geokontrol-arayuz",
            description="GEOKONTROL masaüstü penceresi",
        )
        parser.add_argument("dosya", nargs="*", help="PDF veya Excel yolu")
        return list(parser.parse_args(list(argv)).dosya)
    return [str(a) for a in argv if str(a).strip()]


def _dosya_ac(yol: Path) -> None:
    if sys.platform == "win32":
        os.startfile(yol)  # type: ignore[attr-defined]
        return
    komut = ["open", str(yol)] if sys.platform == "darwin" else ["xdg-open", str(yol)]
    subprocess.run(komut, check=False)


class Arayuz:
    def __init__(self, tk, ttk, filedialog, scrolled, yollar: list[str]):
        self.tk = tk
        self.ttk = ttk
        self.filedialog = filedialog
        self.scrolled = scrolled
        self._mesgul = False
        self._kuyruk: queue.Queue = queue.Queue()
        self.son_html: Path | None = None
        self.son_excel: Path | None = None
        self.son_klasor: Path | None = None
        self.son_pdf: Path | None = None
        self._agac = None
        self._secili: dict = {}
        self._rozetler: dict = {}
        self._otomatik = bool(yollar)
        self._kilit: list = []
        self._pdf_widgetlar: list = []
        self._excel_widgetlar: list = []

        _dpi_ayarla()
        self.pencere = tk.Tk()
        import tkinter.font as tkfont

        varsayilan = tkfont.nametofont("TkDefaultFont")
        if sys.platform == "win32" and "Segoe UI" in set(tkfont.families()):
            self.aile = "Segoe UI"
        else:
            self.aile = varsayilan.cget("family")

        self.pencere.title("GEOKONTROL")
        self.pencere.minsize(780, 600)
        self.pencere.report_callback_exception = self._tk_hata
        self._ikon_yukle()

        self.mod = tk.StringVar(value="pdf")
        self.pdf_var = tk.StringVar()
        self.sablon_var = tk.StringVar()
        self.excel_var = tk.StringVar()
        self.cikti_var = tk.StringVar()
        self.durum = tk.StringVar(value="Hazır")
        self.cikti_ipucu = tk.StringVar()

        self._yerlestir()
        self._dosyalari_uygula(yollar)
        self._mod_guncelle()
        self._sonuc_dugmeleri()
        self._boyut()
        self._log(f"GEOKONTROL sürüm {__version__}")
        self._log(
            "Sonuçlar bu pencerede, raporun başlık sırasıyla gösterilir. "
            "Tarayıcı açılmaz."
        )
        self.pencere.after(100, self._kuyruk_isle)
        if self._otomatik and (self.pdf_var.get() or self.excel_var.get()):
            self.pencere.after(250, self._kontrol)

    def _font(self, boyut: int, kalin: bool = False):
        return (self.aile, boyut, "bold" if kalin else "normal")

    def _boyut(self) -> None:
        """Pencereyi içeriğe göre açar; alçak ekranda alta sığdırır."""
        self.pencere.update_idletasks()
        gen = max(900, self.pencere.winfo_reqwidth())
        yuk = self.pencere.winfo_reqheight()
        ekran_y = self.pencere.winfo_screenheight()
        tavan = max(600, ekran_y - 80)
        if yuk > tavan:
            yuk = tavan
        ekran_x = self.pencere.winfo_screenwidth()
        x = max(0, (ekran_x - gen) // 2)
        y = max(0, (ekran_y - yuk) // 6)
        self.pencere.geometry(f"{gen}x{yuk}+{x}+{y}")

    def _ikon_yukle(self) -> None:
        kok = depo_koku()
        if kok is None:
            return
        ikon = kok / "geokontrol.ico"
        if not ikon.is_file():
            return
        try:
            self.pencere.iconbitmap(str(ikon))
        except self.tk.TclError:
            pass

    def _yerlestir(self) -> None:
        tk = self.tk
        ttk = self.ttk
        ust = tk.Frame(self.pencere, bg=_BASLIK, padx=14, pady=8)
        ust.pack(fill="x")
        tk.Label(
            ust, text="GEOKONTROL", bg=_BASLIK, fg="white", font=self._font(18, True)
        ).pack(side="left")
        tk.Label(
            ust,
            text=f"sürüm {__version__}",
            bg=_BASLIK,
            fg="white",
            font=self._font(10),
        ).pack(side="right", pady=(8, 0))

        dis = ttk.Frame(self.pencere, padding=(12, 8))
        dis.pack(fill="both", expand=True)
        ttk.Label(
            dis,
            text="Geoteknik rapor hesap kontrolü. Raporu imzalayan mühendis sorumludur.",
            font=self._font(10),
        ).pack(anchor="w", pady=(0, 4))

        mod = ttk.Frame(dis)
        mod.pack(fill="x", pady=(2, 0))
        ttk.Label(mod, text="Ne kontrol edilsin?").pack(side="left", padx=(0, 12))
        pdf_radyo = ttk.Radiobutton(
            mod,
            text="Geoteknik rapor (PDF)",
            value="pdf",
            variable=self.mod,
            command=self._mod_guncelle,
        )
        excel_radyo = ttk.Radiobutton(
            mod,
            text="Excel veri dosyası",
            value="excel",
            variable=self.mod,
            command=self._mod_guncelle,
        )
        pdf_radyo.pack(side="left", padx=(0, 18))
        excel_radyo.pack(side="left")
        self._kilit.extend([pdf_radyo, excel_radyo])

        self.pdf_kutu = ttk.LabelFrame(dis, text="Geoteknik rapor (PDF)", padding=6)
        pdf_kutu = self.pdf_kutu
        self._pdf_widgetlar.extend(
            self._satir(pdf_kutu, self.pdf_var, [("Seç…", self._pdf_sec)])
        )
        ttk.Label(
            pdf_kutu,
            text="Seç düğmesini kullanın veya yolu yapıştırın. "
            "PDF'yi GeoKontrol simgesine de bırakabilirsiniz.",
            wraplength=860,
        ).pack(anchor="w", pady=(4, 0))

        ttk.Label(pdf_kutu, text="Doldurulan Excel şablonu (isteğe bağlı)").pack(
            anchor="w", pady=(8, 0)
        )
        self._pdf_widgetlar.extend(
            self._satir(
                pdf_kutu,
                self.sablon_var,
                [("Seç…", self._sablon_sec), ("Temizle", lambda: self.sablon_var.set(""))],
            )
        )
        ttk.Label(
            pdf_kutu,
            text="PDF'den okunan değerler bu dosyaya yazılır. Boş bırakılırsa yazılmaz.",
            wraplength=860,
        ).pack(anchor="w", pady=(4, 0))

        self.excel_kutu = ttk.LabelFrame(dis, text="Excel veri dosyası", padding=6)
        excel_kutu = self.excel_kutu
        self._excel_widgetlar.extend(
            self._satir(excel_kutu, self.excel_var, [("Seç…", self._excel_sec)])
        )
        ttk.Label(
            excel_kutu,
            text="Doldurulmuş şablonu seçin. PDF gerekmez. Çıktı kontrol.html olarak yazılır.",
            wraplength=860,
        ).pack(anchor="w", pady=(4, 0))

        self.cikti = ttk.LabelFrame(dis, text="Çıktı klasörü (isteğe bağlı)", padding=6)
        cikti = self.cikti
        cikti.pack(fill="x", pady=(8, 0))
        self._kilit.extend(
            self._satir(
                cikti,
                self.cikti_var,
                [("Seç…", self._cikti_sec), ("Temizle", lambda: self.cikti_var.set(""))],
            )
        )
        ttk.Label(cikti, textvariable=self.cikti_ipucu, wraplength=860).pack(
            anchor="w", pady=(4, 0)
        )

        eylem = ttk.Frame(dis)
        eylem.pack(fill="x", pady=(10, 0))
        self.btn_sablon = ttk.Button(
            eylem, text="Boş Excel şablonu", command=self._bos_sablon
        )
        self.btn_sablon.pack(side="left")
        self.btn_kontrol = ttk.Button(eylem, text="Kontrol Et", command=self._kontrol)
        self.btn_kontrol.pack(side="right")
        self._kilit.extend([self.btn_sablon, self.btn_kontrol])
        try:
            stil = ttk.Style()
            stil.configure("Kontrol.TButton", font=self._font(11, True), padding=(18, 8))
            self.btn_kontrol.configure(style="Kontrol.TButton")
        except self.tk.TclError:
            pass

        self.cubuk = ttk.Progressbar(dis, mode="determinate", maximum=100, value=0)
        self.cubuk.pack(fill="x", pady=(10, 2))
        ttk.Label(dis, textvariable=self.durum).pack(anchor="w")

        ozet = ttk.Frame(dis)
        ozet.pack(fill="x", pady=(6, 0))
        self.sayilar = {}
        for durum in DURUM_SIRASI:
            renk = _RENK[durum]
            kutu = tk.Frame(ozet, bg=renk, padx=6, pady=4)
            kutu.pack(side="left", fill="x", expand=True, padx=3)
            tk.Label(
                kutu,
                text=durum,
                bg=renk,
                fg="white",
                font=self._font(8, True),
                wraplength=200,
                justify="center",
            ).pack()
            etiket = tk.Label(kutu, text="0", bg=renk, fg="white", font=self._font(16, True))
            etiket.pack()
            self.sayilar[durum] = etiket

        süz = ttk.Frame(dis)
        süz.pack(fill="x", pady=(6, 0))
        self.filtre = tk.StringVar(value="tumu")
        for yazi, deger in (
            ("Tümü", "tumu"),
            ("Yalnız KALDI", "kaldi"),
            ("Yalnız UYARI", "uyari"),
        ):
            ttk.Radiobutton(
                süz, text=yazi, value=deger, variable=self.filtre, command=self._agaci_ciz
            ).pack(side="left", padx=(0, 10))
        ttk.Label(süz, text="Ara").pack(side="left", padx=(8, 4))
        self.ara = tk.StringVar()
        ara = ttk.Entry(süz, textvariable=self.ara, width=28)
        ara.pack(side="left", fill="x", expand=True)
        self.ara.trace_add("write", lambda *_a: self._agaci_ciz())

        bol = ttk.Panedwindow(dis, orient="horizontal")
        bol.pack(fill="both", expand=True, pady=(6, 0))
        sol = ttk.Frame(bol)
        sag = ttk.Frame(bol)
        bol.add(sol, weight=1)
        bol.add(sag, weight=2)
        self.agac_gorunum = ttk.Treeview(
            sol, columns=("durum", "adet"), show="tree headings", selectmode="browse"
        )
        self.agac_gorunum.heading("#0", text="Rapor başlığı")
        self.agac_gorunum.heading("durum", text="Durum")
        self.agac_gorunum.heading("adet", text="Adet")
        self.agac_gorunum.column("#0", width=280, stretch=True)
        self.agac_gorunum.column("durum", width=120, stretch=False)
        self.agac_gorunum.column("adet", width=48, stretch=False)
        for durum, renk in _RENK.items():
            self.agac_gorunum.tag_configure(durum, foreground=renk)
        self.agac_gorunum.pack(fill="both", expand=True, side="left")
        kaydir_agac = ttk.Scrollbar(sol, command=self.agac_gorunum.yview)
        kaydir_agac.pack(side="right", fill="y")
        self.agac_gorunum.configure(yscrollcommand=kaydir_agac.set)
        self.agac_gorunum.bind("<<TreeviewSelect>>", self._baslik_secildi)

        self.detay = ttk.Treeview(
            sag,
            columns=("parametre", "rapor", "hesap", "fark", "durum", "sayfa", "yonetmelik"),
            show="headings",
            selectmode="browse",
        )
        basliklar = (
            ("parametre", "Parametre", 220),
            ("rapor", "Raporda", 90),
            ("hesap", "GeoKontrol", 90),
            ("fark", "Fark", 70),
            ("durum", "Durum", 110),
            ("sayfa", "Sayfa", 50),
            ("yonetmelik", "Yönetmelik maddesi", 220),
        )
        for anahtar, yazi, gen in basliklar:
            self.detay.heading(anahtar, text=yazi)
            self.detay.column(anahtar, width=gen, stretch=anahtar in {"parametre", "yonetmelik"})
        for durum, renk in _RENK.items():
            self.detay.tag_configure(durum, foreground=renk)
        self.detay.pack(fill="both", expand=True)
        self.detay.bind("<<TreeviewSelect>>", self._kalem_secildi)
        self.detay.bind("<Double-1>", self._sayfa_ac)
        self.aciklama = self.scrolled(sag, height=6, wrap="word", font=self._font(9), state="disabled")
        self.aciklama.pack(fill="x", pady=(4, 0))

        self.log = self.scrolled(dis, height=3, wrap="word", font=self._font(9), state="normal")
        self.log.pack(fill="x", pady=(6, 0))
        self.log.bind("<Key>", self._log_tus)

        alt = ttk.Frame(dis)
        alt.pack(fill="x", pady=(8, 0))
        self.btn_rapor = ttk.Button(alt, text="Dışa Aktar", command=self._disa_aktar)
        self.btn_klasor = ttk.Button(alt, text="Klasörü Aç", command=self._klasoru_ac)
        self.btn_guncelle = ttk.Button(alt, text="Güncelle", command=self._guncelle)
        self.btn_rapor.pack(side="left")
        self.btn_klasor.pack(side="left", padx=(6, 0))
        self.btn_guncelle.pack(side="right")
        self._kilit.append(self.btn_guncelle)
        self._rozet_hazirla()

    def _satir(self, parent, var, dugmeler):
        cer = self.ttk.Frame(parent)
        cer.pack(fill="x", pady=2)
        entry = self.ttk.Entry(cer, textvariable=var)
        entry.pack(side="left", fill="x", expand=True)
        self._bagla_temizle(entry, var)
        widgetlar = [entry]
        for metin, komut in dugmeler:
            btn = self.ttk.Button(cer, text=metin, command=komut)
            btn.pack(side="left", padx=(6, 0))
            widgetlar.append(btn)
        return widgetlar

    def _bagla_temizle(self, entry, var) -> None:
        def temizle(_event=None):
            var.set(yol_temizle(var.get()))

        entry.bind("<FocusOut>", temizle)

    def _log_tus(self, event):
        kontrol = (event.state & 0x4) or (event.state & 0x8)
        if kontrol and event.keysym.lower() in {"c", "a", "insert"}:
            return None
        if event.keysym in {"Left", "Right", "Up", "Down", "Home", "End", "Prior", "Next", "Shift_L", "Shift_R"}:
            return None
        return "break"

    def _log(self, metin: str) -> None:
        self.log.insert("end", metin.rstrip() + "\n")
        self.log.see("end")

    def _ui(self, fn) -> None:
        self._kuyruk.put(fn)

    def _kuyruk_isle(self) -> None:
        try:
            if not self.pencere.winfo_exists():
                return
        except self.tk.TclError:
            return
        try:
            while True:
                fn = self._kuyruk.get_nowait()
                try:
                    fn()
                except Exception:
                    self._hata(
                        "Pencerede beklenmeyen bir hata oluştu.",
                        traceback.format_exc(),
                    )
        except queue.Empty:
            pass
        try:
            if self.pencere.winfo_exists():
                self.pencere.after(100, self._kuyruk_isle)
        except self.tk.TclError:
            pass

    def _tk_hata(self, exc_type, exc, tb) -> None:
        metin = "".join(traceback.format_exception(exc_type, exc, tb))
        try:
            self._hata("Pencerede beklenmeyen bir hata oluştu.", metin)
        except Exception:
            pass

    def _durum_widget(self, widgetlar, acik: bool) -> None:
        durum = "normal" if acik else "disabled"
        for widget in widgetlar:
            try:
                widget.configure(state=durum)
            except self.tk.TclError:
                pass

    def _mod_guncelle(self) -> None:
        pdf = self.mod.get() == "pdf"
        if pdf:
            self.cikti_ipucu.set("Boş bırakılırsa kontrol.html PDF'nin yanına yazılır.")
            self.excel_kutu.pack_forget()
            self.pdf_kutu.pack(fill="x", pady=(8, 0), before=self.cikti)
        else:
            self.cikti_ipucu.set(
                "Boş bırakılırsa kontrol.html Excel dosyasının yanına yazılır."
            )
            self.pdf_kutu.pack_forget()
            self.excel_kutu.pack(fill="x", pady=(8, 0), before=self.cikti)
        if self._mesgul:
            return
        self._durum_widget(self._pdf_widgetlar, True)
        self._durum_widget(self._excel_widgetlar, True)

    def _mesgul_ayarla(self, mesgul: bool) -> None:
        self._mesgul = mesgul
        if mesgul:
            self.cubuk.configure(mode="indeterminate")
            self.cubuk.start(12)
            self._durum_widget(self._kilit, False)
            self._durum_widget(self._pdf_widgetlar, False)
            self._durum_widget(self._excel_widgetlar, False)
            self._durum_widget([self.btn_rapor, self.btn_klasor], False)
            return
        self.cubuk.stop()
        self.cubuk.configure(mode="determinate", value=0)
        self._durum_widget(self._kilit, True)
        self._mod_guncelle()
        self._sonuc_dugmeleri()

    def _sonuc_dugmeleri(self) -> None:
        rapor = self.son_html is not None and self.son_html.is_file()
        klasor = self.son_klasor is not None and self.son_klasor.is_dir()
        self._durum_widget([self.btn_rapor], rapor)
        self._durum_widget([self.btn_klasor], klasor)

    def _baslangic(self, var) -> str:
        metin = yol_temizle(var.get())
        if metin:
            yol = Path(metin)
            if yol.is_dir():
                return str(yol)
            if yol.parent.is_dir():
                return str(yol.parent)
        return str(Path.cwd())

    def _yol(self, var) -> str:
        metin = yol_temizle(var.get())
        var.set(metin)
        return metin

    def _pdf_sec(self) -> None:
        yol = self.filedialog.askopenfilename(
            title="Geoteknik rapor PDF",
            filetypes=[("PDF", "*.pdf"), ("Tüm dosyalar", "*.*")],
            initialdir=self._baslangic(self.pdf_var),
        )
        if yol:
            self.pdf_var.set(yol)
            self.mod.set("pdf")
            self._mod_guncelle()

    def _excel_sec(self) -> None:
        yol = self.filedialog.askopenfilename(
            title="Excel veri dosyası",
            filetypes=[("Excel", "*.xlsx"), ("Tüm dosyalar", "*.*")],
            initialdir=self._baslangic(self.excel_var),
        )
        if yol:
            self.excel_var.set(yol)
            self.mod.set("excel")
            self._mod_guncelle()

    def _sablon_sec(self) -> None:
        yol = self.filedialog.asksaveasfilename(
            title="Doldurulan şablonun kaydedileceği yer",
            defaultextension=".xlsx",
            filetypes=[("Excel", "*.xlsx")],
            initialfile="doldurulmus.xlsx",
            initialdir=self._baslangic(self.pdf_var),
        )
        if yol:
            self.sablon_var.set(yol)

    def _cikti_sec(self) -> None:
        yol = self.filedialog.askdirectory(
            title="Çıktı klasörü",
            initialdir=self._baslangic(self.cikti_var) if self.cikti_var.get() else self._baslangic(self.pdf_var),
        )
        if yol:
            self.cikti_var.set(yol)

    def _dosyalari_uygula(self, yollar: list[str]) -> None:
        pdf, excel, uyarilar = dosyalari_ayir(yollar)
        if pdf:
            self.mod.set("pdf")
            self.pdf_var.set(pdf)
            self._log("PDF seçildi: " + pdf)
        elif excel:
            self.mod.set("excel")
            self.excel_var.set(excel)
            self._log("Excel seçildi: " + excel)
        for uyari in uyarilar:
            self._log(uyari)

    def _kontrol(self) -> None:
        if self._mesgul:
            return
        pdf_modu = self.mod.get() == "pdf"
        pdf = self._yol(self.pdf_var) if pdf_modu else ""
        sablon = self._yol(self.sablon_var) if pdf_modu else ""
        excel = self._yol(self.excel_var) if not pdf_modu else ""
        cikti = self._yol(self.cikti_var)
        if pdf_modu and not pdf:
            self._hata("Geoteknik rapor PDF'sini seçin.")
            return
        if not pdf_modu and not excel:
            self._hata("Excel veri dosyasını seçin.")
            return
        if sablon and Path(sablon).is_file() and not self._sor(
            "Bu şablon dosyasının üzerine yazılsın mı?\n\n" + sablon
        ):
            return
        self._mesgul_ayarla(True)
        self.durum.set("Kontrol ediliyor…")
        self._log("—")
        threading.Thread(
            target=self._kontrol_is,
            args=(pdf, excel, sablon, cikti),
            daemon=True,
        ).start()

    def _kontrol_is(self, pdf: str, excel: str, sablon: str, cikti: str) -> None:
        try:
            sonuc = kontrol_calistir(
                pdf=pdf or None,
                excel_veri=excel or None,
                sablon=sablon or None,
                cikti_klasoru=cikti or None,
                ilerleme=lambda metin: self._ui(lambda metin=metin: self._log(metin)),
            )
        except KontrolHatasi as exc:
            self._ui(lambda exc=exc: self._kontrol_hata(exc.mesaj, exc.ayrinti))
            return
        except Exception:
            ayrinti = traceback.format_exc()
            self._ui(
                lambda ayrinti=ayrinti: self._kontrol_hata(
                    "Kontrol sırasında beklenmeyen bir hata oluştu.",
                    ayrinti,
                )
            )
            return
        self._ui(lambda sonuc=sonuc: self._kontrol_bitti(sonuc))

    def _kontrol_bitti(self, sonuc: KontrolCiktisi) -> None:
        self.son_html = sonuc.html
        self.son_excel = sonuc.excel
        self.son_klasor = sonuc.klasor
        self.son_pdf = sonuc.pdf_kaynak
        self._agac = sonuc.agac
        for durum in DURUM_SIRASI:
            self.sayilar[durum].configure(text=str(sonuc.ozet.get(durum, 0)))
        self._agaci_ciz()
        self._mesgul_ayarla(False)
        self.cubuk.configure(mode="determinate", value=100)
        if sonuc.ozet.get(DURUM_KALDI, 0):
            self.durum.set("Bitti. KALDI maddeleri soldaki başlık ağacında.")
        elif sonuc.ozet.get(DURUM_UYARI, 0):
            self.durum.set("Bitti. UYARI maddeleri soldaki başlık ağacında.")
        else:
            self.durum.set("Bitti. Sonuçlar bu pencerede.")

    def _kontrol_hata(self, mesaj: str, ayrinti: str) -> None:
        self._mesgul_ayarla(False)
        self.durum.set("Hata.")
        self._log("Hata: " + mesaj)
        self._hata(mesaj, ayrinti)

    def _bos_sablon(self) -> None:
        if self._mesgul:
            return
        yol = self.filedialog.asksaveasfilename(
            title="Boş Excel şablonu",
            defaultextension=".xlsx",
            filetypes=[("Excel", "*.xlsx")],
            initialfile="sablon.xlsx",
            initialdir=self._baslangic(self.cikti_var),
        )
        if not yol:
            return
        try:
            yazilan = bos_sablon(yol)
        except OSError as exc:
            self._hata("Şablon yazılamadı.", str(exc))
            return
        self._log(f"Boş şablon yazıldı: {yazilan}")
        try:
            _dosya_ac(yazilan)
        except OSError as exc:
            self._hata("Şablon yazıldı, açılamadı.", str(exc))

    def _disa_aktar(self) -> None:
        """HTML ve Excel paylaşım dosyası. Tarayıcı açılmaz."""
        if self.son_html is None or not self.son_html.is_file():
            self._hata("Dışa aktarılacak sonuç yok. Önce Kontrol Et'e basın.")
            return
        satirlar = [str(self.son_html)]
        if self.son_excel is not None and self.son_excel.is_file():
            satirlar.append(str(self.son_excel))
        self._bilgi(
            "Paylaşım dosyaları hazır. Tarayıcı açılmadı.\n\n" + "\n".join(satirlar)
        )

    def _klasoru_ac(self) -> None:
        if self.son_klasor is None or not self.son_klasor.is_dir():
            self._hata("Açılacak klasör yok. Önce Kontrol Et'e basın.")
            return
        try:
            _dosya_ac(self.son_klasor)
        except OSError as exc:
            self._hata("Klasör açılamadı.", str(exc))

    def _guncelle(self) -> None:
        if self._mesgul:
            return
        kok = depo_koku()
        if kok is None:
            self._hata(
                "Program klasörü bulunamadı.",
                "Güncelleme için geokontrol klasöründeki arayuz.bat dosyasını kullanın.",
            )
            return
        if not self._sor(
            "Program internetten güncellensin mi?\n\n"
            "Yeni sürüm alınır ve kurulur. İşlem bitince programı kapatıp yeniden açın."
        ):
            return
        self._mesgul_ayarla(True)
        self.durum.set("Güncelleniyor. Bu pencere açık kalsın.")
        self._log("Güncelleme başlıyor…")
        threading.Thread(target=self._guncelle_is, args=(kok,), daemon=True).start()

    def _guncelle_is(self, kok: Path) -> None:
        try:
            sonuc = guncelle(kok, ilerleme=lambda metin: self._ui(lambda metin=metin: self._log(metin)))
        except Exception:
            ayrinti = traceback.format_exc()
            self._ui(
                lambda ayrinti=ayrinti: self._guncelle_bitti(
                    GuncellemeSonucu(False, "Güncelleme sırasında beklenmeyen bir hata oluştu.", ayrinti)
                )
            )
            return
        self._ui(lambda sonuc=sonuc: self._guncelle_bitti(sonuc))

    def _guncelle_bitti(self, sonuc: GuncellemeSonucu) -> None:
        self._mesgul_ayarla(False)
        self._log(sonuc.mesaj)
        if sonuc.tamam:
            self.durum.set("Güncelleme bitti. Programı yeniden açın.")
            self._bilgi(
                "Güncelleme bitti.\n\n"
                "Yeni sürümün yüklenmesi için bu pencereyi kapatıp programı yeniden açın.\n"
                "arayuz.bat dosyasına veya masaüstündeki GeoKontrol simgesine çift tıklayın."
            )
            return
        self.durum.set("Güncelleme olmadı.")
        self._hata(sonuc.mesaj, sonuc.ayrinti)

    def _diyalog(self, metin: str, dugmeler: list[tuple[str, object]]):
        pencere = self.tk.Toplevel(self.pencere)
        pencere.title("GEOKONTROL")
        pencere.transient(self.pencere)
        pencere.resizable(False, False)
        cer = self.ttk.Frame(pencere, padding=14)
        cer.pack(fill="both", expand=True)
        self.ttk.Label(cer, text=metin, wraplength=440, justify="left").pack(anchor="w")
        alt = self.ttk.Frame(cer)
        alt.pack(fill="x", pady=(12, 0))
        for yazi, komut in dugmeler:
            self.ttk.Button(alt, text=yazi, command=komut).pack(side="right", padx=(6, 0))
        pencere.grab_set()
        pencere.bind("<Escape>", lambda _e: pencere.destroy())
        self.pencere.update_idletasks()
        return pencere

    def _sor(self, metin: str) -> bool:
        cevap = {"evet": False}
        pencere = None

        def evet():
            cevap["evet"] = True
            pencere.destroy()

        pencere = self._diyalog(metin, [("Hayır", lambda: pencere.destroy()), ("Evet", evet)])
        pencere.wait_window()
        return cevap["evet"]

    def _bilgi(self, metin: str) -> None:
        pencere = None
        pencere = self._diyalog(metin, [("Tamam", lambda: pencere.destroy())])
        pencere.wait_window()

    def _hata(self, mesaj: str, ayrinti: str = "") -> None:
        pencere = self.tk.Toplevel(self.pencere)
        pencere.title("GEOKONTROL")
        pencere.transient(self.pencere)
        cer = self.ttk.Frame(pencere, padding=14)
        cer.pack(fill="both", expand=True)
        self.ttk.Label(cer, text=mesaj, wraplength=460, justify="left").pack(anchor="w")
        tut = {"kutu": None}

        def goster():
            if tut["kutu"] is not None:
                return
            yazi = self.scrolled(cer, height=12, wrap="word", font=self._font(9))
            yazi.pack(fill="both", expand=True, pady=(8, 0))
            yazi.insert("1.0", ayrinti or mesaj)
            tut["kutu"] = yazi
            pencere.geometry("560x420")
            pencere.resizable(True, True)

        def kopyala():
            metin = ayrinti or mesaj
            kutu = tut["kutu"]
            if kutu is not None:
                secilen = kutu.get("1.0", "end").strip()
                if secilen:
                    metin = secilen
            self.pencere.clipboard_clear()
            self.pencere.clipboard_append(metin)

        alt = self.ttk.Frame(cer)
        alt.pack(fill="x", pady=(12, 0))
        if ayrinti.strip():
            self.ttk.Button(alt, text="Ayrıntı", command=goster).pack(side="left")
        self.ttk.Button(alt, text="Kopyala", command=kopyala).pack(side="left", padx=(6, 0))
        self.ttk.Button(alt, text="Tamam", command=pencere.destroy).pack(side="right")
        pencere.grab_set()
        pencere.bind("<Escape>", lambda _e: pencere.destroy())
        pencere.resizable(False, False)

    def _rozet_hazirla(self) -> None:
        for durum, renk in _RENK.items():
            img = self.tk.PhotoImage(width=12, height=12)
            img.put(renk, to=(0, 0, 12, 12))
            self._rozetler[durum] = img

    def _agaci_ciz(self) -> None:
        if not hasattr(self, "agac_gorunum"):
            return
        self.agac_gorunum.delete(*self.agac_gorunum.get_children())
        self._secili.clear()
        agac = self._agac
        if agac is None:
            return
        from geokontrol.baslik import durum_yig, norm_tr

        sorgu = norm_tr(self.ara.get() or "")
        filtre = self.filtre.get()

        def uygun(baslik) -> bool:
            durum, say = durum_yig(baslik)
            if filtre == "kaldi" and say.get(DURUM_KALDI, 0) == 0 and baslik.kimlik not in {"eksik", "disari"}:
                if not any(uygun(c) for c in baslik.cocuklar):
                    return False
            if filtre == "uyari" and say.get(DURUM_UYARI, 0) == 0 and say.get(DURUM_KALDI, 0) == 0:
                if not any(uygun(c) for c in baslik.cocuklar):
                    return False
            if sorgu and sorgu not in norm_tr(baslik.tam_ad if baslik.numara else baslik.ad):
                if not any(uygun(c) for c in baslik.cocuklar):
                    return False
            return True

        def ekle(parent, baslik) -> None:
            if not uygun(baslik):
                return
            durum, say = durum_yig(baslik)
            adet = sum(say.values())
            yazi = baslik.tam_ad if baslik.numara else baslik.ad
            img = self._rozetler.get(durum)
            secenek = {
                "text": yazi,
                "values": (durum, adet or ""),
                "tags": ((durum,) if durum else ()),
            }
            if img is not None:
                secenek["image"] = img
            iid = self.agac_gorunum.insert(parent, "end", **secenek)
            self._secili[iid] = baslik
            for cocuk in baslik.cocuklar:
                ekle(iid, cocuk)
            self.agac_gorunum.item(iid, open=True)

        for kok in list(agac.kokler) + [agac.eksik, agac.disari]:
            ekle("", kok)
        ilk = self.agac_gorunum.get_children()
        if ilk:
            self.agac_gorunum.selection_set(ilk[0])
            self.agac_gorunum.focus(ilk[0])
            self._baslik_goster(self._secili.get(ilk[0]))

    def _baslik_secildi(self, _olay=None) -> None:
        secim = self.agac_gorunum.selection()
        if not secim:
            return
        self._baslik_goster(self._secili.get(secim[0]))

    def _gorunen_kalemler(self, baslik):
        filtre = self.filtre.get()
        kalemler = list(baslik.kalemler)
        if filtre == "kaldi":
            return [k for k in kalemler if k.durum == DURUM_KALDI]
        if filtre == "uyari":
            return [k for k in kalemler if k.durum in {DURUM_UYARI, DURUM_KALDI}]
        return kalemler

    def _baslik_goster(self, baslik) -> None:
        self.detay.delete(*self.detay.get_children())
        self._detay_kalem = {}
        if baslik is None:
            self._yazi_yaz("")
            return
        from geokontrol.sonuc import tr_sayi

        for i, k in enumerate(self._gorunen_kalemler(baslik)):
            if isinstance(k.fark_yuzde, float):
                fark = tr_sayi(k.fark_yuzde, 1) + " %"
            elif k.fark is not None:
                fark = tr_sayi(k.fark) if isinstance(k.fark, float) else str(k.fark)
            else:
                fark = "—"
            rapor = tr_sayi(k.rapor) if isinstance(k.rapor, float) else (k.rapor if k.rapor is not None else "—")
            hesap = tr_sayi(k.hesap) if isinstance(k.hesap, float) else (k.hesap if k.hesap is not None else "—")
            iid = self.detay.insert(
                "", "end",
                values=(k.ad, rapor, hesap, fark, k.durum, k.sayfa or baslik.sayfa or "—", k.kaynak),
                tags=(k.durum,),
            )
            self._detay_kalem[iid] = k
        notlar = []
        if baslik.sayfa:
            notlar.append(f"Sayfa {baslik.sayfa}–{baslik.sayfa_bit or baslik.sayfa}.")
        if baslik.moduller:
            notlar.append("Eşlenen kontroller: " + ", ".join(baslik.moduller) + ".")
        self._yazi_yaz(" ".join(notlar))
        ilk = self.detay.get_children()
        if ilk:
            self.detay.selection_set(ilk[0])
            self._kalem_metni(self._detay_kalem[ilk[0]])

    def _kalem_secildi(self, _olay=None) -> None:
        secim = self.detay.selection()
        if not secim:
            return
        kalem = getattr(self, "_detay_kalem", {}).get(secim[0])
        if kalem is not None:
            self._kalem_metni(kalem)

    def _kalem_metni(self, k) -> None:
        ara = ", ".join(f"{a}={b}" for a, b in list(k.ara.items())[:12])
        parca = [
            k.ad,
            "Formül: " + (k.formul or "—"),
            "Yönetmelik: " + (k.kaynak or "—"),
            "Not: " + (k.not_ or "—"),
        ]
        if getattr(k, "girdi_notu", ""):
            parca.append("Girdi: " + k.girdi_notu)
        if ara:
            parca.append("Ara değerler: " + ara)
        self._yazi_yaz("\n".join(parca))

    def _yazi_yaz(self, metin: str) -> None:
        self.aciklama.configure(state="normal")
        self.aciklama.delete("1.0", "end")
        self.aciklama.insert("1.0", metin)
        self.aciklama.configure(state="disabled")

    def _sayfa_ac(self, _olay=None) -> None:
        secim = self.detay.selection()
        if not secim or self.son_pdf is None:
            return
        kalem = getattr(self, "_detay_kalem", {}).get(secim[0])
        sayfa = None
        if kalem is not None and kalem.sayfa:
            sayfa = int(kalem.sayfa)
        self._pdf_sayfasi(self.son_pdf, sayfa)

    def _pdf_sayfasi(self, yol: Path, sayfa: int | None) -> None:
        if sys.platform == "win32":
            try:
                os.startfile(str(yol))  # noqa: S606
                return
            except OSError as exc:
                self._hata("PDF açılamadı.", str(exc))
                return
        try:
            subprocess.Popen(["xdg-open", str(yol)])
        except OSError as exc:
            self._hata("PDF açılamadı.", str(exc))
        if sayfa:
            self._log(f"PDF açıldı. İlgili sayfa: {sayfa}.")

    def calistir(self) -> None:
        self.pencere.mainloop()


def main(argv: list[str] | None = None) -> int:
    try:
        yollar = _arguman_yollari(argv)
    except SystemExit:
        raise
    try:
        import tkinter as tk
        from tkinter import filedialog, ttk
        from tkinter.scrolledtext import ScrolledText
    except Exception as exc:
        _acilamadi(
            "Pencere açılamadı.\n\n"
            "Tkinter kurulu değil veya ekran kullanılamıyor.\n\n"
            f"Ayrıntı: {exc}"
        )
        return 1
    try:
        Arayuz(tk, ttk, filedialog, ScrolledText, yollar).calistir()
    except tk.TclError as exc:
        _acilamadi(
            "Pencere açılamadı.\n\n"
            "Ekran bulunamadı.\n\n"
            f"Ayrıntı: {exc}"
        )
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
