"""Profil sekmesi bir Notebook içinde sentetik VeriSonuç sonucunu çizer."""

from pathlib import Path

import matplotlib
import pytest

matplotlib.use("TkAgg")

KOK = Path(__file__).resolve().parents[1]
PDF = KOK / "tests" / "fixtures" / "sentetik_veri_raporu.pdf"


def _tk_var() -> bool:
    try:
        import tkinter  # noqa: F401
        return True
    except Exception:
        return False


def _bekle(pencere, sekme, adim=0):
    pencere.update()
    if sekme.panel._sahne is not None and not sekme.panel._mesgul:
        return True
    if adim > 40:
        return False
    pencere.after(150, lambda: None)
    pencere.update()
    import time
    time.sleep(0.15)
    return _bekle(pencere, sekme, adim + 1)


@pytest.mark.skipif(not _tk_var(), reason="tkinter yok")
def test_sekme_sentetik_rapor(tmp_path):
    import tkinter as tk
    from tkinter import ttk

    from verisonuc.ozetle import ozetle
    from zeminprofil3d.sekme import ProfilSekmesi

    rapor, _uyari = ozetle(PDF, onbellek=False)
    pencere = tk.Tk()
    pencere.geometry("1280x820+12+12")
    defter = ttk.Notebook(pencere)
    defter.pack(fill="both", expand=True)
    once = ttk.Frame(defter)
    defter.add(once, text="Özet")
    sekme = ProfilSekmesi(defter)
    sekme.panel.messagebox.showwarning = lambda *a, **k: None
    defter.add(sekme, text="3B Profil")
    defter.select(sekme)
    sekme.yukle_sonuc(rapor)
    assert _bekle(pencere, sekme)
    nolar = [s.no for s in sekme.panel._saha.sondajlar]
    assert "SK-1" in nolar and "SK-3" in nolar
    assert any(d.supheli and d.tur == "SPT" for d in sekme.panel._saha.deneyler)
    assert sekme.panel.tuval["3b"].get_tk_widget().winfo_width() > 50
    sekme.panel._ciz()
    pencere.update()
    try:
        import subprocess
        subprocess.run(
            ["scrot", "-o", "/opt/cursor/artifacts/zeminprofil3d-sekme.png"],
            check=False,
        )
    except Exception:
        pass
    sekme.temizle()
    assert sekme.panel._saha is None
    pencere.destroy()


def test_tum_sonuclar_tablosu():
    from zeminprofil3d.bellek import saha_sonuctan

    tablo = [
        {"Deney": "spt", "Sondaj": "SK-9", "Derinlik_m": 1.5, "Parametre": "n", "Deger": 8, "Supheli": "hayır"},
        {"Deney": "spt", "Sondaj": "SK-9", "Derinlik_m": 1.5, "Parametre": "n15_1", "Deger": 2, "Supheli": "hayır"},
        {"Deney": "spt", "Sondaj": "SK-9", "Derinlik_m": 3, "Parametre": "red", "Deger": "50/12", "Supheli": "evet"},
        {"Deney": "masw", "Sondaj": "", "Derinlik_m": 0, "Derinlik_bit_m": 5, "Parametre": "vs", "Deger": 220, "Supheli": "hayır"},
        {"Deney": "hv", "Sondaj": "SK-9", "Derinlik_m": 0, "Parametre": "f0", "Deger": 1.2, "Supheli": "hayır"},
    ]
    saha = saha_sonuctan({"Tüm Sonuçlar": tablo})
    assert any(s.no == "SK-9" for s in saha.sondajlar)
    spt = [d for d in saha.deneyler if d.tur == "SPT" and d.derinlik_m == 1.5]
    assert spt and spt[0].parametreler.get("N") == 8
    assert spt[0].parametreler.get("0–15 cm") == 2
    red = [d for d in saha.deneyler if d.tur == "SPT" and d.supheli]
    assert red and "Red" in red[0].parametreler
    assert any(h.yontem == "MASW" and h.seviyeler for h in saha.jeofizik)
    assert any(d.tur == "HV" for d in saha.deneyler)
