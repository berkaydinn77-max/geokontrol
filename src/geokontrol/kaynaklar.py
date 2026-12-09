"""Kontrol → esas kaynak eşlemesi. README tablosu ile aynı kodlar."""

from __future__ import annotations

# Her kayıt: kod, kontrol adı, esas kaynak, boşlukta kullanılan yedek, karşılaştırma.
TABLO: list[dict[str, str]] = [
    {
        "kod": "tasima_nk",
        "kontrol": "Taşıma gücü katsayıları Nc, Nq, Nγ",
        "esas": "TBDY 2018 Denk. (16.8b)",
        "yedek": "TS EN 1997-1:2004 Ek D (aynı Nγ = 2(Nq−1)tanφ′)",
        "karsilastirma": "Terzaghi (1943), Meyerhof (1963), Hansen (1970), Vesic (1973)",
    },
    {
        "kod": "tasima_sekil",
        "kontrol": "Şekil ve yük eğikliği katsayıları",
        "esas": "TBDY 2018 Madde 16.8.3.2 (sayı vermez, genel kabul görmüş bağıntı)",
        "yedek": "TS EN 1997-1 Ek D şekil ve eğiklik katsayıları",
        "karsilastirma": "Meyerhof / Hansen / Vesic şekil-derinlik-eğiklik",
    },
    {
        "kod": "tasima_derinlik",
        "kontrol": "Derinlik katsayısı",
        "esas": "TBDY sayı vermez; Ek D derinlik katsayısı içermez",
        "yedek": "Esas modelde dc = dq = dγ = 1 (muhafazakâr)",
        "karsilastirma": "Meyerhof ve Hansen derinlik katsayıları",
    },
    {
        "kod": "tasima_qt",
        "kontrol": "Tasarım taşıma direnci qo ≤ qk / γRv",
        "esas": "TBDY Denk. (16.6), (16.7), Tablo 16.2 γRv = 1,4",
        "yedek": "TS EN 1997-1 Ek A Set R2 sayısal olarak aynı (TY2)",
        "karsilastirma": "Ek A Tasarım Yaklaşımı 1 ve 3 (bilgi)",
    },
    {
        "kod": "tasima_kayma",
        "kontrol": "Yatay kayma",
        "esas": "TBDY 16.8.4, Tablo 16.2 ve 16.3, Denk. (16.9)–(16.12); pasif payı en çok %30 (16.7.3.3)",
        "yedek": "TS EN 1997-1 Madde 6.5.3",
        "karsilastirma": "—",
    },
    {
        "kod": "bag_kirisi",
        "kontrol": "Temel bağ kirişi eksenel kuvveti ve enkesit",
        "esas": "TBDY 16.8.5, Denk. (16.13)",
        "yedek": "—",
        "karsilastirma": "—",
    },
    {
        "kod": "oturma_elastik",
        "kontrol": "Ani / elastik oturma",
        "esas": "TBDY 16.8.3.4 yer değiştirme sınırı ister, formül vermez",
        "yedek": "TS EN 1997-1 Madde 6.6.2 (elastisite teorisi)",
        "karsilastirma": "—",
    },
    {
        "kod": "oturma_kons",
        "kontrol": "Konsolidasyon oturması",
        "esas": "TBDY 16.8.3.4",
        "yedek": "TS EN 1997-1 Madde 6.6.2; tek boyutlu Cc–Cr formülü yönetmelikte numaralı değildir",
        "karsilastirma": "—",
    },
    {
        "kod": "gerilme",
        "kontrol": "Gerilme artışı (Boussinesq, 2:1)",
        "esas": "Zorunlu denklem yok",
        "yedek": "Boussinesq: EC7 §6.6.2 elastisite. 2:1 yaklaşık yöntemdir, EC7 denklemi değildir",
        "karsilastirma": "—",
    },
    {
        "kod": "burland",
        "kontrol": "SPT ile kum oturması",
        "esas": "TBDY ve EC7 bu ampirik yöntemi zorunlu tutmaz",
        "yedek": "—",
        "karsilastirma": "Burland ve Burbidge (1985)",
    },
    {
        "kod": "sivilasma",
        "kontrol": "SPT ile sıvılaşma tetiklemesi, FS ≥ 1,10",
        "esas": "TBDY 16.6 ve EK 16B, Denk. (16.3), (16B.1)–(16B.6)",
        "yedek": "—",
        "karsilastirma": "Youd vd. (2001); Idriss ve Boulanger (2014)",
    },
    {
        "kod": "zemin_sinifi",
        "kontrol": "Yerel zemin sınıfı ZA–ZF",
        "esas": "TBDY Tablo 16.1, Denk. (16.2), Madde 16.4",
        "yedek": "—",
        "karsilastirma": "—",
    },
    {
        "kod": "yatak",
        "kontrol": "Yatak katsayısı ks",
        "esas": "TBDY ve EC7 zorunlu bir ks formülü vermez",
        "yedek": "—",
        "karsilastirma": "ks = q/s tanım tutarlılığı; Bowles; Vesic",
    },
    {
        "kod": "sev_bishop",
        "kontrol": "Dairesel şev, Bishop sadeleştirilmiş, γRk ≥ 1,10",
        "esas": "TBDY 16.13, Denk. (16.28), (16.30)–(16.32), Madde 16.13.11(c)",
        "yedek": "TS EN 1997-1 Madde 11.5 genel stabilite (yöntem dayatmaz)",
        "karsilastirma": "Fellenius (ordinary) dilim yöntemi",
    },
    {
        "kod": "sev_sonsuz",
        "kontrol": "Sonsuz şev",
        "esas": "TBDY 16.13 limit dengeye izin verir, sonsuz şev denklemini yazmaz",
        "yedek": "TS EN 1997-1 Madde 11.5 kapsamında bir limit denge modeli",
        "karsilastirma": "Klasik sonsuz şev denklemi",
    },
    {
        "kod": "istinat",
        "kontrol": "Dayanma yapısı kh, kv, Mononobe-Okabe, devrilme ≥ 1,3",
        "esas": "TBDY 16.12, Denk. (16.21)–(16.26), Tablo 16.7",
        "yedek": "TS EN 1997-1 Madde 9 ve Ek C (statik Coulomb)",
        "karsilastirma": "—",
    },
    {
        "kod": "kazi_kategori",
        "kontrol": "Kazı destek kategorisi ve yanal deplasman sınırı",
        "esas": "Kazı Destek Yapıları Tasarım ve Uygulama Esasları Tablo 1.1, md. 2.12.7–2.12.10 (RG 18.12.2022/32047)",
        "yedek": "Planlı Alanlar İmar Yönetmeliği md. 5/32 atfı",
        "karsilastirma": "—",
    },
    {
        "kod": "kazi_sev",
        "kontrol": "Şevli kazı koşulları",
        "esas": "KDYY Madde 2 şevli kazıyı kapsam dışı bırakır",
        "yedek": "2018/10 sayılı Genelge §2 (yürürlük notu ile, bilgi/uyarı)",
        "karsilastirma": "—",
    },
    {
        "kod": "tamamlik",
        "kontrol": "Rapor bölümleri ve sondaj sayısı",
        "esas": "Tebliğ RG 09.03.2019/30709 EK-12; TBDY EK 16A.1.2 ve 16A.1.4",
        "yedek": "Tebliğ, TS EN ISO 22475-1 örneklemeye atıf yapar",
        "karsilastirma": "—",
    },
    {
        "kod": "kazik",
        "kontrol": "Kazık tasarım direnci katsayıları",
        "esas": "TBDY Tablo 16.4, Denk. (16.14)–(16.15)",
        "yedek": "Birim çevre sürtünmesi hesaplanmaz; karakteristik değer kullanıcıdandır",
        "karsilastirma": "—",
    },
]


def markdown_tablo() -> str:
    bas = (
        "| Kontrol | Esas kaynak | TBDY/EC7 boşluğunda | Ek karşılaştırma |\n"
        "| --- | --- | --- | --- |\n"
    )
    satirlar = []
    for k in TABLO:
        satirlar.append(
            f"| {k['kontrol']} | {k['esas']} | {k['yedek']} | {k['karsilastirma']} |"
        )
    return bas + "\n".join(satirlar) + "\n"
