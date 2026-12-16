"""VeriSonuç Excel çıktısını ve ZeminProfil3D şablonunu sözleşmeye çevirir.

Sayfa ve sütun adları katı değildir. Başlıklar Türkçe karakter ve
parantez içi birimden arındırılarak eşlenir. Tanınmayan bir sayfada
sondaj ve derinlik sütunu varsa satırlar deney kabul edilir.

VeriSonuç'un beklenen düzeni (henüz depoya girmemişse de bu adaptör
bunu okur): Özet, sondaj/tabaka sayfaları, deney türü başına bir sayfa,
Jeofizik ve Kaynak. Kaynak sayfası atlanır; deney satırındaki sayfa
sütunu deney kaydında tutulur.
"""

from __future__ import annotations

from openpyxl.workbook.workbook import Workbook

from zeminprofil3d.metin import katla, sayi
from zeminprofil3d.schema import (
    Deney,
    JeofizikHat,
    JeofizikNokta,
    JeofizikSeviye,
    Saha,
    Sondaj,
    Tabaka,
    VeriHatasi,
)

# Katlanmış başlık → sözleşme alanı. İlk eşleşme kazanır.
_ALAN: dict[str, list[str]] = {
    "no": ["sondajno", "sondaj", "kuyu", "kuyuno", "bh", "logno", "sk"],
    "y_dogu": ["ydogum", "ydogu", "dogu", "easting", "saga", "ym", "y"],
    "x_kuzey": ["xkuzeym", "xkuzey", "kuzey", "northing", "yukari", "xm", "x"],
    "enlem": ["enlem", "lat", "latitude"],
    "boylam": ["boylam", "lon", "lng", "longitude"],
    "kot": ["kotm", "kot", "rakimm", "rakim", "elevasyon", "zeminkotu", "zeminkotum"],
    "derinlik": ["derinlikm", "derinlik", "depth", "sonderinlikm"],
    "yass": ["yassm", "yass", "yeraltisuyu", "yeraltisuyum", "sukotum", "sukotu", "gwt"],
    "ust": ["ustm", "ust", "ustderinlikm", "baslangicm", "fromm"],
    "alt": ["altm", "alt", "altderinlikm", "bitism", "tom"],
    "tanim": ["tanim", "zemintanimi", "litoloji", "zemin", "aciklama"],
    "sinif": ["sinifuscs", "sinif", "uscs", "zeminsinifi", "sinifi"],
    "birim": ["birim", "unite", "formasyon", "tabakaadi"],
    "renk": ["renk", "color"],
    "tur": ["tur", "deneyturu", "deney", "test", "tip"],
    "numune": ["numuneno", "numune", "ornekno", "ornek"],
    "sayfa": ["sayfa", "kaynaksayfa", "raporsayfa", "sf"],
    "not": ["not", "notlar"],
    "sistem": ["koordinatsistemi", "sistem", "datum", "projeksiyon"],
    "dilim": ["dilim", "dilimmeridyen", "dom", "merkezmeridyen", "meridyen"],
    "cap": ["capmm", "cap", "capi", "delgicapmm"],
    "hat": ["hat", "hatno", "hatadi", "profil", "profilno"],
    "sira": ["sira", "istasyonno", "noktano"],
    "yontem": ["yontem", "olcuyontemi", "jeofizikyontem"],
    "istasyon": ["istasyonm", "istasyon", "mesafem", "mesafe", "km"],
    "vs": ["vsms", "vs", "kaymadalgasi", "kaymahizi"],
    "vp": ["vpms", "vp", "basinchizi"],
    "ozdirenc": ["ozdirencohmm", "ozdirencohm", "ozdirenc", "rezistivite", "rho"],
}

_TERS: dict[str, str] = {}
for _alan, _adlar in _ALAN.items():
    for _ad in _adlar:
        _TERS.setdefault(_ad, _alan)

_PROJE = {
    "projeadi": "proje_adi",
    "proje": "proje_adi",
    "il": "il",
    "ilce": "ilce",
    "mahalle": "mahalle",
    "pafta": "pafta",
    "ada": "ada",
    "parsel": "parsel",
    "koordinatsistemi": "koordinat_sistemi",
    "sistem": "koordinat_sistemi",
    "dilim": "dilim",
    "dilimmeridyen": "dilim",
    "not": "not_",
    "aciklama": "not_",
}

_NUMUNE_TUR = {
    "ud": "UD",
    "orselenmemis": "UD",
    "orselenmemisnumune": "UD",
    "spt": "SPT_NUMUNE",
    "sptnumune": "SPT_NUMUNE",
    "sptnumunesi": "SPT_NUMUNE",
    "karot": "KAROT",
    "core": "KAROT",
}

_FAYDALI = {"no", "derinlik", "hat", "ust", "tanim", "vs", "y_dogu", "ozdirenc"}


def sablon_mu(wb: Workbook) -> bool:
    proje = None
    for ad in wb.sheetnames:
        if katla(ad) == "proje":
            proje = wb[ad]
            break
    if proje is None:
        return False
    for row in proje.iter_rows(max_row=20, values_only=True):
        if not row or len(row) < 3:
            continue
        if katla(row[0]) == "program" and katla(row[2]) == "zeminprofil3d":
            return True
    return False


def workbook_oku(wb: Workbook) -> Saha:
    saha = Saha()
    sondajlar: dict[str, Sondaj] = {}
    hatlar: dict[str, JeofizikHat] = {}
    for ws in wb.worksheets:
        tur = sayfa_turu(ws.title)
        if tur == "atla":
            continue
        baslik, satir_no, kayitlar = _tablolari_oku(ws)
        if kayitlar:
            _satirlari_isle(saha, ws.title, tur, satir_no, kayitlar, sondajlar, hatlar)
        elif tur in {"ozet", "proje", "bilinmeyen"}:
            _proje_satirlari(ws, saha)
    saha.sondajlar = list(sondajlar.values())
    saha.jeofizik = [h for h in hatlar.values() if h.noktalar or h.seviyeler or h.etiketler]
    from zeminprofil3d.olcu import olculeri_denetle

    olculeri_denetle(saha)
    if not saha.sondajlar:
        raise VeriHatasi(
            "Dosyada sondaj satırı yok.\n\n"
            "VeriSonuç Excel dosyasını veya doldurulmuş ZeminProfil3D şablonunu seçin. "
            "Sondaj numarası bir sütunda olmalıdır."
        )
    return saha


def sayfa_turu(ad: str) -> str:
    n = katla(ad)
    if n in {"kaynak", "kaynaklar", "source", "aciklama", "readme", "notlar"}:
        return "atla"
    if "presiyo" in n or "pressiyo" in n:
        return "PRESYOMETRE"
    if "vane" in n or "kanat" in n:
        return "VANE"
    if "atterberg" in n or "kivam" in n:
        return "ATTERBERG"
    if "sumuhteva" in n or n in {"su", "nem", "dogalsu"}:
        return "SU_MUHTEVASI"
    if "elek" in n or "granulometri" in n or "daneboyu" in n:
        return "ELEK"
    if "serbest" in n:
        return "SERBEST_BASINC"
    if "uceksen" in n or "triax" in n:
        return "UC_EKSENLI"
    if n in {"uu", "cu", "cd"}:
        return n.upper()
    if "kesme" in n or "makas" in n:
        return "KESME_KUTUSU"
    if "konsolid" in n or "odometre" in n:
        return "KONSOLIDASYON"
    if "noktayuk" in n or "is50" in n:
        return "NOKTA_YUKLEME"
    if "ucs" in n or "tekeksen" in n:
        return "KAYA_UCS"
    if "rqd" in n or n == "tcr" or "karotverim" in n:
        return "RQD"
    if "perme" in n or "gecirim" in n:
        return "PERMEABILITE"
    if "numune" in n or n in {"ornek", "ornekler"}:
        return "NUMUNE"
    if "spt" in n:
        return "SPT"
    if any(k in n for k in ("masw", "remi", "sismik", "kirilma", "elektrik", "ozdirenc", "rezistiv", "jeofizik")):
        return "jeofizik"
    if n in {"tabaka", "tabakalar", "litoloji", "log", "zemin", "katman", "katmanlar"}:
        return "tabaka"
    if n in {"sondaj", "sondajlar", "kuyu", "kuyular", "kuyulogu"}:
        return "sondaj"
    if n in {"proje", "ozet", "kapak", "genel", "bilgi"}:
        return "ozet"
    return "bilinmeyen"


def _tablolari_oku(ws):
    en_iyi = None
    en_skor = 0
    en_satir = 1
    for i, row in enumerate(ws.iter_rows(max_row=8, values_only=True), start=1):
        if not row:
            continue
        alanlar = []
        for hucre in row:
            if hucre is None or str(hucre).strip() == "":
                continue
            alan = _TERS.get(katla(hucre))
            if alan:
                alanlar.append(alan)
        skor = len(set(alanlar))
        if skor >= 2 and any(a in alanlar for a in _FAYDALI) and skor > en_skor:
            en_skor = skor
            en_iyi = list(row)
            en_satir = i
    if en_iyi is None:
        return None, 1, []
    kayitlar = []
    for row in ws.iter_rows(min_row=en_satir + 1, values_only=True):
        if not row or all(h is None or str(h).strip() == "" for h in row):
            continue
        alan, ek = {}, {}
        for baslik, deger in zip(en_iyi, row):
            if baslik is None or deger is None or str(deger).strip() == "":
                continue
            anahtar = _TERS.get(katla(baslik))
            if anahtar and anahtar not in alan:
                alan[anahtar] = deger
            elif not anahtar:
                ek[str(baslik).strip()] = deger
        if alan or ek:
            kayitlar.append((alan, ek))
    return en_iyi, en_satir, kayitlar


def _satirlari_isle(saha, sayfa, tur, baslik_satiri, kayitlar, sondajlar, hatlar):
    if tur == "bilinmeyen":
        ornek_alan = kayitlar[0][0]
        if "no" in ornek_alan and ("derinlik" in ornek_alan or "ust" in ornek_alan):
            tur = "DIGER"
        elif "no" in ornek_alan and ("y_dogu" in ornek_alan or "kot" in ornek_alan):
            tur = "sondaj"
        elif "hat" in ornek_alan or "vs" in ornek_alan:
            tur = "jeofizik"
        else:
            return
    if tur in {"sondaj", "ozet"}:
        for alan, _ek in kayitlar:
            no = _no(alan)
            if not no:
                continue
            _sondaj_doldur(_sondaj(sondajlar, no), alan)
        if tur == "sondaj" or not saha.sondaj_sayfasi:
            saha.sondaj_sayfasi = sayfa
            saha.sondaj_baslik_satiri = baslik_satiri
        return
    if tur == "tabaka":
        for alan, _ek in kayitlar:
            no = _no(alan)
            ust, alt = sayi(alan.get("ust")), sayi(alan.get("alt"))
            if not no or ust is None or alt is None:
                continue
            saha.tabakalar.append(
                Tabaka(
                    sondaj=no,
                    ust_m=ust,
                    alt_m=alt,
                    tanim=_yazi(alan.get("tanim")),
                    sinif=_yazi(alan.get("sinif")),
                    birim=_yazi(alan.get("birim")),
                    renk=_yazi(alan.get("renk")),
                )
            )
            _sondaj_doldur(_sondaj(sondajlar, no), alan)
        return
    if tur == "jeofizik":
        yontem = _yontem_sayfadan(sayfa)
        for alan, _ek in kayitlar:
            hat_adi = _yazi(alan.get("hat")) or sayfa
            hat = hatlar.get(hat_adi)
            if hat is None:
                hat = JeofizikHat(ad=hat_adi, yontem=_yazi(alan.get("yontem")) or yontem)
                hatlar[hat_adi] = hat
            elif not hat.yontem:
                hat.yontem = _yazi(alan.get("yontem")) or yontem
            if _seviye_satiri(alan):
                ust = sayi(alan.get("ust"))
                alt = sayi(alan.get("alt"))
                der = sayi(alan.get("derinlik"))
                if ust is None and der is not None:
                    ust = der
                if alt is None and ust is not None:
                    alt = ust
                if ust is None or alt is None:
                    continue
                if alt < ust:
                    ust, alt = alt, ust
                hat.seviyeler.append(
                    JeofizikSeviye(
                        hat=hat_adi,
                        ust_m=ust,
                        alt_m=alt,
                        istasyon_m=sayi(alan.get("istasyon")),
                        vs_m_s=sayi(alan.get("vs")),
                        vp_m_s=sayi(alan.get("vp")),
                        ozdirenc_ohm_m=sayi(alan.get("ozdirenc")),
                    )
                )
            if _nokta_satiri(alan):
                hat.noktalar.append(
                    JeofizikNokta(
                        hat=hat_adi,
                        sira=int(sayi(alan.get("sira")) or (len(hat.noktalar) + 1)),
                        y_dogu=sayi(alan.get("y_dogu")),
                        x_kuzey=sayi(alan.get("x_kuzey")),
                        enlem=sayi(alan.get("enlem")),
                        boylam=sayi(alan.get("boylam")),
                        kot_m=sayi(alan.get("kot")),
                    )
                )
        return
    deney_turu = _deney_turu(tur, sayfa)
    for alan, ek in kayitlar:
        no = _no(alan)
        if not no:
            continue
        tur_satir = deney_turu
        if tur in {"NUMUNE", "DIGER", "UC_EKSENLI", "UU", "CU", "CD"}:
            tur_satir = _tur_hucresi(tur, alan.get("tur"), sayfa)
        der = sayi(alan.get("derinlik"))
        ust, alt = sayi(alan.get("ust")), sayi(alan.get("alt"))
        if der is None and ust is None and alt is None:
            continue
        parametre = {}
        for baslik, ham in ek.items():
            n = sayi(ham)
            parametre[baslik] = n if n is not None else str(ham).strip()
        kaynak = _yazi(alan.get("sayfa"))
        if kaynak and kaynak != sayfa:
            kaynak = f"{sayfa} · s. {kaynak}"
        else:
            kaynak = kaynak or sayfa
        saha.deneyler.append(
            Deney(
                sondaj=no,
                tur=tur_satir,
                derinlik_m=der,
                ust_m=ust,
                alt_m=alt,
                parametreler=parametre,
                sayfa=kaynak,
                numune=_yazi(alan.get("numune")),
            )
        )
        _sondaj_doldur(_sondaj(sondajlar, no), alan)


def _deney_turu(tur: str, sayfa: str) -> str:
    if tur in {"DIGER", "NUMUNE", "UC_EKSENLI"}:
        return sayfa.strip() or tur
    return tur


def _tur_hucresi(sayfa_turu: str, hucre, sayfa: str) -> str:
    n = katla(hucre)
    if sayfa_turu == "NUMUNE":
        return _NUMUNE_TUR.get(n, "UD" if not n else n.upper())
    if sayfa_turu == "UC_EKSENLI" or sayfa_turu in {"UU", "CU", "CD"}:
        if n in {"uu", "cu", "cd"}:
            return n.upper()
        if sayfa_turu in {"UU", "CU", "CD"}:
            return sayfa_turu
        return "UC_EKSENLI"
    if sayfa_turu == "DIGER":
        return _yazi(hucre) or sayfa.strip()
    return sayfa_turu


def _seviye_satiri(alan: dict) -> bool:
    return any(k in alan for k in ("vs", "vp", "ozdirenc", "ust", "derinlik"))


def _nokta_satiri(alan: dict) -> bool:
    return any(k in alan for k in ("y_dogu", "x_kuzey", "enlem", "boylam"))


def _yontem_sayfadan(ad: str) -> str:
    n = katla(ad)
    if "masw" in n:
        return "MASW"
    if "remi" in n:
        return "ReMi"
    if "elektrik" in n or "ozdirenc" in n or "rezistiv" in n:
        return "Elektrik"
    if "sismik" in n or "kirilma" in n:
        return "Sismik kırılma"
    return "Jeofizik"


def _proje_satirlari(ws, saha: Saha) -> None:
    for row in ws.iter_rows(max_row=40, values_only=True):
        if not row or row[0] is None:
            continue
        anahtar = _PROJE.get(katla(row[0]))
        if not anahtar:
            continue
        deger = row[2] if len(row) > 2 and row[2] not in (None, "") else row[1]
        if deger in (None, ""):
            continue
        if anahtar == "dilim":
            saha.dilim = sayi(deger)
        elif not getattr(saha, anahtar):
            setattr(saha, anahtar, str(deger).strip())


def _sondaj(havuz: dict[str, Sondaj], no: str) -> Sondaj:
    if no not in havuz:
        havuz[no] = Sondaj(no=no)
    return havuz[no]


def _sondaj_doldur(s: Sondaj, alan: dict) -> None:
    sayisal = {
        "y_dogu": "y_dogu",
        "x_kuzey": "x_kuzey",
        "enlem": "enlem",
        "boylam": "boylam",
        "kot": "kot_m",
        "derinlik": "derinlik_m",
        "yass": "yass_m",
        "dilim": "dilim",
        "cap": "cap_mm",
    }
    for kaynak, hedef in sayisal.items():
        if getattr(s, hedef) is not None or kaynak not in alan:
            continue
        deger = sayi(alan.get(kaynak))
        if deger is not None:
            setattr(s, hedef, deger)
    if not s.koordinat_sistemi and alan.get("sistem"):
        s.koordinat_sistemi = _yazi(alan.get("sistem"))
    if not s.not_ and alan.get("not"):
        s.not_ = _yazi(alan.get("not"))


def _no(alan: dict) -> str:
    return _yazi(alan.get("no"))


def _yazi(deger) -> str:
    if deger is None:
        return ""
    return str(deger).strip()


_KOORDINAT_ALAN = (
    ("y_dogu", "Y (Doğu, m)"),
    ("x_kuzey", "X (Kuzey, m)"),
    ("enlem", "Enlem"),
    ("boylam", "Boylam"),
    ("kot", "Kot (m)"),
    ("yass", "YASS (m)"),
    ("sistem", "Koordinat Sistemi"),
    ("dilim", "Dilim"),
)


def koordinatlari_kaydet(yol, saha: Saha) -> None:
    """Açık dosyadaki sondaj koordinatlarını yerinde günceller. Diğer sayfalara dokunmaz."""
    from pathlib import Path

    from openpyxl import load_workbook

    yol = Path(yol)
    try:
        wb = load_workbook(yol)
    except PermissionError as exc:
        raise VeriHatasi("Dosya yazılamadı. Excel'de açıksa kapatıp yeniden deneyin.") from exc
    ws = _sondaj_sayfasini_bul(wb, saha.sondaj_sayfasi)
    if ws is None:
        raise VeriHatasi("Koordinat yazılacak sondaj sayfası bulunamadı.")
    baslik_satiri, kolon = _kolon_haritasi(ws)
    if "no" not in kolon:
        raise VeriHatasi("Sondaj numarası sütunu bulunamadı.")
    for alan, baslik in _KOORDINAT_ALAN:
        if alan not in kolon:
            yeni = ws.cell(baslik_satiri, ws.max_column + 1, baslik)
            kolon[alan] = yeni.column
    satir_no = {}
    for r in range(baslik_satiri + 1, ws.max_row + 1):
        no = _yazi(ws.cell(r, kolon["no"]).value)
        if no:
            satir_no[no] = r
    for s in saha.sondajlar:
        r = satir_no.get(s.no)
        if r is None:
            r = ws.max_row + 1
            ws.cell(r, kolon["no"], s.no)
        y_deger, x_deger = s.y_dogu, s.x_kuzey
        if getattr(saha, "eksen", "") == "y_kuzey":
            y_deger, x_deger = s.x_kuzey, s.y_dogu
        degerler = {
            "y_dogu": y_deger,
            "x_kuzey": x_deger,
            "enlem": s.enlem,
            "boylam": s.boylam,
            "kot": s.kot_m,
            "yass": s.yass_m,
            "sistem": s.koordinat_sistemi,
            "dilim": s.dilim,
        }
        for alan, deger in degerler.items():
            if deger is None or deger == "":
                continue
            ws.cell(r, kolon[alan], deger)
    try:
        wb.save(yol)
    except PermissionError as exc:
        raise VeriHatasi("Dosya yazılamadı. Excel'de açıksa kapatıp yeniden deneyin.") from exc


_ATLA = {
    "ozet", "kaynak", "kaynaklar", "aktarim", "sayfalar", "taninmayan",
    "kontroledilmeli", "aciklama",
}
_SAYFA_TUR = {
    "sondajlar": "sondaj",
    "tabakalar": "tabaka",
    "spt": "SPT",
    "sumuhteva": "SU_MUHTEVASI",
    "sumuhtevasi": "SU_MUHTEVASI",
    "elekanalizi": "ELEK",
    "hidrometre": "HIDROMETRE",
    "atterberg": "ATTERBERG",
    "serbestbasinc": "SERBEST_BASINC",
    "uceksenli": "UC_EKSENLI",
    "kesmekutusu": "KESME_KUTUSU",
    "konsolidasyon": "KONSOLIDASYON",
    "permeabilite": "PERMEABILITE",
    "kaya": "KAYA",
    "jeofizik": "jeofizik",
    "presiyometre": "PRESYOMETRE",
    "cpt": "CPT",
    "kimyasal": "KIMYASAL",
    "sisme": "SISME",
    "birimhacim": "BIRIM_HACIM",
    "ozgulagirlik": "OZGUL",
    "siniflandirma": "SINIF",
}


def verisonuc_mu(wb: Workbook) -> bool:
    """Gerçek VeriSonuç çalışma kitabı: Özet başlığı veya Aktarım + Sondajlar."""
    if "Özet" in wb.sheetnames:
        bas = wb["Özet"]["A1"].value
        if bas and "verisonuc" in katla(bas):
            return True
    return "Aktarım" in wb.sheetnames and "Sondajlar" in wb.sheetnames


def verisonuc_oku(wb: Workbook) -> Saha:
    """VeriSonuç excel_yaz düzeni: ortak sütunlar, sonra değer / Birim / İşaret / Not."""
    from zeminprofil3d.koordinat import eksikleri_yerlestir
    from zeminprofil3d.schema import ATANMAMIS, JeofizikHat, JeofizikSeviye

    saha = Saha(proje_adi="VeriSonuç özeti", kaynak_turu="verisonuc")
    sondajlar: dict[str, Sondaj] = {}
    sinif_satirlari: list[tuple] = []
    hat = JeofizikHat(ad="Jeofizik", yontem="MASW")
    elektrik = JeofizikHat(ad="E-1", yontem="Elektrik")
    for ws in wb.worksheets:
        kod = katla(ws.title)
        if kod in _ATLA:
            continue
        headers = [c.value for c in next(ws.iter_rows(max_row=1))]
        if not headers or katla(headers[0]) != "sondaj":
            continue
        ortak, gruplar = _gruplar(headers)
        tur = _SAYFA_TUR.get(kod, ws.title.strip())
        for row in ws.iter_rows(min_row=2, values_only=True):
            if not row or all(h in (None, "") for h in row):
                continue
            if isinstance(row[0], str) and "okunmadı" in row[0]:
                continue
            hucre = _satir_sozluk(ortak, gruplar, row)
            if tur == "sondaj":
                _sondaj_satiri(sondajlar, hucre, saha)
            elif tur == "tabaka":
                _tabaka_satiri(saha, sondajlar, hucre)
            elif tur == "jeofizik":
                _jeofizik_satiri(hat, elektrik, hucre)
            elif tur == "SINIF":
                sinif_satirlari.append(hucre)
                _deney_satiri(saha, sondajlar, "SINIF", hucre)
            elif tur == "KAYA":
                _kaya_satirlari(saha, sondajlar, hucre)
            else:
                deney_turu = _uc_eksen_turu(tur, hucre) if tur == "UC_EKSENLI" else tur
                _deney_satiri(saha, sondajlar, deney_turu, hucre)
    _sinif_doldur(saha, sinif_satirlari)
    saha.sondajlar = list(sondajlar.values())
    _uzun_vs_at(hat)
    if hat.seviyeler or hat.etiketler:
        saha.jeofizik.append(hat)
    if elektrik.seviyeler or elektrik.etiketler:
        saha.jeofizik.append(elektrik)
    if not saha.sondajlar:
        raise VeriHatasi("VeriSonuç dosyasında sondaj satırı yok.")
    saha.sondaj_sayfasi = "Sondajlar" if "Sondajlar" in wb.sheetnames else ""
    from zeminprofil3d.olcu import olculeri_denetle, yerel_basligi_duzelt

    olculeri_denetle(saha)
    saha.uyarilar.extend(eksikleri_yerlestir(saha.sondajlar))
    yerel_basligi_duzelt(saha)
    return saha


def _gruplar(headers: list) -> tuple[list[str], list[str]]:
    ortak: list[str] = []
    i = 0
    while i < len(headers) and headers[i] not in (None, ""):
        ad = str(headers[i]).strip()
        if ad in {"Birim", "İşaret", "Not"}:
            break
        if katla(ad) in {"sondaj", "ustm", "altm", "derinlikm", "derinlikbitism", "numune", "sayfa", "kaynak"}:
            ortak.append(ad)
            i += 1
            continue
        break
    gruplar: list[str] = []
    while i < len(headers):
        ad = headers[i]
        if ad in (None, ""):
            i += 1
            continue
        ad = str(ad).strip()
        if ad in {"Birim", "İşaret", "Not"}:
            i += 1
            continue
        gruplar.append(ad)
        i += 1
        for beklenen in ("Birim", "İşaret", "Not"):
            if i < len(headers) and str(headers[i] or "").strip() == beklenen:
                i += 1
    return ortak, gruplar


def _satir_sozluk(ortak: list[str], gruplar: list[str], row) -> dict:
    """Ortak alanlar ve her parametre için değer, işaret, not."""
    alan: dict = {}
    for ad, deger in zip(ortak, row):
        alan[katla(ad)] = deger
    idx = len(ortak)
    parametre = []
    for ad in gruplar:
        deger = row[idx] if idx < len(row) else None
        idx += 1
        birim = isaret = not_ = None
        for beklenen in ("birim", "isaret", "not"):
            if idx >= len(row):
                break
            # Gruplar zaten Birim/İşaret/Not sütunlarını atladı; satırda onlar duruyor.
            hucre = row[idx]
            if beklenen == "birim":
                birim = hucre
            elif beklenen == "isaret":
                isaret = hucre
            else:
                not_ = hucre
            idx += 1
        parametre.append((ad, deger, birim, isaret, not_))
    alan["_param"] = parametre
    return alan


def _sondaj_no(alan: dict) -> str:
    from zeminprofil3d.schema import ATANMAMIS

    ham = alan.get("sondaj")
    if ham is None or str(ham).strip() == "":
        return ATANMAMIS
    return str(ham).strip()


def _sondaj_al(havuz: dict[str, Sondaj], no: str) -> Sondaj:
    if no not in havuz:
        havuz[no] = Sondaj(no=no)
    return havuz[no]


def _yx_ayir(y_deger, x_deger) -> tuple[float | None, float | None, str]:
    """VeriSonuç Y/X sütununu doğu/kuzey metreye çevirir."""
    y, x = sayi(y_deger), sayi(x_deger)
    if y is None and x is None:
        return None, None, ""

    def kuzey(v: float | None) -> bool:
        return v is not None and abs(v) > 2_000_000

    def dogu(v: float | None) -> bool:
        return v is not None and 100_000 <= abs(v) <= 1_000_000

    if kuzey(y) and dogu(x):
        return x, y, "y_kuzey"
    if dogu(y) and kuzey(x):
        return y, x, ""
    if y is not None and x is not None and abs(y) > abs(x) * 5 and abs(y) > 100_000:
        return x, y, "y_kuzey"
    return y, x, ""


def _parca(oge) -> tuple:
    """(ad, değer, birim, şüpheli, not, güven). 5 veya 6 elemanlı satır."""
    ad = oge[0]
    deger = oge[1] if len(oge) > 1 else None
    birim = oge[2] if len(oge) > 2 else None
    isaret = oge[3] if len(oge) > 3 else None
    not_ = oge[4] if len(oge) > 4 else None
    guven = oge[5] if len(oge) > 5 else None
    if isinstance(guven, str):
        guven = sayi(guven)
    if isinstance(isaret, (int, float)) and not isinstance(isaret, bool) and guven is None:
        guven = float(isaret)
        isaret = ""
    supheli = str(isaret or "").strip() in {"?", "evet"}
    if isinstance(guven, (int, float)) and not isinstance(guven, bool) and float(guven) < 70:
        supheli = True
        guven = float(guven)
    elif isinstance(guven, (int, float)) and not isinstance(guven, bool):
        guven = float(guven)
    else:
        guven = None
    metin = "" if not_ in (None, "") else str(not_).strip()
    return ad, deger, birim, supheli, metin, guven


_SONDAJ_ALAN = {
    "ym": "Y",
    "y": "Y",
    "koordinaty": "Y",
    "xm": "X",
    "x": "X",
    "koordinatx": "X",
    "kotm": "Kot",
    "kot": "Kot",
    "yassm": "YASS",
    "yass": "YASS",
    "derinlikm": "Derinlik",
    "derinlik": "Derinlik",
}


def _sondaj_satiri(havuz, alan, saha: Saha) -> None:
    from zeminprofil3d.olcu import isaretle

    no = _sondaj_no(alan)
    if no == "Atanmamış":
        return
    s = _sondaj_al(havuz, no)
    y_ham = x_ham = kot = None
    y_bayrak = x_bayrak = kot_bayrak = None
    from zeminprofil3d.olcu import lejant_metni, lejant_nedeni, satir_parca

    metinler = []
    for oge in alan["_param"]:
        for indeks in (1, 4, 6):
            if len(oge) > indeks and oge[indeks] not in (None, ""):
                metinler.append(str(oge[indeks]))
    satir_metni = " ".join(metinler)
    lejant = lejant_metni(satir_metni)
    parca = satir_parca(metinler)
    for oge in alan["_param"]:
        ad, deger, _b, supheli, not_, guven = _parca(oge)
        k = katla(ad)
        if k in {"ym", "y", "koordinaty"}:
            if y_ham is None:
                y_ham = deger
                if supheli:
                    y_bayrak = (not_ or "Y şüpheli.", guven)
        elif k in {"xm", "x", "koordinatx"}:
            if x_ham is None:
                x_ham = deger
                if supheli:
                    x_bayrak = (not_ or "X şüpheli.", guven)
        elif k in {"kotm", "kot"}:
            if kot is None:
                kot = sayi(deger)
                if supheli:
                    kot_bayrak = (not_ or "Kot şüpheli.", guven)
        elif k in {"yassm", "yass"}:
            sayisal = sayi(deger)
            if sayisal is None and deger not in (None, ""):
                s.not_ = (s.not_ + " " if s.not_ else "") + f"YASS: {deger}"
            elif sayisal is not None and s.yass_m is None:
                s.yass_m = sayisal
                if supheli:
                    isaretle(s, "YASS", not_ or "YASS şüpheli.", guven)
            if not_ and sayisal is None:
                s.not_ = (s.not_ + " " if s.not_ else "") + str(not_)
        elif k in {"derinlikm", "derinlik"}:
            der_param = sayi(deger)
            if der_param is None:
                pass
            elif lejant:
                isaretle(s, "Derinlik", lejant_nedeni(satir_metni, float(der_param)))
            elif parca:
                isaretle(s, "Derinlik", f"Derinlik {der_param:g} m okuma parçası; kuyu boyuna yazılmadı.")
            else:
                s.derinlik_adaylari.append(float(der_param))
        elif k in {"koordinatsistemi", "sistem", "datum"} and deger not in (None, "") and not s.koordinat_sistemi:
            s.koordinat_sistemi = str(deger).strip()
    dogu, kuzey, eksen = _yx_ayir(y_ham, x_ham)
    if s.y_dogu is None and dogu is not None:
        s.y_dogu = dogu
        if y_bayrak:
            isaretle(s, "Y", y_bayrak[0], y_bayrak[1])
    if s.x_kuzey is None and kuzey is not None:
        s.x_kuzey = kuzey
        if x_bayrak:
            isaretle(s, "X", x_bayrak[0], x_bayrak[1])
    if eksen and not saha.eksen:
        saha.eksen = eksen
        saha.uyarilar.append(
            "VeriSonuç Y sütunu kuzey, X sütunu doğu mertebesinde. "
            "Pencerede Y doğu, X kuzey olarak gösterilir."
        )
    if s.kot_m is None and kot is not None:
        s.kot_m = kot
        if kot_bayrak:
            isaretle(s, "Kot", kot_bayrak[0], kot_bayrak[1])
    der = sayi(alan.get("derinlikm"))
    if der is not None and lejant:
        isaretle(s, "Derinlik", lejant_nedeni(satir_metni, float(der)))
    elif der is not None and parca:
        isaretle(s, "Derinlik", f"Derinlik {der:g} m okuma parçası; kuyu boyuna yazılmadı.")
    elif der is not None:
        s.derinlik_adaylari.append(float(der))
    if not s.koordinat_sistemi and dogu is not None:
        s.koordinat_sistemi = "ITRF96_TM3" if abs(dogu) > 10000 or abs(kuzey or 0) > 10000 else "lokal"


def _tabaka_satiri(saha: Saha, havuz, alan: dict) -> None:
    from zeminprofil3d.schema import Tabaka

    no = _sondaj_no(alan)
    ust = sayi(alan.get("ustm"))
    alt = sayi(alan.get("altm"))
    if ust is None:
        ust = sayi(alan.get("derinlikm"))
    if alt is None:
        alt = sayi(alan.get("derinlikbitism"))
    if no == "Atanmamış" or ust is None or alt is None or alt <= ust:
        return
    tanim = sinif = ""
    notlar = []
    supheli = False
    for oge in alan["_param"]:
        ad, deger, _b, bayrak, not_, _guven = _parca(oge)
        k = katla(ad)
        if k in {"zemintanimi", "tanim"} and deger not in (None, ""):
            tanim = str(deger).strip()
        elif k == "uscs" and deger not in (None, ""):
            sinif = str(deger).strip()
        if bayrak:
            supheli = True
            if not_ and not_ not in notlar:
                notlar.append(not_)
    saha.tabakalar.append(Tabaka(no, ust, alt, tanim, sinif, supheli=supheli, not_=" ".join(notlar)))
    _sondaj_al(havuz, no)


def _deney_satiri(saha: Saha, havuz, tur: str, alan: dict) -> None:
    from zeminprofil3d.schema import Deney

    no = _sondaj_no(alan)
    der = sayi(alan.get("derinlikm"))
    bit = sayi(alan.get("derinlikbitism")) or sayi(alan.get("altm"))
    ust = sayi(alan.get("ustm"))
    if der is None and ust is None and bit is None:
        return
    parametre: dict = {}
    supheli_alan: list[str] = []
    notlar: list[str] = []
    guvenler: dict[str, float] = {}
    for oge in alan["_param"]:
        ad, deger, _birim, supheli, not_, guven = _parca(oge)
        if deger in (None, ""):
            continue
        sayisal = sayi(deger)
        parametre[ad] = sayisal if sayisal is not None else str(deger).strip()
        if supheli:
            supheli_alan.append(ad)
        if guven is not None:
            guvenler[ad] = guven
        if not_ and not_ not in notlar:
            notlar.append(not_)
    if not parametre and tur != "SINIF":
        return
    saha.deneyler.append(Deney(
        sondaj=no,
        tur=tur,
        derinlik_m=der if der is not None else ust,
        ust_m=ust if ust is not None else der,
        alt_m=bit,
        parametreler=parametre,
        sayfa=str(alan.get("sayfa") or ""),
        numune=str(alan.get("numune") or "").strip(),
        supheli=bool(supheli_alan),
        supheli_alanlar=supheli_alan,
        notlar=notlar,
        guven=guvenler,
    ))
    _sondaj_al(havuz, no)


def _uc_eksen_turu(tur: str, alan: dict) -> str:
    adlar = {katla(ad): deger for ad, deger, *_ in alan["_param"]}
    cu = sayi(adlar.get("cu"))
    c = sayi(adlar.get("c"))
    if cu is not None and c is None:
        return "UU"
    if c is not None:
        return "CU"
    return tur


def _kaya_satirlari(saha: Saha, havuz, alan: dict) -> None:
    """Kaya satırını RQD, UCS ve nokta yüküne böler; bayraklar parametrede kalır."""
    from zeminprofil3d.schema import Deney

    no = _sondaj_no(alan)
    der = sayi(alan.get("derinlikm"))
    bit = sayi(alan.get("derinlikbitism"))
    if der is None and bit is None:
        return
    parcalar = {
        "RQD": {"rqd", "tcr", "scr", "ayrisma"},
        "KAYA_UCS": {"tekeksenlibasinc", "ucs"},
        "NOKTA_YUKLEME": {"is50"},
    }
    ad_kat = []
    for oge in alan["_param"]:
        ad, deger, _b, supheli, not_, guven = _parca(oge)
        if deger in (None, ""):
            continue
        ad_kat.append((ad, katla(ad), deger, "?" if supheli else "", not_, guven))
    uretildi = False
    for tur, anahtarlar in parcalar.items():
        parametre, supheli, notlar, guvenler = {}, [], [], {}
        for ad, k, deger, isaret, not_, guven in ad_kat:
            if k not in anahtarlar:
                continue
            sayisal = sayi(deger)
            parametre[ad] = sayisal if sayisal is not None else str(deger).strip()
            if str(isaret or "").strip() == "?":
                supheli.append(ad)
            if guven is not None:
                guvenler[ad] = guven
            if not_ not in (None, "") and str(not_) not in notlar:
                notlar.append(str(not_).strip())
        if not parametre:
            continue
        saha.deneyler.append(Deney(
            sondaj=no, tur=tur, derinlik_m=der, ust_m=der, alt_m=bit,
            parametreler=parametre, sayfa=str(alan.get("sayfa") or ""),
            supheli=bool(supheli), supheli_alanlar=supheli, notlar=notlar, guven=guvenler,
        ))
        uretildi = True
    if uretildi:
        _sondaj_al(havuz, no)


def _jeofizik_satiri(hat, elektrik, alan: dict) -> None:
    from zeminprofil3d.schema import JeofizikEtiket, JeofizikSeviye

    ust = sayi(alan.get("derinlikm"))
    alt = sayi(alan.get("derinlikbitism"))
    vs = vp = rho = None
    bayrak: dict[str, tuple] = {}
    for oge in alan["_param"]:
        ad, deger, _b, supheli, not_, guven = _parca(oge)
        k = katla(ad)
        sayisal = sayi(deger)
        if sayisal is None:
            continue
        if k == "vs30":
            # Vs30 hiç katman olmaz. Derinliği olsa da etiket olarak durur.
            hat.etiketler.append(JeofizikEtiket(
                hat.ad, "Vs30", float(sayisal), supheli, guven, not_, str(alan.get("sayfa") or ""),
            ))
            continue
        if k == "vs" and ust is None and alt is None:
            hat.etiketler.append(JeofizikEtiket(
                hat.ad, "Vs", float(sayisal), supheli, guven, not_, str(alan.get("sayfa") or ""),
            ))
            continue
        if k == "vs":
            vs = sayisal
            bayrak["Vs"] = (supheli, guven, not_)
        elif k == "vp":
            vp = sayisal
            bayrak["Vp"] = (supheli, guven, not_)
        elif "ozdirenc" in k:
            rho = sayisal
            bayrak["Özdirenç"] = (supheli, guven, not_)
    if vs is None and vp is None and rho is None:
        return
    if ust is None or alt is None or alt <= ust:
        for ad, (supheli, guven, not_) in bayrak.items():
            deger = {"Vs": vs, "Vp": vp, "Özdirenç": rho}.get(ad)
            if deger is None:
                continue
            hat.etiketler.append(JeofizikEtiket(
                hat.ad, ad, float(deger), supheli, guven, not_ or "Derinlik aralığı yok.", str(alan.get("sayfa") or ""),
            ))
        return
    hedef = elektrik if rho is not None and vs is None and vp is None else hat
    seviye = JeofizikSeviye(hedef.ad, float(ust), float(alt), None, vs, vp, rho)
    for ad, (supheli, guven, not_) in bayrak.items():
        if not supheli and guven is None and not not_:
            continue
        if supheli:
            seviye.supheli = True
            seviye.supheli_alanlar.append(ad)
        if guven is not None:
            seviye.guven[ad] = guven
        if not_ and not_ not in seviye.notlar:
            seviye.notlar.append(not_)
    hedef.seviyeler.append(seviye)


def _uzun_vs_at(hat) -> None:
    """Kısa dilimler varken tüm kesiti kaplayan ortalama Vs satırını bırakır."""
    vs = [s for s in hat.seviyeler if s.vs_m_s is not None]
    if len(vs) < 2:
        return
    en_uzun = max(s.alt_m - s.ust_m for s in vs)
    if not any((s.alt_m - s.ust_m) < en_uzun - 0.5 for s in vs):
        return
    hat.seviyeler = [
        s for s in hat.seviyeler
        if s.vs_m_s is None or (s.alt_m - s.ust_m) < en_uzun - 0.5
    ]


def _sinif_doldur(saha: Saha, satirlar: list[dict]) -> None:
    for alan in satirlar:
        no = _sondaj_no(alan)
        ust, alt = sayi(alan.get("derinlikm")), sayi(alan.get("derinlikbitism"))
        uscs = ""
        for oge in alan["_param"]:
            ad, deger, *_kalan = oge
            if katla(ad) == "uscs" and deger not in (None, ""):
                uscs = str(deger).strip()
        if not uscs or ust is None or alt is None:
            continue
        for tabaka in saha.tabakalar:
            if tabaka.sondaj == no and not tabaka.sinif and abs(tabaka.ust_m - ust) < 0.05 and abs(tabaka.alt_m - alt) < 0.05:
                tabaka.sinif = uscs


def _derinlik_tamamla(havuz: dict[str, Sondaj], deneyler) -> None:
    """Eski çağrı. Kuyu boyunu en büyük uçtan kurmaz; ölçülülük denetimine bırakır."""
    from zeminprofil3d.olcu import olculeri_denetle
    from zeminprofil3d.schema import Saha

    saha = Saha(sondajlar=list(havuz.values()), deneyler=list(deneyler))
    olculeri_denetle(saha)


def _sondaj_sayfasini_bul(wb: Workbook, tercih: str):
    if tercih and tercih in wb.sheetnames:
        return wb[tercih]
    for ad in wb.sheetnames:
        if sayfa_turu(ad) == "sondaj":
            return wb[ad]
    return None


def _kolon_haritasi(ws) -> tuple[int, dict[str, int]]:
    en_satir = 1
    en_kolon: dict[str, int] = {}
    en_skor = 0
    for i, row in enumerate(ws.iter_rows(max_row=8), start=1):
        kolon = {}
        for hucre in row:
            if hucre.value is None:
                continue
            alan = _TERS.get(katla(hucre.value))
            if alan and alan not in kolon:
                kolon[alan] = hucre.column
        if "no" in kolon and len(kolon) > en_skor:
            en_skor = len(kolon)
            en_satir = i
            en_kolon = kolon
    return en_satir, en_kolon
