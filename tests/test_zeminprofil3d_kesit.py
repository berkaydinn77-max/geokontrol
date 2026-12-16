"""Kesit hattı kullanıcının sırasıdır. SPT-N ve tabaka uydurulmaz."""

from matplotlib.figure import Figure

from zeminprofil3d.cizim import kesit_ciz, spt_n_yazisi
from zeminprofil3d.sahne import sahne_hazirla
from zeminprofil3d.schema import Deney, Saha, Secenek, Sondaj, Tabaka


def _saha() -> Saha:
    return Saha(
        sondajlar=[
            Sondaj("SK-1", y_dogu=0, x_kuzey=0, kot_m=100, derinlik_m=12),
            Sondaj("SK-2", y_dogu=20, x_kuzey=0, kot_m=98, derinlik_m=10),
        ],
        tabakalar=[
            Tabaka("SK-1", 0, 4, "Kil", "CL"),
            Tabaka("SK-1", 4, 12, "Kum", "SM"),
        ],
        deneyler=[
            Deney("SK-1", "SPT", 3, parametreler={"N": 8}),
            Deney("SK-1", "SPT", 6, parametreler={"N": 14}, supheli_alanlar=["N"], supheli=True),
            Deney("SK-2", "SPT", 4.5, parametreler={"Red": "50/12"}),
        ],
    )


def test_spt_n_yazisi_reddi_sayiya_cevirmez():
    red = Deney("SK-2", "SPT", 4.5, parametreler={"Red": "50/12"})
    assert spt_n_yazisi(red) == ("50/12", True)
    sup = Deney("SK-1", "SPT", 6, parametreler={"N": 14}, supheli_alanlar=["N"])
    assert spt_n_yazisi(sup)[0].startswith("?")
    bos = Deney("SK-1", "SPT", 2, parametreler={"N60": 20})
    assert spt_n_yazisi(bos) is None


def test_ret_evet_50_bolu_2_olur():
    """veri_raporu_2 s.34 SK-2 1,50 m: ret «evet», darbe 50, ilerleme 2 cm."""
    from verisonuc.modeller import Deger, Kayit, Rapor

    from zeminprofil3d.bellek import saha_sonuctan

    def deger(alan, sayi, neden="", supheli=False, guven=90):
        return Deger(alan, sayi, "", 34, str(sayi), guven, supheli, neden)

    kayit = Kayit(
        "spt", "SK-2", 1.5, None, "SPT-1", 34,
        {
            "n15_1": deger("n15_1", 10),
            "ret": deger("ret", "evet", "İlerleme tamamlanmadan ret."),
            "ret_darbe": deger("ret_darbe", 50),
            "ret_cm": deger("ret_cm", 2),
            "n60": deger("n60", 1.5),
            "n_esdeger": deger("n_esdeger", 750, "Türetilmiş eşdeğer N. Ölçülen N değildir.", True, 80),
        },
        "ocr",
    )
    diger = [
        Kayit("spt", "SK-2", 3.0, None, None, 34, {"n15_1": deger("n15_1", 1), "n15_2": deger("n15_2", 1), "n15_3": deger("n15_3", 1), "n": deger("n", 2)}, "ocr"),
        Kayit("spt", "SK-2", 4.5, None, None, 34, {"n": deger("n", 14)}, "ocr"),
        Kayit("spt", "SK-2", 6.0, None, None, 34, {"n": deger("n", 27)}, "ocr"),
    ]
    rapor = Rapor("veri_raporu_2", 224, 1, 224, {}, [kayit, *diger], [], [], [], "tesseract")
    saha = saha_sonuctan(rapor)
    saha.sondajlar = [
        Sondaj("SK-1", y_dogu=0, x_kuzey=0, kot_m=10, derinlik_m=21),
        Sondaj("SK-2", y_dogu=15, x_kuzey=0, kot_m=10, derinlik_m=21),
    ]
    ret = next(d for d in saha.deneyler if d.sondaj == "SK-2" and d.derinlik_m == 1.5)
    assert spt_n_yazisi(ret)[0] == "50/2"
    sahne = sahne_hazirla(saha, Secenek(), n=6)
    fig = Figure()
    bilgi = kesit_ciz(fig, sahne, ["SK-1", "SK-2"], Secenek())
    yazilar = [t.get_text() for t in fig.axes[0].texts]
    assert "50/2" in yazilar
    assert "evet" not in yazilar
    assert "750" not in yazilar
    assert "2" in yazilar and "14" in yazilar and "27" in yazilar
    assert all("1,5" not in y and "11,9" not in y for y in yazilar)


def test_kesit_tabaka_ve_spt_kuyuda_kalir():
    sahne = sahne_hazirla(_saha(), Secenek(), n=6)
    fig = Figure()
    bilgi = kesit_ciz(fig, sahne, ["SK-1", "SK-2"], Secenek())
    metin = " ".join(b.metin for b in bilgi)
    assert "SPT-N" in metin and "8" in metin and "50/12" in metin
    assert "CL" in metin and "SK-2" not in metin.split("CL")[0] or "SK-1" in metin
    yazilar = [t.get_text() for t in fig.axes[0].texts]
    assert any(y.strip() in {"8", "? 14"} or y.startswith("?") for y in yazilar)
    assert any("50/12" in y for y in yazilar)
    assert "TBDY 2018" in fig.axes[0].get_xlabel()


def test_kesit_hatti_sekmenin_icinde():
    import tkinter as tk
    from tkinter import ttk

    from zeminprofil3d.ornek import ornek_saha
    from zeminprofil3d.sekme import ProfilSekmesi

    pencere = tk.Tk()
    try:
        pencere.geometry("1280x800+8+8")
        defter = ttk.Notebook(pencere)
        defter.pack(fill="both", expand=True)
        sekme = ProfilSekmesi(defter)
        sekme.panel.messagebox.showwarning = lambda *a, **k: None
        sekme.panel.messagebox.showerror = lambda *a, **k: None
        defter.add(sekme, text="3B Profil")
        sekme.yukle_sonuc(ornek_saha())
        for _ in range(40):
            pencere.update()
            if sekme.panel._sahne is not None and not sekme.panel._mesgul:
                break
            pencere.after(100)
        assert sekme.panel._sahne is not None
        once = len(pencere.winfo_children())
        sekme.panel._kesit_goster()
        pencere.update()
        assert len([w for w in pencere.winfo_children() if isinstance(w, tk.Toplevel)]) == 0
        assert sekme.panel.kesit_liste.size() >= 2
        sekme.panel.kesit_liste.selection_set(0)
        sekme.panel._kesit_tasi(1)
        sekme.panel._kesit_uygula()
        pencere.update()
        assert sekme.panel._kesit_sira[0] != "SK-1" or sekme.panel.kesit_liste.get(0) == sekme.panel._kesit_sira[0]
        assert "TBDY 2018" in sekme.panel.figur["kesit"].axes[0].get_xlabel()
        assert len(pencere.winfo_children()) == once
    finally:
        pencere.destroy()
