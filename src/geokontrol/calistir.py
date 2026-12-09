"""Arayüzün çağırdığı kontrol ve güncelleme.

Tkinter kullanmaz. `python -m geokontrol arayuz` bu fonksiyonları arka planda çalıştırır.
"""

from __future__ import annotations

import os
import shutil
import subprocess
import sys
import zipfile
from collections.abc import Callable
from dataclasses import dataclass, field
from pathlib import Path
from urllib.parse import unquote, urlparse

from geokontrol.io.excel import oku, sablon_yaz
from geokontrol.io.pdf_oku import oku_geoteknik
from geokontrol.io.rapor import excel_yaz, html_yaz, pdf_yaz
from geokontrol.motor import kontrol_et, ozet
from geokontrol.sonuc import DURUM_BILGI, DURUM_GECTI, DURUM_KALDI, DURUM_UYARI

# HTML rapordaki rozetlerle aynı sıra ve aynı yazım.
DURUM_SIRASI = (DURUM_GECTI, DURUM_UYARI, DURUM_KALDI, DURUM_BILGI)

ILERLEME = Callable[[str], None]


class KontrolHatasi(Exception):
    """Kullanıcıya düz Türkçe gösterilen, beklenen hata."""

    def __init__(self, mesaj: str, ayrinti: str = ""):
        super().__init__(mesaj)
        self.mesaj = mesaj
        self.ayrinti = ayrinti


@dataclass
class KontrolCiktisi:
    html: Path
    excel: Path
    pdf: Path
    klasor: Path
    ozet: dict[str, int]
    sablon: Path | None = None
    kod: int = 0
    adimlar: list[str] = field(default_factory=list)
    agac: object | None = None
    kalemler: list = field(default_factory=list)
    pdf_kaynak: Path | None = None


@dataclass
class GuncellemeSonucu:
    tamam: bool
    mesaj: str
    ayrinti: str = ""


def yol_temizle(ham: str | None) -> str:
    """Yapıştırılan veya sürüklenen yolu tırnak ve file: önekinden arındırır."""
    metin = (ham or "").strip()
    if len(metin) >= 2 and metin[0] == metin[-1] and metin[0] in "\"'":
        metin = metin[1:-1].strip()
    if len(metin) >= 2 and metin[0] == "{" and metin[-1] == "}":
        metin = metin[1:-1].strip()
    if metin.lower().startswith("file:"):
        yol = unquote(urlparse(metin).path)
        if len(yol) >= 3 and yol[0] == "/" and yol[2] == ":":
            yol = yol[1:]
        metin = yol
    return metin


def dosyalari_ayir(yollar: list[str]) -> tuple[str | None, str | None, list[str]]:
    """Bırakılan yolları (pdf, excel, uyarılar) olarak ayırır.

    PDF varsa o seçilir. Excel, PDF yoksa veri dosyasıdır. İkisi birden
    bırakılırsa PDF kalır; Excel şablon çıktısı sanılıp üzerine yazılmaz.
    """
    pdfler: list[str] = []
    exeller: list[str] = []
    uyarilar: list[str] = []
    for ham in yollar:
        temiz = yol_temizle(ham)
        if not temiz:
            continue
        ek = Path(temiz).suffix.lower()
        if ek == ".pdf":
            pdfler.append(temiz)
        elif ek in {".xlsx", ".xlsm"}:
            exeller.append(temiz)
        elif ek == ".xls":
            uyarilar.append(
                "Eski .xls dosyası okunmaz. Excel'de .xlsx olarak kaydedin: " + temiz
            )
        else:
            uyarilar.append("PDF veya Excel (.xlsx) seçin: " + temiz)
    pdf = pdfler[0] if pdfler else None
    excel = exeller[0] if exeller else None
    if pdf and excel:
        uyarilar.append(
            "Hem PDF hem Excel bırakıldı. PDF seçildi. "
            "Yalnız Excel ile kontrol için PDF olmadan bırakın: " + excel
        )
        excel = None
    return pdf, excel, uyarilar


def rapor_yollari(klasor: Path, dokunulmaz: Path | None = None) -> tuple[Path, Path, Path]:
    """kontrol.html, kontrol.xlsx ve kontrol.pdf. Girdi dosyasının üzerine yazılmaz."""
    html = klasor / "kontrol.html"
    excel = klasor / "kontrol.xlsx"
    pdf = klasor / "kontrol.pdf"
    if dokunulmaz is None:
        return html, excel, pdf
    try:
        hedef = dokunulmaz.resolve()
    except OSError:
        hedef = dokunulmaz

    def kac(yol: Path, yedek: str) -> Path:
        try:
            ayni = yol.resolve() == hedef
        except OSError:
            ayni = False
        return klasor / yedek if ayni else yol

    return (
        kac(html, "kontrol_rapor.html"),
        kac(excel, "kontrol_rapor.xlsx"),
        kac(pdf, "kontrol_rapor.pdf"),
    )


def bos_sablon(yol: str | Path) -> Path:
    """Boş Excel şablonunu yazar. Penceredeki düğme bunu çağırır."""
    return sablon_yaz(yol)


def depo_koku(baslangic: Path | None = None) -> Path | None:
    """pyproject.toml ve .git içeren klasör. Güncelleme bu klasörde çalışır."""
    adaylar: list[Path] = []
    if baslangic is not None:
        adaylar.append(Path(baslangic))
    adaylar.append(Path.cwd())
    adaylar.extend(Path(__file__).resolve().parents)
    gorulen: set[Path] = set()
    for ham in adaylar:
        try:
            kok = ham.resolve()
        except OSError:
            continue
        for ata in (kok, *kok.parents):
            if ata in gorulen:
                continue
            gorulen.add(ata)
            if (ata / "pyproject.toml").is_file() and (ata / ".git").exists():
                return ata
    return None


def _surum_calisiyor(komut: list[str]) -> bool:
    try:
        tamam = subprocess.run(
            komut,
            capture_output=True,
            timeout=20,
            check=False,
        )
    except (OSError, subprocess.TimeoutExpired):
        return False
    return tamam.returncode == 0


def python_komutu() -> list[str] | None:
    """kontrol.bat ile aynı sıra.

    `python --version` çalışırsa `py` hiç çağrılmaz. `py` bu makinede askıda
    kalabildiği için yalnız `python` yoksa ve yalnızca `py -3.13` olarak denenir.
    İkisi de yoksa çalışan yorumlayıcı kullanılır.
    """
    if _surum_calisiyor(["python", "--version"]):
        return ["python"]
    if _surum_calisiyor(["py", "-3.13", "--version"]):
        return ["py", "-3.13"]
    if sys.executable:
        return [sys.executable]
    return None


def git_yolu() -> str | None:
    """kontrol.bat ile aynı sıra: `where git`, yoksa Program Files altındaki git.exe."""
    if sys.platform == "win32":
        try:
            tamam = subprocess.run(
                ["where", "git"],
                capture_output=True,
                text=True,
                encoding="utf-8",
                errors="replace",
                timeout=15,
                check=False,
            )
        except (OSError, subprocess.TimeoutExpired):
            tamam = None
        if tamam is not None and tamam.returncode == 0:
            for satir in (tamam.stdout or "").splitlines():
                yol = satir.strip().strip('"')
                if yol:
                    return yol
        kok = os.environ.get("ProgramFiles", r"C:\Program Files")
        sabit = str(Path(kok) / "Git" / "cmd" / "git.exe")
        if Path(sabit).is_file():
            return sabit
        return None
    return shutil.which("git")


def _kirp(metin: str, limit: int = 4000) -> str:
    metin = (metin or "").strip()
    if len(metin) <= limit:
        return metin
    return metin[-limit:]


def _calistir(komut: list[str], cwd: Path, timeout: int) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        komut,
        cwd=str(cwd),
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        timeout=timeout,
        check=False,
    )


def guncelle(depo: str | Path, ilerleme: ILERLEME | None = None) -> GuncellemeSonucu:
    """git pull --ff-only origin main, ardından python -m pip install -e . -q."""
    depo = Path(depo)
    if not (depo / ".git").exists():
        return GuncellemeSonucu(
            False,
            "Bu klasör bir Git kopyası değil. Güncelleme yapılamadı.",
            str(depo),
        )
    if not (depo / "pyproject.toml").is_file():
        return GuncellemeSonucu(
            False,
            "Kurulum dosyası bulunamadı. Güncelleme yapılamadı.",
            str(depo / "pyproject.toml"),
        )
    git = git_yolu()
    if not git:
        return GuncellemeSonucu(
            False,
            "Git bulunamadı. Güncelleme yapılamadı.",
            "Git for Windows kurun: https://git-scm.com/download/win\n"
            "Kurulumdan sonra programı yeniden açıp Güncelle'ye basın.",
        )
    if ilerleme:
        ilerleme("Yeni sürüm alınıyor. GitHub girişi gerekirse açılan pencereyi kullanın.")
    cek = [git, "pull", "--ff-only", "origin", "main"]
    try:
        cekim = _calistir(cek, depo, timeout=180)
    except subprocess.TimeoutExpired:
        return GuncellemeSonucu(
            False,
            "Güncelleme çok uzun sürdü ve durduruldu.",
            "Komut: " + " ".join(cek),
        )
    except OSError as exc:
        return GuncellemeSonucu(False, "Güncelleme başlatılamadı.", str(exc))
    cekim_yazi = _kirp((cekim.stdout or "") + (cekim.stderr or ""))
    if cekim.returncode != 0:
        return GuncellemeSonucu(
            False,
            "Güncelleme alınamadı. İnternet bağlantısını ve GitHub oturumunu kontrol edin.",
            cekim_yazi or "git pull başarısız oldu.",
        )
    py = python_komutu()
    if not py:
        return GuncellemeSonucu(
            False,
            "Python bulunamadı. Microsoft Store'dan Python 3.13 kurun.",
            "python --version komutu çalışmalıdır.",
        )
    if ilerleme:
        ilerleme("Program kuruluyor…")
    kur = [*py, "-m", "pip", "install", "-e", ".", "-q"]
    try:
        kurulum = _calistir(kur, depo, timeout=600)
    except subprocess.TimeoutExpired:
        return GuncellemeSonucu(
            False,
            "Kurulum çok uzun sürdü ve durduruldu.",
            "Komut: " + " ".join(kur),
        )
    except OSError as exc:
        return GuncellemeSonucu(False, "Kurulum başlatılamadı.", str(exc))
    if kurulum.returncode != 0:
        return GuncellemeSonucu(
            False,
            "Kurulum tamamlanamadı.",
            _kirp((kurulum.stdout or "") + (kurulum.stderr or "")) or "pip başarısız oldu.",
        )
    return GuncellemeSonucu(
        True,
        "Güncelleme bitti. Yeni sürümün yüklenmesi için programı kapatıp yeniden açın.",
        cekim_yazi,
    )


def _adim(adimlar: list[str], ilerleme: ILERLEME | None, metin: str) -> None:
    adimlar.append(metin)
    if ilerleme:
        ilerleme(metin)


def _istege_bagli(deger: str | Path | None) -> Path | None:
    if deger is None:
        return None
    metin = yol_temizle(str(deger))
    if not metin:
        return None
    return Path(metin).expanduser()


def _hazir_dosya(deger: str | Path | None, ad: str) -> Path | None:
    yol = _istege_bagli(deger)
    if yol is None:
        return None
    if yol.is_dir():
        raise KontrolHatasi(f"{ad} bir klasör. Dosya seçin.", str(yol))
    if not yol.is_file():
        raise KontrolHatasi(f"{ad} bulunamadı.", str(yol))
    return yol


def kontrol_calistir(
    *,
    pdf: str | Path | None = None,
    excel_veri: str | Path | None = None,
    sablon: str | Path | None = None,
    cikti_klasoru: str | Path | None = None,
    ocr: bool = False,
    ilerleme: ILERLEME | None = None,
) -> KontrolCiktisi:
    """PDF veya Excel veri dosyasını kontrol eder, raporları klasöre yazar.

    PDF verilirse isteğe bağlı `sablon` yoluna çıkarılan değerler yazılır
    (komut satırındaki --sablon). Excel veri dosyası tek başına `kontrol veri.xlsx`
    yoludur. Çıktı klasörü boşsa dosyanın yanına `kontrol.html` yazılır.
    """
    pdf_yol = _hazir_dosya(pdf, "Geoteknik rapor")
    excel_yol = _hazir_dosya(excel_veri, "Excel veri dosyası")
    sablon_yol = _istege_bagli(sablon)
    klasor = _istege_bagli(cikti_klasoru)

    if pdf_yol is not None and excel_yol is not None:
        raise KontrolHatasi(
            "PDF ve Excel veri dosyasını aynı anda seçmeyin.",
            "Geoteknik rapor için PDF'yi kullanın. Hazır tablo için yalnız Excel veri dosyasını seçin.",
        )
    if pdf_yol is None and excel_yol is None:
        raise KontrolHatasi("Geoteknik rapor PDF'sini veya Excel veri dosyasını seçin.")
    if sablon_yol is not None and pdf_yol is None:
        raise KontrolHatasi(
            "Doldurulan şablon, geoteknik rapor PDF'si ile birlikte yazılır.",
            "Hazır Excel dosyasını Excel veri dosyası olarak seçin.",
        )

    if klasor is None:
        kaynak = pdf_yol if pdf_yol is not None else excel_yol
        assert kaynak is not None
        klasor = kaynak.parent
    elif klasor.exists() and not klasor.is_dir():
        raise KontrolHatasi("Çıktı klasörü bir dosya. Klasör seçin.", str(klasor))
    else:
        klasor.mkdir(parents=True, exist_ok=True)

    html, excel_rapor, pdf_rapor = rapor_yollari(
        klasor,
        excel_yol if pdf_yol is None else None,
    )
    if sablon_yol is not None:
        if sablon_yol.exists() and sablon_yol.is_dir():
            raise KontrolHatasi("Doldurulan şablon bir klasör. Dosya adı seçin.", str(sablon_yol))
        try:
            sablon_hedef = sablon_yol.resolve()
        except OSError:
            sablon_hedef = sablon_yol
        rapor_hedefleri = set()
        for rapor in (html, excel_rapor, pdf_rapor):
            try:
                rapor_hedefleri.add(rapor.resolve())
            except OSError:
                rapor_hedefleri.add(rapor)
        if sablon_hedef in rapor_hedefleri:
            raise KontrolHatasi(
                "Doldurulan şablon, kontrol raporundan ayrı bir dosya olmalı.",
                "Örneğin doldurulmus.xlsx adını kullanın.",
            )

    adimlar: list[str] = []
    if pdf_yol is not None:
        _adim(adimlar, ilerleme, f"Geoteknik rapor okunuyor: {pdf_yol.name}")
        try:
            veri = oku_geoteknik(pdf_yol, ocr=ocr)
        except Exception as exc:
            raise KontrolHatasi(
                "Geoteknik rapor okunamadı. PDF dosyasını kontrol edin.",
                f"{type(exc).__name__}: {exc}",
            ) from exc
        if sablon_yol is not None:
            _adim(adimlar, ilerleme, f"Doldurulan şablon yazılıyor: {sablon_yol}")
            try:
                sablon_yaz(sablon_yol, veri)
            except OSError as exc:
                raise KontrolHatasi("Doldurulan şablon yazılamadı.", str(exc)) from exc
    else:
        assert excel_yol is not None
        _adim(adimlar, ilerleme, f"Excel veri dosyası okunuyor: {excel_yol.name}")
        try:
            veri = oku(excel_yol)
        except (OSError, ValueError, KeyError, zipfile.BadZipFile) as exc:
            raise KontrolHatasi(
                "Excel dosyası okunamadı. Dosya .xlsx olmalı ve programda açık olmamalı.",
                str(exc),
            ) from exc

    proje = veri.get("proje") or {}
    proje_adi = proje.get("proje_adi")
    if proje_adi:
        _adim(adimlar, ilerleme, f"Proje: {proje_adi}")

    _adim(adimlar, ilerleme, "Hesaplar kontrol ediliyor…")
    try:
        kalemler = kontrol_et(veri)
    except (ValueError, KeyError, ZeroDivisionError) as exc:
        raise KontrolHatasi("Hesap kontrolü tamamlanamadı.", str(exc)) from exc
    if not kalemler:
        raise KontrolHatasi(
            "Kontrol edilecek dolu bir hesap satırı bulunamadı. Şablonu doldurun."
        )

    agac = None
    try:
        from geokontrol.bolum import rapor_basliklari

        _adim(adimlar, ilerleme, "Rapor başlıklarına göre düzenleniyor…")
        agac, kalemler = rapor_basliklari(veri, pdf_yol, kalemler)
    except Exception as exc:
        _adim(adimlar, ilerleme, f"Başlık ağacı kurulamadı, modül sırası kullanılacak: {exc}")
        agac = None

    try:
        _adim(adimlar, ilerleme, f"HTML rapor yazılıyor: {html}")
        html_yaz(html, kalemler, proje, agac=agac)
        _adim(adimlar, ilerleme, f"Excel rapor yazılıyor: {excel_rapor}")
        excel_yaz(excel_rapor, kalemler)
        _adim(adimlar, ilerleme, f"PDF rapor yazılıyor: {pdf_rapor}")
        pdf_yaz(pdf_rapor, kalemler, proje)
    except PermissionError as exc:
        raise KontrolHatasi(
            "Rapor yazılamadı. Aynı adlı dosya açıksa kapatıp yeniden deneyin.",
            str(exc),
        ) from exc
    except OSError as exc:
        raise KontrolHatasi("Rapor yazılamadı.", str(exc)) from exc

    say = ozet(kalemler)
    for durum in DURUM_SIRASI:
        say.setdefault(durum, 0)
    _adim(
        adimlar,
        ilerleme,
        "Bitti. " + " · ".join(f"{durum}: {say.get(durum, 0)}" for durum in DURUM_SIRASI),
    )
    return KontrolCiktisi(
        html=html,
        excel=excel_rapor,
        pdf=pdf_rapor,
        klasor=klasor,
        ozet=say,
        sablon=sablon_yol if pdf_yol is not None else None,
        kod=2 if say.get(DURUM_KALDI, 0) else 0,
        adimlar=list(adimlar),
        agac=agac,
        kalemler=list(kalemler),
        pdf_kaynak=pdf_yol,
    )
