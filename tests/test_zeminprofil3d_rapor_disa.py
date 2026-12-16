"""3B ve kesit, rapora konacak PNG ve PDF. Yeni sayı üretilmez."""

from matplotlib.figure import Figure

from zeminprofil3d.cizim import rapor_pdf_yaz, rapor_png_yaz
from zeminprofil3d.sahne import sahne_hazirla
from zeminprofil3d.schema import Deney, Saha, Secenek, Sondaj, Tabaka


def _saha() -> Saha:
    return Saha(
        proje_adi="Kesit raporu",
        sondajlar=[
            Sondaj("SK-1", y_dogu=0, x_kuzey=0, kot_m=100, derinlik_m=12),
            Sondaj("SK-2", y_dogu=20, x_kuzey=0, kot_m=98, derinlik_m=21),
        ],
        tabakalar=[Tabaka("SK-1", 0, 4, "Kil", "CL")],
        deneyler=[
            Deney("SK-2", "SPT", 1.5, parametreler={
                "Red": "evet", "Ret darbe": 50, "Ret ilerleme": 2,
                "N60": 1.5, "Eşdeğer N (türetilmiş)": 750,
            }),
            Deney("SK-1", "SPT", 3, parametreler={"N": 8}, supheli_alanlar=["N"], supheli=True),
        ],
    )


def test_png_ve_pdf_ekrandaki_degerleri_yazar(tmp_path):
    sahne = sahne_hazirla(_saha(), Secenek(), n=6)
    png3 = tmp_path / "ucb.png"
    pngk = tmp_path / "kesit.png"
    pdf = tmp_path / "rapor.pdf"
    rapor_png_yaz(sahne, Secenek(), ["SK-1", "SK-2"], png3, pngk)
    rapor_pdf_yaz(sahne, Secenek(), ["SK-1", "SK-2"], pdf)
    assert png3.stat().st_size > 10_000
    assert pngk.stat().st_size > 10_000
    import pymupdf

    belge = pymupdf.open(pdf)
    assert belge.page_count == 2
    metin = belge[0].get_text() + "\n" + belge[1].get_text()
    assert "SK-1" in metin and "SK-2" in metin
    assert "50/2" in metin
    assert "750" not in metin
    assert "evet" not in metin.lower()
    assert "?" in metin
