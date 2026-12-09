"""Pencerenin çağırdığı kontrol ve güncelleme. Tkinter açılmaz."""

import shutil
import subprocess
import sys
from pathlib import Path

import pytest

from geokontrol.calistir import (
    DURUM_SIRASI,
    KontrolHatasi,
    bos_sablon,
    depo_koku,
    dosyalari_ayir,
    git_yolu,
    guncelle,
    kontrol_calistir,
    python_komutu,
    rapor_yollari,
    yol_temizle,
)
from geokontrol.io.excel import sablon_yaz
from geokontrol.ornek import ornek_veri
from geokontrol.sonuc import (
    DURUM_BILGI,
    DURUM_GECTI,
    DURUM_KALDI,
    DURUM_UYARI,
    Kalem,
)


def _bilgi_kalemi() -> Kalem:
    return Kalem(
        modul="Deneme",
        kod="bilgi",
        ad="örnek",
        hesap=None,
        rapor=None,
        fark=None,
        fark_yuzde=None,
        tolerans="—",
        durum=DURUM_BILGI,
        formul="—",
        kaynak="—",
        kaynak_turu="yonetmelik",
        esas=False,
        ara={},
        varsayimlar=[],
        not_="",
        birim="—",
    )


def test_durum_sirasi_raporla_ayni():
    assert DURUM_SIRASI == (DURUM_GECTI, DURUM_UYARI, DURUM_KALDI, DURUM_BILGI)
    assert DURUM_GECTI == "GEÇTİ (PASS)"
    assert DURUM_UYARI == "UYARI (WARNING)"
    assert DURUM_KALDI == "KALDI (FAIL)"
    assert DURUM_BILGI == "BİLGİ"


def test_yol_temizle_ve_dosya_ayirma():
    assert yol_temizle('  "C:\\rapor.pdf"  ') == "C:\\rapor.pdf"
    assert yol_temizle("{C:/rapor.pdf}") == "C:/rapor.pdf"
    assert yol_temizle("file:///C:/Users/a/rapor.pdf") == "C:/Users/a/rapor.pdf"
    pdf, excel, uyarilar = dosyalari_ayir(
        ["rapor.pdf", "veri.xlsx", "eski.xls", "not.txt"]
    )
    assert pdf == "rapor.pdf"
    assert excel is None
    assert any(".xls" in u for u in uyarilar)
    assert any("not.txt" in u for u in uyarilar)
    pdf, excel, uyarilar = dosyalari_ayir(["veri.xlsx"])
    assert pdf is None and excel == "veri.xlsx" and uyarilar == []


def test_rapor_yollari_girdiyi_ezmez(tmp_path):
    girdi = tmp_path / "kontrol.xlsx"
    girdi.write_bytes(b"x")
    html, excel, pdf = rapor_yollari(tmp_path, girdi)
    assert html.name == "kontrol.html"
    assert excel.name == "kontrol_rapor.xlsx"
    assert pdf.name == "kontrol.pdf"
    assert excel.resolve() != girdi.resolve()


def test_girdi_yoksa_turkce_hata():
    with pytest.raises(KontrolHatasi) as yakalanan:
        kontrol_calistir()
    assert "PDF" in yakalanan.value.mesaj
    assert "Excel" in yakalanan.value.mesaj


def test_olmayan_dosya(tmp_path):
    with pytest.raises(KontrolHatasi) as yakalanan:
        kontrol_calistir(excel_veri=tmp_path / "yok.xlsx")
    assert "bulunamadı" in yakalanan.value.mesaj


def test_pdf_modu_sablon_ve_ozet(tmp_path, monkeypatch):
    pdf = tmp_path / "rapor.pdf"
    pdf.write_bytes(b"%PDF-1.4\n")
    sablon = tmp_path / "alt" / "doldurulmus.xlsx"

    def sahte_oku(yol, ocr=False):
        assert Path(yol) == pdf
        assert ocr is False
        return {"proje": {"proje_adi": "Deneme parseli"}, "temel": {}}

    def sahte_kontrol(veri):
        assert veri["proje"]["proje_adi"] == "Deneme parseli"
        return [_bilgi_kalemi()]

    monkeypatch.setattr("geokontrol.calistir.oku_geoteknik", sahte_oku)
    monkeypatch.setattr("geokontrol.calistir.kontrol_et", sahte_kontrol)
    adimlar = []
    sonuc = kontrol_calistir(
        pdf=pdf,
        sablon=sablon,
        ilerleme=adimlar.append,
    )
    assert sonuc.html == tmp_path / "kontrol.html"
    assert sonuc.excel == tmp_path / "kontrol.xlsx"
    assert sonuc.pdf == tmp_path / "kontrol.pdf"
    assert sonuc.html.is_file() and sonuc.excel.is_file() and sonuc.pdf.is_file()
    assert sablon.is_file()
    assert "Deneme parseli" in sonuc.html.read_text(encoding="utf-8")
    assert sonuc.ozet[DURUM_BILGI] == 1
    assert sonuc.kod == 0
    assert sonuc.adimlar == adimlar
    assert any(str(sonuc.html) in adim for adim in adimlar)
    assert adimlar[-1].startswith("Bitti. GEÇTİ (PASS):")


def test_excel_kontrolu_rapor_kategorileri(tmp_path):
    xlsx = tmp_path / "veri.xlsx"
    sablon_yaz(xlsx, ornek_veri())
    hedef = tmp_path / "cikti"
    sonuc = kontrol_calistir(excel_veri=xlsx, cikti_klasoru=hedef)
    assert sonuc.klasor == hedef
    assert sonuc.html == hedef / "kontrol.html"
    assert sonuc.html.is_file()
    assert xlsx.is_file() and xlsx.stat().st_size > 100
    assert sum(sonuc.ozet[d] for d in DURUM_SIRASI) >= 1
    metin = sonuc.html.read_text(encoding="utf-8")
    for durum, adet in sonuc.ozet.items():
        if adet and durum in DURUM_SIRASI:
            assert durum in metin
    assert sonuc.kod == (2 if sonuc.ozet[DURUM_KALDI] else 0)


def test_bos_sablon(tmp_path):
    yol = bos_sablon(tmp_path / "sablon.xlsx")
    assert yol.is_file()
    from openpyxl import load_workbook

    wb = load_workbook(yol)
    assert "Kullanim" in wb.sheetnames
    assert "Proje" in wb.sheetnames


def test_python_varken_py_cagrilmaz(monkeypatch):
    gorulen = []

    def sahte(cmd, **kwargs):
        gorulen.append(list(cmd))

        class R:
            returncode = 0 if list(cmd)[:1] == ["python"] else 1

        return R()

    monkeypatch.setattr("geokontrol.calistir.subprocess.run", sahte)
    assert python_komutu() == ["python"]
    assert gorulen == [["python", "--version"]]


def test_py_yalnizca_python_yoksa(monkeypatch):
    gorulen = []

    def sahte(cmd, **kwargs):
        gorulen.append(list(cmd))

        class R:
            returncode = 0 if list(cmd)[:2] == ["py", "-3.13"] else 1

        return R()

    monkeypatch.setattr("geokontrol.calistir.subprocess.run", sahte)
    assert python_komutu() == ["py", "-3.13"]
    assert gorulen == [["python", "--version"], ["py", "-3.13", "--version"]]


def test_python_ve_py_yoksa_calisan_yorumlayici(monkeypatch):
    def sahte(cmd, **kwargs):
        class R:
            returncode = 1

        return R()

    monkeypatch.setattr("geokontrol.calistir.subprocess.run", sahte)
    monkeypatch.setattr(sys, "executable", r"C:\Users\a\python.exe")
    assert python_komutu() == [r"C:\Users\a\python.exe"]


def test_git_where(monkeypatch):
    monkeypatch.setattr(sys, "platform", "win32")

    def sahte(cmd, **kwargs):
        assert cmd[0] == "where"

        class R:
            returncode = 0
            stdout = "C:\\Program Files\\Git\\cmd\\git.exe\r\n"
            stderr = ""

        return R()

    monkeypatch.setattr("geokontrol.calistir.subprocess.run", sahte)
    assert git_yolu() == "C:\\Program Files\\Git\\cmd\\git.exe"


def test_git_where_yoksa_program_files(monkeypatch, tmp_path):
    monkeypatch.setattr(sys, "platform", "win32")
    git = tmp_path / "Git" / "cmd" / "git.exe"
    git.parent.mkdir(parents=True)
    git.write_bytes(b"MZ")
    monkeypatch.setenv("ProgramFiles", str(tmp_path))

    def sahte(cmd, **kwargs):
        class R:
            returncode = 1
            stdout = ""
            stderr = ""

        return R()

    monkeypatch.setattr("geokontrol.calistir.subprocess.run", sahte)
    assert git_yolu() == str(git)


def test_guncelle_pull_ve_pip(monkeypatch, tmp_path):
    (tmp_path / ".git").mkdir()
    (tmp_path / "pyproject.toml").write_text("[project]\nname='x'\n", encoding="utf-8")
    komutlar = []

    monkeypatch.setattr("geokontrol.calistir.git_yolu", lambda: "/usr/bin/git")
    monkeypatch.setattr("geokontrol.calistir.python_komutu", lambda: ["python"])

    def sahte(cmd, **kwargs):
        komutlar.append((list(cmd), kwargs.get("cwd")))

        class R:
            returncode = 0
            stdout = "Already up to date.\n"
            stderr = ""

        return R()

    monkeypatch.setattr("geokontrol.calistir.subprocess.run", sahte)
    adimlar = []
    sonuc = guncelle(tmp_path, ilerleme=adimlar.append)
    assert sonuc.tamam
    assert "yeniden açın" in sonuc.mesaj
    assert komutlar[0][0] == ["/usr/bin/git", "pull", "--ff-only", "origin", "main"]
    assert komutlar[1][0] == ["python", "-m", "pip", "install", "-e", ".", "-q"]
    assert komutlar[0][1] == str(tmp_path)
    assert adimlar


def test_guncelle_git_yok(monkeypatch, tmp_path):
    (tmp_path / ".git").mkdir()
    (tmp_path / "pyproject.toml").write_text("x", encoding="utf-8")
    monkeypatch.setattr("geokontrol.calistir.git_yolu", lambda: None)

    def sahte(*_a, **_k):
        raise AssertionError("git yokken komut çalışmamalı")

    monkeypatch.setattr("geokontrol.calistir.subprocess.run", sahte)
    sonuc = guncelle(tmp_path)
    assert sonuc.tamam is False
    assert "Git" in sonuc.mesaj


def test_gui_yardim_tkinter_yuklemez():
    onceden = "tkinter" in sys.modules
    from geokontrol.gui import main

    with pytest.raises(SystemExit) as yakalanan:
        main(["--help"])
    assert yakalanan.value.code == 0
    if not onceden:
        assert "tkinter" not in sys.modules


def test_arayuz_komutu_yardim():
    from geokontrol.cli import main

    with pytest.raises(SystemExit) as yakalanan:
        main(["arayuz", "--help"])
    assert yakalanan.value.code == 0


def test_depo_betikleri_ve_lisans():
    kok = depo_koku()
    assert kok is not None
    toml = (kok / "pyproject.toml").read_text(encoding="utf-8")
    assert 'license = "MIT"' in toml
    assert "license = { text" not in toml
    assert 'geokontrol-arayuz = "geokontrol.gui:main"' in toml
    arayuz = (kok / "arayuz.bat").read_text(encoding="utf-8-sig")
    assert arayuz.index("python --version") < arayuz.index("py -3.13")
    assert "pythonw" in arayuz
    assert "where git" in arayuz
    assert r"Git\cmd\git.exe" in arayuz
    kisayol = (kok / "kisayol_olustur.bat").read_text(encoding="utf-8-sig")
    assert "GeoKontrol.lnk" in kisayol
    assert "WScript.Shell" in kisayol
    assert "arayuz.bat" in kisayol
    ikon = (kok / "geokontrol.ico").read_bytes()
    assert ikon[:4] == b"\x00\x00\x01\x00"


def test_subprocess_gercek_python_py_cagirmaz(monkeypatch):
    if shutil.which("python") is None:
        pytest.skip("python komutu yok")
    gorulen = []
    gercek = subprocess.run

    def sarmal(cmd, *a, **k):
        gorulen.append(list(cmd))
        return gercek(cmd, *a, **k)

    monkeypatch.setattr("geokontrol.calistir.subprocess.run", sarmal)
    assert python_komutu()[0] == "python"
    assert all(cmd[0] != "py" for cmd in gorulen)
