"""Excel özeti. Sayılar sayı kalır; şüpheli olanın yanında '?' işareti vardır.

Aktarım sayfası düz listedir; ZeminProfil3D gibi başka programa devir için.
"""

from __future__ import annotations

from pathlib import Path

from openpyxl import Workbook
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
from openpyxl.utils import get_column_letter

from verisonuc.katalog import BIRIM, DENEYLER, ETIKET
from verisonuc.degerlendir import istatistik, sayim_satirlari
from verisonuc.modeller import Rapor

_BASLIK = PatternFill("solid", fgColor="1F4E79")
_BASLIK_YAZI = Font(color="FFFFFF", bold=True, name="Calibri")
_SUPHE = PatternFill("solid", fgColor="FDE68A")
_INCE = Border(
    left=Side(style="thin", color="D0D7DE"),
    right=Side(style="thin", color="D0D7DE"),
    top=Side(style="thin", color="D0D7DE"),
    bottom=Side(style="thin", color="D0D7DE"),
)
_ORTAK = ["Sondaj", "Derinlik (m)", "Derinlik bitiş (m)", "Numune", "Sayfa", "Kaynak"]
# ZeminProfil3D sayfa ve sütun adlarını katlayarak okur.
_EXCEL_ETIKET = {
    "koord_y": "Y (m)",
    "koord_x": "X (m)",
    "kot": "Kot (m)",
    "yass": "YASS (m)",
    "tanim": "Zemin tanımı",
    "uscs": "USCS",
    "n": "N",
}


def _baslik_yaz(ws, kolonlar: list[str]) -> None:
    for i, ad in enumerate(kolonlar, start=1):
        hucre = ws.cell(1, i, ad)
        hucre.fill = _BASLIK
        hucre.font = _BASLIK_YAZI
        hucre.alignment = Alignment(wrap_text=True, vertical="center")
    ws.auto_filter.ref = f"A1:{get_column_letter(len(kolonlar))}1"
    ws.freeze_panes = "A2"
    ws.row_dimensions[1].height = 30
    for i, ad in enumerate(kolonlar, start=1):
        ws.column_dimensions[get_column_letter(i)].width = min(36, max(12, len(ad) + 2))


def _sayi_yaz(hucre, deger):
    if isinstance(deger, float):
        hucre.value = round(deger, 6)
        hucre.number_format = "0.00"
    elif isinstance(deger, int):
        hucre.value = deger
    else:
        hucre.value = deger
    hucre.border = _INCE
    hucre.alignment = Alignment(vertical="center")


def _deney_sayfasi(wb: Workbook, rapor: Rapor, kod: str, ad: str) -> None:
    ws = wb.create_sheet(ad[:31])
    alanlar = []
    for k in rapor.kayitlar:
        if k.deney != kod:
            continue
        for a in k.degerler:
            if a not in alanlar:
                alanlar.append(a)
    kolonlar = (
        ["Sondaj", "Üst (m)", "Alt (m)", "Numune", "Sayfa", "Kaynak"]
        if kod == "zemin" else _ORTAK[:]
    )
    for a in alanlar:
        kolonlar.append(_EXCEL_ETIKET.get(a, ETIKET.get(a, a)))
        kolonlar.append("Birim")
        kolonlar.append("İşaret")
        kolonlar.append("Not")
    if not alanlar:
        kolonlar = _ORTAK + ["Durum"]
    _baslik_yaz(ws, kolonlar)
    satir = 2
    grup = [k for k in rapor.kayitlar if k.deney == kod]
    if not grup:
        ws.cell(2, 1, "Bu deney türüne ait satır okunmadı.")
        return
    for k in grup:
        degerler = [
            k.sondaj or "",
            k.derinlik_m,
            k.derinlik_bit_m,
            k.numune or "",
            k.sayfa,
            "okuyucu" if k.kaynak == "ocr" else "metin",
        ]
        supheli_satir = k.supheli
        for a in alanlar:
            d = k.degerler.get(a)
            if d is None:
                degerler.extend(["", "", "", ""])
            else:
                degerler.extend([d.deger, d.birim or BIRIM.get(a, ""), d.isaret, d.neden])
        for col, v in enumerate(degerler, start=1):
            hucre = ws.cell(satir, col)
            _sayi_yaz(hucre, v if v is not None else "")
            if supheli_satir:
                hucre.fill = _SUPHE
        satir += 1


def _rapor_ozeti_sayfa(wb: Workbook, rapor: Rapor) -> None:
    from verisonuc.rapor_ozeti import rapor_ozeti
    ozet = rapor_ozeti(rapor)
    ws = wb.create_sheet("Rapor Özeti", 0)
    ws["A1"] = "VeriSonuç rapor özeti"
    ws["A1"].font = Font(bold=True, size=16, color="1F4E79")
    satir = 3
    for etiket, deger in (
        ("Proje", ozet.proje), ("Firma", ozet.firma), ("Tarih", ozet.tarih),
        ("Sondaj sayısı", ozet.sondaj_sayisi),
        ("Toplam sondaj boyu (m)", ozet.toplam_metre if ozet.toplam_metre is not None else ""),
        ("YASS", ozet.yass),
    ):
        ws.cell(satir, 1, etiket)
        _sayi_yaz(ws.cell(satir, 2), deger if deger is not None else "")
        satir += 1
    satir += 1
    for cumle, sayfa in ozet.cumleler:
        satir += 1
        ws.cell(satir, 1, cumle)
        ws.cell(satir, 7, ", ".join(str(s) for s in sayfa))
    satir += 2
    baslik = ["Grup", "Deney", "Sayı", "Sondajlar", "Derinlik", "Sonuç (min–ortanca–maks)", "?", "Sayfalar", "Durum"]
    for i, ad in enumerate(baslik, start=1):
        h = ws.cell(satir, i, ad)
        h.fill = _BASLIK
        h.font = _BASLIK_YAZI
    for s in ozet.satirlar:
        satir += 1
        durum = "yok" if s.sayi == 0 else ""
        for col, v in enumerate([
            s.grup, s.ad, s.sayi if s.sayi else "yok", s.sondajlar, s.derinlik,
            s.aralik, s.supheli, ", ".join(str(p) for p in s.sayfalar), durum,
        ], start=1):
            hucre = ws.cell(satir, col)
            _sayi_yaz(hucre, v)
            if durum == "yok":
                hucre.fill = PatternFill("solid", fgColor="F3F4F6")


def _ozet(wb: Workbook, rapor: Rapor) -> None:
    ws = wb.create_sheet("Özet")
    ws.column_dimensions["A"].width = 36
    ws.column_dimensions["B"].width = 18
    ws.column_dimensions["C"].width = 16
    ws.column_dimensions["D"].width = 16
    ws.column_dimensions["E"].width = 16
    ws.column_dimensions["F"].width = 18
    ws["A1"] = "VeriSonuç değerlendirme"
    ws["A1"].font = Font(bold=True, size=14, color="1F4E79")
    satir = 3
    for not_ in rapor.notlar:
        ws.cell(satir, 1, not_)
        ws.merge_cells(start_row=satir, start_column=1, end_row=satir, end_column=6)
        ws.cell(satir, 1).alignment = Alignment(wrap_text=True, vertical="top")
        ws.row_dimensions[satir].height = 36
        satir += 1
    satir += 1
    for i, ad in enumerate(["Deney", "Kayıt", "Sondaj", "Şüpheli kayıt"], start=1):
        h = ws.cell(satir, i, ad)
        h.fill = _BASLIK
        h.font = _BASLIK_YAZI
    for kod, ad, n, ns, sup in sayim_satirlari(rapor):
        satir += 1
        for col, v in enumerate([ad, n, ns, sup], start=1):
            _sayi_yaz(ws.cell(satir, col), v)
    satir += 2
    for i, ad in enumerate(["Parametre", "Sondaj", "n", "Min", "Maks", "Ortalama", "Birim"], start=1):
        h = ws.cell(satir, i, ad)
        h.fill = _BASLIK
        h.font = _BASLIK_YAZI
    for s in istatistik(rapor):
        if s["sondaj"] != "tümü":
            continue
        satir += 1
        for col, v in enumerate(
            [s["etiket"], "tümü", s["n"], s["min"], s["max"], s["ort"], s["birim"]], start=1,
        ):
            _sayi_yaz(ws.cell(satir, col), v)
    satir += 2
    ws.cell(satir, 1, "Derinliğe göre (grafik derinliği, aralık varsa ortası)")
    ws.cell(satir, 1).font = Font(bold=True)
    satir += 1
    for i, ad in enumerate(["Aralık", "Parametre", "n", "Min", "Maks", "Ortalama"], start=1):
        h = ws.cell(satir, i, ad)
        h.fill = _BASLIK
        h.font = _BASLIK_YAZI
    kova: dict[tuple, list[float]] = {}
    for k in rapor.kayitlar:
        z = k.grafik_derinlik()
        if z is None:
            continue
        if z < 2:
            aralik = "0–2 m"
        elif z < 5:
            aralik = "2–5 m"
        elif z < 10:
            aralik = "5–10 m"
        elif z < 20:
            aralik = "10–20 m"
        else:
            aralik = "20 m ve altı"
        for alan, d in k.degerler.items():
            if isinstance(d.deger, str) or d.deger is None:
                continue
            if alan not in {"n", "n60", "w", "ll", "pl", "pi", "qu", "cu"}:
                continue
            kova.setdefault((aralik, ETIKET.get(alan, alan)), []).append(float(d.deger))
    for (aralik, etiket), degerler in kova.items():
        satir += 1
        n = len(degerler)
        for col, v in enumerate(
            [aralik, etiket, n, min(degerler), max(degerler), sum(degerler) / n], start=1,
        ):
            _sayi_yaz(ws.cell(satir, col), v)


def _aktarim(wb: Workbook, rapor: Rapor) -> None:
    ws = wb.create_sheet("Aktarım")
    kolonlar = [
        "Deney", "Deney adi", "Sondaj", "Derinlik_m", "Derinlik_bit_m", "Numune",
        "Parametre", "Parametre adi", "Deger", "Birim", "Sayfa", "Guven", "Supheli", "Not",
    ]
    _baslik_yaz(ws, kolonlar)
    satir = 2
    for k in rapor.kayitlar:
        for alan, d in k.degerler.items():
            degerler = [
                k.deney, k.deney_adi, k.sondaj or "", k.derinlik_m, k.derinlik_bit_m,
                k.numune or "", alan, ETIKET.get(alan, alan), d.deger, d.birim,
                d.sayfa, round(d.guven, 1), "evet" if d.isaret else "hayır", d.neden,
            ]
            for col, v in enumerate(degerler, start=1):
                hucre = ws.cell(satir, col)
                _sayi_yaz(hucre, "" if v is None else v)
                if d.isaret:
                    hucre.fill = _SUPHE
            satir += 1
    ws.auto_filter.ref = f"A1:N{max(2, satir - 1)}"


def _kontrol(wb: Workbook, rapor: Rapor) -> None:
    ws = wb.create_sheet("Kontrol Edilmeli")
    kolonlar = ["Sayfa", "Deney", "Sondaj", "Derinlik", "Parametre", "Değer", "Birim", "Güven", "Neden"]
    _baslik_yaz(ws, kolonlar)
    satir = 2
    for k, d in rapor.supheli_degerler():
        for col, v in enumerate([
            d.sayfa, k.deney_adi, k.sondaj or "", k.derinlik_yazi(),
            d.etiket, d.deger, d.birim, round(d.guven, 1), d.neden,
        ], start=1):
            hucre = ws.cell(satir, col)
            _sayi_yaz(hucre, "" if v is None else v)
            hucre.fill = _SUPHE
        satir += 1
    if satir == 2:
        ws.cell(2, 1, "Şüpheli değer yok.")


def _sayfalar(wb: Workbook, rapor: Rapor) -> None:
    ws = wb.create_sheet("Sayfalar")
    _baslik_yaz(ws, ["Sayfa", "Sınıf", "Kaynak", "Okuyucu", "Döndürme (°)", "Karakter"])
    for i, s in enumerate(rapor.sayfalar, start=2):
        for col, v in enumerate([s.no, s.sinif_adi, s.kaynak, s.motor, s.aci, len(s.metin or "")], start=1):
            _sayi_yaz(ws.cell(i, col), v)


def _taninmayan(wb: Workbook, rapor: Rapor) -> None:
    ws = wb.create_sheet("Tanınmayan")
    _baslik_yaz(ws, ["Sayfa", "Başlık", "Önizleme"])
    if not rapor.taninmayan:
        ws.cell(2, 1, "Tanınmayan tablo yok.")
        return
    for i, t in enumerate(rapor.taninmayan, start=2):
        _sayi_yaz(ws.cell(i, 1), t.sayfa)
        _sayi_yaz(ws.cell(i, 2), t.baslik)
        _sayi_yaz(ws.cell(i, 3), t.onizleme)


def _kaynak(wb: Workbook, rapor: Rapor) -> None:
    ws = wb.create_sheet("Kaynak")
    _baslik_yaz(ws, ["Deney", "Sondaj", "Derinlik", "Parametre", "Değer", "Birim", "Sayfa", "Ham", "Not"])
    satir = 2
    for k in rapor.kayitlar:
        for _a, d in k.degerler.items():
            for col, v in enumerate([
                k.deney_adi, k.sondaj or "", k.derinlik_yazi(), d.etiket,
                d.deger, d.birim, d.sayfa, d.ham, d.neden,
            ], start=1):
                _sayi_yaz(ws.cell(satir, col), "" if v is None else v)
            satir += 1


def excel_yaz(yol: str | Path, rapor: Rapor) -> Path:
    yol = Path(yol)
    wb = Workbook()
    varsayilan = wb.active
    wb.remove(varsayilan)
    _rapor_ozeti_sayfa(wb, rapor)
    _ozet(wb, rapor)
    for kod, _ad, sayfa_ad in DENEYLER:
        _deney_sayfasi(wb, rapor, kod, sayfa_ad)
    _taninmayan(wb, rapor)
    _kontrol(wb, rapor)
    _kaynak(wb, rapor)
    _sayfalar(wb, rapor)
    _aktarim(wb, rapor)
    from verisonuc.topla import sondaj_ozeti, tum_sonuclar
    for ad, uret in (("Tüm Sonuçlar", tum_sonuclar), ("Sondaj özeti", sondaj_ozeti)):
        baslik, satirlar = uret(rapor)
        ws = wb.create_sheet(ad[:31])
        _baslik_yaz(ws, baslik)
        for r, satir in enumerate(satirlar, start=2):
            sup = satir and str(satir[-1]).lower() == "evet"
            for c, deger in enumerate(satir, start=1):
                hucre = ws.cell(r, c)
                _sayi_yaz(hucre, "" if deger is None else deger)
                if sup:
                    hucre.fill = _SUPHE
    wb.save(yol)
    return yol
