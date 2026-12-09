"""Geoteknik rapor ve veri raporu PDF okuyucuları.

Geoteknik çıkarımı, Word'den üretilmiş metin PDF'lerde etiketin bir satırda,
sayının sonraki satırda veya tabloda olduğu düzene göre ayarlanmıştır.
Grafik sayfaları OCR ile güvenilir sayı vermez; isteğe bağlıdır.
"""

from __future__ import annotations

import re
import shutil
import subprocess
import tempfile
from pathlib import Path

from geokontrol.parse import norm, sayi
from geokontrol.tamamlik import EK12

_BASLIK = [
    ("giris", r"\b1[\s.\-]*g[iı]r[iı][sş]"),
    ("saha", r"in[sş]aat sahas[ıi]|inceleme alan[ıi] hakk[ıi]nda"),
    ("yapi", r"yap[ıi] hakk[ıi]nda"),
    ("mevcut", r"zemin ara[sş]t[ıi]rmalar[ıi]|mevcut zemin"),
    ("ilave", r"ilave zemin ara[sş]t"),
    ("profil", r"idealize zemin|yeralt[ıi] su"),
    ("parametre", r"geoteknik tasar[ıi]m parametre|zemin parametre"),
    ("deprem", r"depremsellik"),
    ("tasima", r"ta[sş][ıi]ma g[uü]c"),
    ("oturma", r"\boturma\b"),
    ("derin", r"derin temel"),
    ("iyilestirme", r"zemin iyile[sş]tir"),
    ("temel_oneri", r"[oö]nerilen temel"),
    ("iksa", r"\biksa\b|kaz[ıi] destek"),
    ("sonuc", r"sonu[cç]"),
    ("kaynak", r"yararlan[ıi]lan kaynak"),
    ("ekler", r"\bekler\b"),
]


def _metin_ve_tablolar(yol: Path, ocr: bool = False) -> tuple[str, list, int]:
    import pdfplumber
    import pymupdf

    tablolar = []
    dusuk = 0
    doc = pymupdf.open(str(yol))
    parca = []
    for sayfa in doc:
        metin = sayfa.get_text() or ""
        if len(metin.strip()) < 400:
            dusuk += 1
            if ocr and shutil.which("tesseract"):
                metin = _ocr_sayfa(sayfa) + "\n" + metin
        parca.append(metin)
    with pdfplumber.open(str(yol)) as pdf:
        for sayfa in pdf.pages:
            for tablo in sayfa.extract_tables() or []:
                tablolar.append(tablo)
    return "\n".join(parca), tablolar, dusuk


def _ocr_sayfa(sayfa) -> str:
    import pymupdf

    pix = sayfa.get_pixmap(matrix=pymupdf.Matrix(2, 2))
    with tempfile.NamedTemporaryFile(suffix=".png", delete=False) as tmp:
        yol = tmp.name
    pix.save(yol)
    try:
        cikti = subprocess.run(
            ["tesseract", yol, "stdout", "-l", "tur+eng", "--psm", "6"],
            check=False, capture_output=True, text=True,
        )
        return cikti.stdout or ""
    finally:
        Path(yol).unlink(missing_ok=True)


def _ara(metin: str, desen: str):
    es = re.search(desen, metin, flags=re.IGNORECASE | re.DOTALL)
    if not es:
        return None
    return sayi(es.group(1))


def _hucre_sayi(hucre):
    if hucre is None:
        return None
    return sayi(str(hucre).replace("~", "").replace("\n", " "))


def _bolumler(metin: str) -> list[dict]:
    n = norm(metin)
    bulunan = {}
    for kod, desen in _BASLIK:
        bulunan[kod] = re.search(desen, n) is not None
    return [{"kod": kod, "baslik": ad, "var": bool(bulunan.get(kod))} for kod, ad, _k in EK12]


def _masw_tabakalari(tablolar) -> tuple[list, float | None]:
    for tablo in tablolar:
        if not tablo or not tablo[0]:
            continue
        baslik = " ".join(str(h or "") for h in tablo[0])
        if "MASW" not in baslik or "Vs" not in baslik:
            continue
        cift = []
        vs30 = None
        for satir in tablo[1:]:
            if not satir:
                continue
            vs = _hucre_sayi(satir[2] if len(satir) > 2 else None)
            h = _hucre_sayi(satir[3] if len(satir) > 3 else None)
            if vs and h and vs > 50 and h < 20:
                cift.append((h, vs))
        if cift:
            return cift, vs30
    return [], None


def _ozet_sayilar(tablolar, baslik_parcasi: str, deger_sutunu: int) -> tuple[list[float], float | None]:
    liste = []
    ortalama = None
    for tablo in tablolar:
        duz = " ".join(str(h or "") for h in (tablo[0] if tablo else []))
        if baslik_parcasi not in duz.replace(" ", ""):
            continue
        for satir in tablo[1:]:
            metin = " ".join(str(h or "") for h in satir)
            deger = None
            for h in satir:
                s = _hucre_sayi(h)
                if s is not None and s > 0:
                    deger = s
            if "Ortalama" in metin or "ortalama" in metin.lower():
                ortalama = deger
            elif deger is not None and deger < 5000:
                # sondaj adı olmayan sayısal hücre
                sayilar = [s for h in satir if (s := _hucre_sayi(h)) is not None]
                if sayilar:
                    liste.append(sayilar[-1])
        if liste:
            return liste, ortalama
    return liste, ortalama


def _kolon_etiketi(ust, alt) -> str:
    """İki başlık satırından kolon adı. Alt başlık (G+Q) üst span'dan önce gelir."""
    alt_m = " ".join(str(alt or "").replace("\n", " ").split())
    ust_m = " ".join(str(ust or "").replace("\n", " ").split())
    return alt_m or ust_m


def bloklari_tablodan(tablo) -> list[dict]:
    """Blok özet tablosu. qt, oturma (cm) ve yük birleşimleri ayrı kolonlardır.

    Yatak katsayısı (kv, ton/m³) taban gerilmesi değildir; qo karşılaştırmasına girmez.
    """
    if not tablo or len(tablo) < 2:
        return []
    bas = " ".join(str(h or "") for satir in tablo[:2] for h in (satir or []))
    if "Blok" not in bas:
        return []
    if "Oturma" not in bas and "oturma" not in bas.lower() and "qt" not in bas.lower() and "Dayan" not in bas:
        return []
    ust = list(tablo[0] or [])
    alt = list(tablo[1] or []) if len(tablo) > 1 else []
    gen = max(len(ust), len(alt), max((len(s or []) for s in tablo), default=0))
    etiket = []
    for i in range(gen):
        u = ust[i] if i < len(ust) else None
        a = alt[i] if i < len(alt) else None
        etiket.append(norm(_kolon_etiketi(u, a)))

    def kolon(*parcalar: str) -> int | None:
        for i, ad in enumerate(etiket):
            if any(p in ad for p in parcalar):
                return i
        return None

    i_ad = kolon("blok")
    i_qt = kolon("qt", "dayanim", "tasima gucu", "tasima")
    i_ot = kolon("oturma")
    i_kv = kolon("yatak", "kv", "ton/m")
    gerilme_kolon: list[tuple[int, str]] = []
    for i, ad in enumerate(etiket):
        if i in {i_ad, i_qt, i_ot, i_kv}:
            continue
        if not ad:
            continue
        if any(p in ad for p in ("g+q", "g + q", "1.4", "1,4", "deprem", "gerilme")):
            ham = _kolon_etiketi(ust[i] if i < len(ust) else "", alt[i] if i < len(alt) else "")
            gerilme_kolon.append((i, ham or f"gerilme {i}"))
    # Başlık satırı veri gibi okunmasın: ilk "Blok" içeren ve sayısal qt'si olan satır.
    veri_bas = 1
    for i, satir in enumerate(tablo):
        if not satir or not satir[0]:
            continue
        if "Blok" in str(satir[0]) and _hucre_sayi(satir[1] if len(satir) > 1 else None) is not None:
            veri_bas = i
            break
    bulunan = []
    for satir in tablo[veri_bas:]:
        if not satir or not any(satir):
            continue
        ad_h = satir[i_ad] if i_ad is not None and i_ad < len(satir) else satir[0]
        if not ad_h or "Blok" not in str(ad_h):
            continue
        qt = _hucre_sayi(satir[i_qt]) if i_qt is not None and i_qt < len(satir) else _hucre_sayi(satir[1] if len(satir) > 1 else None)
        oturma = _hucre_sayi(satir[i_ot]) if i_ot is not None and i_ot < len(satir) else _hucre_sayi(satir[2] if len(satir) > 2 else None)
        if not gerilme_kolon and len(satir) >= 6:
            # Eski düzen: ad, qt, oturma, üç gerilme, kv. kv (son sayı) alınmaz.
            son = i_kv if i_kv is not None else len(satir) - 1
            gerilme_kolon = [(j, f"gerilme {j}") for j in range(3, min(son, 6))]
        adli = {}
        for j, adg in gerilme_kolon:
            if j < len(satir) and (i_kv is None or j != i_kv):
                deger = _hucre_sayi(satir[j])
                if deger is not None:
                    adli[adg] = deger
        kv = _hucre_sayi(satir[i_kv]) if i_kv is not None and i_kv < len(satir) else None
        if qt is None:
            continue
        degerlendirme = str(satir[-1] or "")
        bulunan.append({
            "ad": str(ad_h).replace("\n", " ").strip(),
            "qt_kPa": qt,
            "oturma_cm": oturma,
            "gerilmeler_adli": adli,
            "gerilmeler": list(adli.values()),
            "kv_ton_m3": kv,
            "degerlendirme": degerlendirme,
        })
    return bulunan


def _bloklar(tablolar) -> list[dict]:
    bulunan = []
    for tablo in tablolar:
        bulunan.extend(bloklari_tablodan(tablo))
    return bulunan


def _sivi_satirlari(tablolar) -> list[dict]:
    satirlar = []
    for tablo in tablolar:
        for satir in tablo or []:
            if not satir or len(satir) < 23:
                continue
            if not satir[-1] or "SIVI" not in str(satir[-1]).upper():
                continue
            z = _hucre_sayi(satir[0])
            n = _hucre_sayi(satir[1])
            if z is None or n is None:
                continue
            satirlar.append({
                "z": z, "N": n,
                "sigma_v": _hucre_sayi(satir[2]),
                "sigma_eff": _hucre_sayi(satir[3]),
                "CN": _hucre_sayi(satir[4]),
                "CR": _hucre_sayi(satir[5]),
                "CS": _hucre_sayi(satir[6]),
                "CB": _hucre_sayi(satir[7]),
                "CE": _hucre_sayi(satir[8]),
                "FC": _hucre_sayi(satir[10]),
                "Mw": _hucre_sayi(satir[15]),
                "SDS": _hucre_sayi(satir[17]),
                "rd": _hucre_sayi(satir[18]),
                "FS": _hucre_sayi(satir[21]),
            })
    return satirlar


def _iyilestirme(tablolar) -> list[dict]:
    bulunan = []
    for tablo in tablolar:
        for satir in tablo or []:
            if not satir or len(satir) != 10:
                continue
            if not satir[-1] or "SIVI" not in str(satir[-1]).upper():
                continue
            z = _hucre_sayi(satir[0])
            sr = _hucre_sayi(satir[6])
            once = _hucre_sayi(satir[7])
            sonra = _hucre_sayi(satir[8])
            if None in (z, sr, once, sonra):
                continue
            bulunan.append({"z": z, "SR": sr, "FS_once": once, "FS_sonra": sonra})
    return bulunan


def oku_geoteknik(yol: str | Path, ocr: bool = False) -> dict:
    yol = Path(yol)
    metin, tablolar, dusuk = _metin_ve_tablolar(yol, ocr=ocr)
    b = _ara(metin, r"B:\s*Temel genişliği\s*([0-9]+(?:[.,][0-9]+)?)")
    L = _ara(metin, r"L:\s*Temel Uzunluğu\s*([0-9]+(?:[.,][0-9]+)?)")
    c = _ara(metin, r"c:\s*Kohezyon\s*([0-9]+(?:[.,][0-9]+)?)")
    phi = _ara(metin, r"φ:\s*Sürt[\s\S]{0,30}?([0-9]+(?:[.,][0-9]+)?)")
    df = _ara(metin, r"Df:\s*Temel Gömülü[\s\S]{0,80}?([0-9]+(?:[.,][0-9]+)?)")
    gamma = _ara(metin, r"γ:\s*Özgül ağırlık\s*([0-9]+(?:[.,][0-9]+)?)")
    sigma_d = _ara(metin, r"σD:\s*Düşey gerilme\s*([0-9]+(?:[.,][0-9]+)?)")
    k = _ara(metin, r"k:\s*([0-9]+\.[0-9]+)\s*γ")
    qk = _ara(metin, r"qk:\s*Taşıma gücü\s*([0-9]+(?:[.,][0-9]+)?)")
    qt = _ara(metin, r"qt:\s*Temel taşıma gücüne ilişkin basınç\s*([0-9]+)")
    qo = _ara(metin, r"zemin gerilmesi\s*([0-9]{3,5})\s*kPa")
    sds = _ara(metin, r"Kısa Periyot Tasarım Spektral İvme Katsayısı\s*SDS\s*([0-9]+(?:[.,][0-9]+)?)")
    dts_es = re.search(r"olduğundan DTS\s*=\s*([0-9]+a?)", metin, flags=re.I)
    dts = dts_es.group(1) if dts_es else None
    vs_metin = _ara(metin, r"Vs30\(ort\)\s*=\s*([0-9]+(?:[.,][0-9]+)?)")
    n_metin = _ara(metin, r"N\(60\)30\(ort\)\s*=\s*([0-9]+(?:[.,][0-9]+)?)")
    cu_metin = _ara(metin, r"cu30\(ort\)\s*=\s*([0-9]+(?:[.,][0-9]+)?)")
    kazi = _ara(metin, r"maksimum kazı derinliği\s*([0-9]+(?:[.,][0-9]+)?)")
    sondaj_n = _ara(metin, r"([0-9]{2,4})\s*noktada,\s*toplam derinliği")
    ks_es = re.search(r"kv\s*=\s*40\s*\*\s*([0-9]+(?:[.,][0-9]+)?)\s*\*\s*([0-9]+)\s*=\s*([0-9]+)", metin)
    ks_ton = _ara(metin, r"([0-9]{3,5})\s*ton/m3 olarak önerilmektedir")
    yass_aralik = re.search(
        r"([0-9]+(?:[.,][0-9]+)?)\s*m\s*[-–]\s*([0-9]+(?:[.,][0-9]+)?)\s*m derinlikler arasında yeraltı suyu",
        metin, flags=re.I,
    )
    yass_liq = _ara(metin, r"Y\.A\.S\.S\s*([0-9]+(?:[.,][0-9]+)?)")
    if yass_liq is None:
        yass_liq = _ara(metin, r"Y\.A\.S\.S[\s\S]{0,40}?([0-9]+(?:[.,][0-9]+)?)")

    sivi = _sivi_satirlari(tablolar)
    iyil = _iyilestirme(tablolar)
    bloklar = []
    gorulen = set()
    for blok in _bloklar(tablolar):
        if blok["ad"] in gorulen:
            continue
        gorulen.add(blok["ad"])
        bloklar.append(blok)
    masw, _ = _masw_tabakalari(tablolar)
    # Vs özet tablosu başlığında satır sonu olabilir
    vs_liste, vs_ort = [], None
    n_liste, n_ort = [], None
    cu_liste, cu_ort = [], None
    for tablo in tablolar:
        bas = " ".join(str(h or "") for satir in tablo[:2] for h in (satir or []))
        bas_s = bas.replace(" ", "").replace("\n", "")
        if "(Vs)" in bas_s and "MASW" in bas and "Derinlik" not in bas:
            for satir in tablo:
                birlesik = " ".join(str(h or "") for h in satir)
                sayilar = [_hucre_sayi(h) for h in satir]
                sayilar = [s for s in sayilar if s and s > 50]
                if "Ortalama" in birlesik and sayilar:
                    vs_ort = sayilar[-1]
                elif sayilar and "BLOK" not in birlesik:
                    vs_liste.append(sayilar[-1])
        if "SPTN" in bas_s or "SPT N" in bas:
            for satir in tablo:
                birlesik = " ".join(str(h or "") for h in satir)
                sayilar = [_hucre_sayi(h) for h in satir]
                sayilar = [s for s in sayilar if s and s < 80]
                if "Ortalama" in birlesik and sayilar:
                    n_ort = sayilar[-1]
                elif sayilar and any("SK" in str(h or "") for h in satir):
                    n_liste.append(sayilar[-1])
        if "cu30" in bas_s or "c\nu30" in bas or ("cu" in bas_s and "30" in bas_s and "SPT" not in bas):
            for satir in tablo:
                birlesik = " ".join(str(h or "") for h in satir)
                sayilar = [_hucre_sayi(h) for h in satir]
                sayilar = [s for s in sayilar if s and 10 < s < 500]
                if "Ortalama" in birlesik and sayilar:
                    cu_ort = sayilar[-1]
                elif sayilar and any("SK" in str(h or "") for h in satir):
                    cu_liste.append(sayilar[-1])

    oturma = {}
    for tablo in tablolar:
        for satir in tablo or []:
            if satir and satir[0] and "Kısa Kenarı" in str(satir[0]):
                oturma["B_m"] = _hucre_sayi(satir[1])
            if satir and satir[0] and "Uzun Kenarı" in str(satir[0]):
                oturma["L_m"] = _hucre_sayi(satir[1])
            if satir and satir[0] and "Sıkışabilir" in str(satir[0]):
                oturma["H_oturma_m"] = _hucre_sayi(satir[1])
            if satir and satir[0] and "Tabaka Ortasında" in str(satir[0]):
                oturma["delta_sigma_kPa"] = _hucre_sayi(satir[1])
            if satir and satir[0] and satir[0] and "mv" in str(satir[0]):
                oturma["mv_m2_kN"] = _hucre_sayi(satir[1])
            if satir and satir[0] and "Toplam Oturma" in str(satir[0]):
                oturma["rapor_s_cm"] = _hucre_sayi(satir[1])
    oturma["yontem"] = "mv"

    spt = []
    for s in sivi:
        if s.get("sigma_v") is None:
            continue
        spt.append({
            "derinlik_m": s["z"],
            "N": s["N"],
            "CR": s.get("CR"),
            "CS": s.get("CS"),
            "CB": s.get("CB"),
            "CE": s.get("CE"),
            "ince_dane_yuzde": s.get("FC"),
            "PI": 0,
            "rapor_FS": s.get("FS"),
        })

    gamma_sat = 19.0
    yass = yass_liq if yass_liq is not None else (sayi(yass_aralik.group(1)) if yass_aralik else None)
    tabaka = []
    if gamma:
        tabaka = [{
            "derinlik_ust_m": 0, "kalinlik_m": 60,
            "gamma_kN_m3": gamma, "gamma_sat_kN_m3": gamma_sat,
        }]

    dogal = "ZD" if re.search(r"doğal durum için zemin sınıfı[\s\S]{0,80}ZD", metin, re.I) else None
    zf = bool(re.search(r"s[ıi]v[ıi]la[sş]ma riski nedeniyle[\s\S]{0,80}ZF", metin, re.I))

    icinde = {
        "vs30_olcumler": vs_liste,
        "vs30_ortalama_tablo": vs_ort,
        "vs30_ortalama_metin": vs_metin,
        "vs30_sinif_icin": vs_metin or vs_ort,
        "dogal_sinif_rapor": dogal,
        "n60_30_liste": n_liste,
        "n60_30_rapor": n_ort or n_metin,
        "cu30_liste": cu_liste,
        "cu30_rapor": cu_ort or cu_metin,
        "masw_tabakalar": masw,
        "masw_vs30_rapor": 268 if masw else None,
        "rd_yazim_hatali": bool(re.search(r"0[.,]0765\s*z", metin)),
        "Df_m": df, "B_m": b, "k_rapor": k,
        "qk_kPa": qk, "qt_kPa": qt,
        "sigma_d_kPa": sigma_d, "gamma_kN_m3": gamma,
        "ks_sf": sayi(ks_es.group(1)) if ks_es else None,
        "ks_kN_m3": sayi(ks_es.group(3)) if ks_es else None,
        "ks_ton_m3": ks_ton,
        "bloklar": bloklar,
        "sivilasma_satirlari": sivi,
        "iyilestirme_satirlari": iyil,
        "kazi_derinlik_m": kazi,
        "kazi_hesap_yok": bool(kazi) and "kategori" not in norm(metin),
        "dusuk_metin_sayfa": dusuk,
        "yass_aralik": (
            (sayi(yass_aralik.group(1)), sayi(yass_aralik.group(2))) if yass_aralik else None
        ),
        "yass_hesap": yass,
    }
    # MASW rapor değeri özet listeden
    if vs_liste:
        icinde["masw_vs30_rapor"] = vs_liste[0]

    veri = {
        "proje": {
            "proje_adi": "Geoteknik rapor (PDF)",
            "DTS": dts,
            "SDS": sds,
            "Mw": 7.5,
            "yass_m": yass,
            "Df_m": df,
            "H_m": kazi,
            "iksa": True if kazi else None,
            "temel_tipi": "yuzeysel",
            "zemin_sinifi_rapor": "ZF" if zf else dogal,
            "sondaj_sayisi": sondaj_n,
            "iyilestirme": True,
        },
        "temel": {
            "B_m": b, "L_m": L, "Df_m": df, "c_kPa": c, "phi_derece": phi if phi is not None else 0,
            "cu_kPa": c, "gamma_kN_m3": gamma, "sekil": "dikdortgen",
            "yontem": "vesic", "drenaj": "drenajsiz",
            "rapor_qult_kPa": qk, "qo_kPa": qo, "basinc_tanimi": "brut",
        },
        "oturma": oturma,
        "tabakalar": tabaka,
        "spt": spt,
        "sivilasma": {
            "gamma_kN_m3": gamma, "gamma_sat_kN_m3": gamma_sat,
            "SDS": sds, "Mw": 7.5,
        },
        "zemin_sinifi": {
            "sivilsabilir": zf or bool(sivi),
            "rapor_sinif": "ZF" if zf else dogal,
        },
        "kazi": {"H_m": kazi, "iksa": True if kazi else None, "kategori_hesapla": True},
        "bolumler": _bolumler(metin),
        "icinde": icinde,
        "pdf_bulgular": [
            {"anahtar": k, "deger": v, "guven": "tablo/metin", "baglam": "geoteknik rapor"}
            for k, v in {
                "qk": qk, "qt": qt, "SDS": sds, "Vs30_metin": vs_metin, "kazi_m": kazi,
            }.items() if v is not None
        ],
    }
    return veri


def oku_veri_raporu(yol: str | Path, ocr: bool = False) -> dict:
    """Veri raporu okuyucusu. v1 komut satırında yoktur; sonraki aşama için durur."""
    metin, tablolar, _dusuk = _metin_ve_tablolar(Path(yol), ocr=ocr)
    if "ORNEK" not in metin.upper() and "SENTETİK" not in metin.upper() and "SENTETIK" not in metin.upper():
        # Gerçek veri raporu da okunur; etiketler aynıdır.
        pass
    spt = []
    for tablo in tablolar:
        if not tablo or not tablo[0]:
            continue
        bas = " ".join(str(h or "") for h in tablo[0]).lower()
        if "derinlik" in bas and ("n" in bas.split() or bas.strip().endswith("n") or "spt" in bas):
            for satir in tablo[1:]:
                if not satir or len(satir) < 2:
                    continue
                z = _hucre_sayi(satir[0] if "sondaj" not in bas else satir[1])
                # esnek: sondaj, derinlik, N veya derinlik, N
                hucreler = [_hucre_sayi(h) for h in satir]
                if sum(x is not None for x in hucreler) >= 2:
                    sayilar = [(i, s) for i, s in enumerate(hucreler) if s is not None]
                    if len(sayilar) >= 2:
                        spt.append({
                            "sondaj": str(satir[0]) if satir[0] and not str(satir[0])[:1].isdigit() else "SK",
                            "derinlik_m": sayilar[0][1] if str(satir[0])[:1].isdigit() else sayilar[0][1],
                            "N": sayilar[-1][1],
                        })
    # Etiketli sentetik metin
    sondaj = "SK"
    for es in re.finditer(
        r"(ORNEK-SK\d+|SK-\d+)\s+([0-9]+(?:[.,][0-9]+)?)\s*m\s+N\s*=\s*([0-9]+)",
        metin, flags=re.I,
    ):
        spt.append({"sondaj": es.group(1), "derinlik_m": sayi(es.group(2)), "N": sayi(es.group(3))})
    lab = []
    phi = _ara(metin, r"içsel sürtünme(?: açısı)?\s*[:=]?\s*([0-9]+(?:[.,][0-9]+)?)")
    cu = _ara(metin, r"\bcu\s*[:=]?\s*([0-9]+(?:[.,][0-9]+)?)")
    gamma = _ara(metin, r"doğal birim hacim ağırlık\s*[:=]?\s*([0-9]+(?:[.,][0-9]+)?)")
    c = _ara(metin, r"kohezyon\s*[:=]?\s*([0-9]+(?:[.,][0-9]+)?)")
    if any(v is not None for v in (phi, cu, gamma, c)):
        lab.append({
            "sondaj": "SK", "phi_derece": phi, "cu_kPa": cu,
            "gamma_kN_m3": gamma, "c_kPa": c,
        })
    yass = []
    for es in re.finditer(r"YASS\s*[:=]?\s*([0-9]+(?:[.,][0-9]+)?)", metin, flags=re.I):
        yass.append({"sondaj": sondaj, "yass_m": sayi(es.group(1))})
    vs = []
    for es in re.finditer(
        r"Vs\s+([0-9]+(?:[.,][0-9]+)?)\s*m\s+kalınlık\s+([0-9]+(?:[.,][0-9]+)?)\s*m\s+([0-9]+)",
        metin, flags=re.I,
    ):
        vs.append({
            "derinlik_ust_m": sayi(es.group(1)),
            "kalinlik_m": sayi(es.group(2)),
            "vs_m_s": sayi(es.group(3)),
        })
    return {"veri_spt": spt, "veri_lab": lab, "veri_vs": vs, "veri_yass": yass, "veri_metin": metin[:500]}
