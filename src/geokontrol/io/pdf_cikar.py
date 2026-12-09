"""Metin tabanlı PDF raporundan değer ve EK-12 başlığı çıkarır.

Çıkarım hatalı olabilir. Sonuç şablonda sarı hücre olarak işaretlenir;
kullanıcı düzeltmeden kontrol çalıştırılmamalıdır.
"""

from __future__ import annotations

import re
from pathlib import Path

from geokontrol.parse import norm, sayi

# (anahtar, desen, hedef sayfa veri anahtarı)
_DESENLER = [
    ("rapor_qult_kPa", r"(?:q\s*ult|nihai\s+ta[sş][ıi]ma\s+g[uü]c[uü])\s*[:=]?\s*([0-9]+(?:[.,][0-9]+)?)", "temel"),
    ("rapor_qa_kPa", r"(?:emniyet(?:li)?\s+gerilme|zemin\s+emniyet\s+gerilmesi|q\s*a)\s*[:=]?\s*([0-9]+(?:[.,][0-9]+)?)", "temel"),
    ("rapor_s_elastik_mm", r"oturma\s*(?:s)?\s*[:=]?\s*([0-9]+(?:[.,][0-9]+)?)\s*mm", "oturma"),
    ("rapor_vs30", r"(?:vs\s*30|\(vs\)\s*30)\s*[:=]?\s*([0-9]+(?:[.,][0-9]+)?)", "zemin_sinifi"),
    ("SDS", r"\bSDS\s*[:=]?\s*([0-9]+(?:[.,][0-9]+)?)", "proje"),
    ("zemin_sinifi_rapor", r"yerel\s+zemin\s+s[ıi]n[ıi]f[ıi]\s*[:=]?\s*(ZA|ZB|ZC|ZD|ZE|ZF)", "proje"),
    ("rapor_ks_kN_m3", r"(?:yatak\s+katsay[ıi]s[ıi]|k\s*s)\s*[:=]?\s*([0-9]+(?:[.,][0-9]+)?)", "yatak"),
    ("H_m", r"kaz[ıi]\s+derinli[gğ]i\s*(?:H)?\s*[:=]?\s*([0-9]+(?:[.,][0-9]+)?)", "proje"),
]

_BOLUM_DESEN = [
    ("giris", r"\b1[\s.\-]*g[iı]r[iı][sş]"),
    ("saha", r"in[sş]aat\s+sahas[ıi]"),
    ("yapi", r"yap[ıi]\s+hakk[ıi]nda"),
    ("mevcut", r"mevcut\s+zemin\s+ara[sş]t"),
    ("ilave", r"ilave\s+zemin\s+ara[sş]t"),
    ("profil", r"idealize\s+zemin|yeralt[ıi]\s+suyu"),
    ("parametre", r"geoteknik\s+tasar[ıi]m\s+param"),
    ("deprem", r"\bdepremsellik\b"),
    ("tasima", r"ta[sş][ıi]ma\s+g[uü]c"),
    ("oturma", r"\boturma\b"),
    ("derin", r"derin\s+temel"),
    ("iyilestirme", r"zemin\s+iyile[sş]tir"),
    ("temel_oneri", r"[oö]nerilen\s+temel"),
    ("iksa", r"\biksa\b|kaz[ıi]\s+destek"),
    ("sonuc", r"sonu[cç]\s+ve\s+[oö]neri"),
    ("kaynak", r"yararlan[ıi]lan\s+kaynak"),
    ("ekler", r"\bekler\b"),
]


def _metin_cikar(yol: Path) -> str:
    parcalar = []
    try:
        import pdfplumber
        with pdfplumber.open(str(yol)) as pdf:
            for sayfa in pdf.pages:
                parcalar.append(sayfa.extract_text() or "")
                for tablo in sayfa.extract_tables() or []:
                    for satir in tablo:
                        parcalar.append(" | ".join(h or "" for h in satir))
    except Exception:
        parcalar = []
    if not any(p.strip() for p in parcalar):
        import pymupdf
        doc = pymupdf.open(str(yol))
        parcalar = [sayfa.get_text() or "" for sayfa in doc]
    return "\n".join(parcalar)


def cikar(yol: str | Path) -> dict:
    metin_ham = _metin_cikar(Path(yol))
    if not metin_ham.strip():
        raise ValueError(
            "PDF'den metin çıkmadı. Taranmış (görüntü) PDF desteklenmez; "
            "metin tabanlı rapor kullanın veya Excel şablonunu elle doldurun."
        )
    veri = {
        "proje": {}, "temel": {}, "oturma": {}, "zemin_sinifi": {}, "yatak": {},
        "bolumler": [], "pdf_bulgular": [],
    }
    for anahtar, desen, hedef in _DESENLER:
        eslesme = re.search(desen, metin_ham, flags=re.IGNORECASE)
        if not eslesme:
            continue
        ham = eslesme.group(1)
        deger = ham if anahtar == "zemin_sinifi_rapor" else sayi(ham)
        if deger is None:
            deger = ham
        veri[hedef][anahtar] = deger
        if anahtar == "zemin_sinifi_rapor":
            veri["zemin_sinifi"]["rapor_sinif"] = str(deger).upper()
        bas, bit = max(0, eslesme.start() - 40), min(len(metin_ham), eslesme.end() + 40)
        veri["pdf_bulgular"].append({
            "anahtar": anahtar,
            "deger": deger,
            "guven": "dusuk — kontrol edin",
            "baglam": metin_ham[bas:bit].replace("\n", " "),
        })
    # Sıvılaşma FS, şev FS'den ayrı
    m_siv = re.search(
        r"s[ıi]v[ıi]la[sş]ma[^\n]{0,40}?FS\s*[:=]?\s*([0-9]+(?:[.,][0-9]+)?)",
        metin_ham, flags=re.IGNORECASE,
    )
    if m_siv:
        veri.setdefault("spt", [])
        veri["pdf_bulgular"].append({
            "anahtar": "rapor_FS",
            "deger": sayi(m_siv.group(1)),
            "guven": "dusuk — hangi derinliğe ait olduğu belirsiz",
            "baglam": m_siv.group(0),
        })
    normlu = norm(metin_ham)
    bulunan = set()
    for kod, desen in _BOLUM_DESEN:
        var = re.search(desen, normlu) is not None
        if var:
            bulunan.add(kod)
        veri["bolumler"].append({"kod": kod, "var": var})
    return veri


def sablona_yaz(pdf_yol: str | Path, excel_yol: str | Path):
    from geokontrol.io.excel import sablon_yaz
    from geokontrol.tamamlik import EK12

    veri = cikar(pdf_yol)
    # Bölüm listesini EK-12 sırasına tamamla
    var_map = {b["kod"]: b.get("var") for b in veri.get("bolumler") or []}
    veri["bolumler"] = [
        {"kod": kod, "baslik": ad, "var": bool(var_map.get(kod))}
        for kod, ad, _k in EK12
    ]
    sarilar = set()
    for bulgu in veri.get("pdf_bulgular") or []:
        sarilar.add(bulgu["anahtar"])
    sablon_yaz(excel_yol, veri, sarilar=sarilar)
    return veri
