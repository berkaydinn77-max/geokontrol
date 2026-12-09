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
    saha.jeofizik = [h for h in hatlar.values() if h.noktalar or h.seviyeler]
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
        degerler = {
            "y_dogu": s.y_dogu,
            "x_kuzey": s.x_kuzey,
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
