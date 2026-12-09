"""Tesseract arama sırası. Gerçek kurulum gerekmez."""

from __future__ import annotations

import os

from verisonuc.ayarlar import tesseract_kaydet
from verisonuc.ocr_motor import _KURULUM, tesseract_bul, tesseract_durum, tesseract_exe


def _exe(klasor):
    klasor.mkdir(parents=True, exist_ok=True)
    yol = klasor / "tesseract.exe"
    yol.write_text("x", encoding="utf-8")
    return yol


def _ortam(tmp_path):
    return {
        "APPDATA": str(tmp_path / "app"),
        "LOCALAPPDATA": str(tmp_path / "local"),
        "ProgramFiles": str(tmp_path / "pf"),
        "ProgramFiles(x86)": str(tmp_path / "pf86"),
        "TESSERACT_CMD": "",
    }


def test_kayitli_ayar_once_gelir(tmp_path):
    ortam = _ortam(tmp_path)
    kayit = _exe(tmp_path / "secilen")
    tesseract_kaydet(str(kayit), ortam)
    _exe(tmp_path / "env")
    ortam["TESSERACT_CMD"] = str(tmp_path / "env" / "tesseract.exe")
    yerel = _exe(tmp_path / "local" / "Tesseract-OCR")
    assert tesseract_bul(ortam, which=lambda _ad: str(yerel), kayitci=lambda: None) == str(kayit)


def test_kayit_yoksa_ortam_degiskeni(tmp_path):
    ortam = _ortam(tmp_path)
    tesseract_kaydet(str(tmp_path / "yok" / "tesseract.exe"), ortam)
    env_exe = _exe(tmp_path / "env")
    ortam["TESSERACT_CMD"] = str(env_exe)
    assert tesseract_bul(ortam, which=lambda _ad: None, kayitci=lambda: None) == str(env_exe)


def test_sonra_path_sonra_appdata(tmp_path):
    ortam = _ortam(tmp_path)
    yolda = _exe(tmp_path / "path")
    yerel = _exe(tmp_path / "local" / "Tesseract-OCR")
    assert tesseract_bul(ortam, which=lambda _ad: str(yolda), kayitci=lambda: None) == str(yolda)
    assert tesseract_bul(ortam, which=lambda _ad: None, kayitci=lambda: None) == str(yerel)


def test_program_files_sonra_kayit_defteri(tmp_path):
    ortam = _ortam(tmp_path)
    pf = _exe(tmp_path / "pf" / "Tesseract-OCR")
    pf86 = _exe(tmp_path / "pf86" / "Tesseract-OCR")
    reg = _exe(tmp_path / "reg")
    cagrildi = {"n": 0}

    def kayitci():
        cagrildi["n"] += 1
        return str(reg)

    assert tesseract_bul(ortam, which=lambda _ad: None, kayitci=kayitci) == str(pf)
    assert cagrildi["n"] == 0
    pf.unlink()
    assert tesseract_bul(ortam, which=lambda _ad: None, kayitci=kayitci) == str(pf86)
    pf86.unlink()
    assert tesseract_bul(ortam, which=lambda _ad: None, kayitci=kayitci) == str(reg)
    assert cagrildi["n"] == 1


def test_kayit_defteri_hata_yutulur(tmp_path):
    ortam = _ortam(tmp_path)

    def patlat():
        raise OSError("kayıt yok")

    assert tesseract_bul(ortam, which=lambda _ad: None, kayitci=patlat) is None


def test_tessdata_prefix_exe_yaninda(tmp_path, monkeypatch):
    exe = _exe(tmp_path / "Tesseract-OCR")
    (exe.parent / "tessdata").mkdir()
    monkeypatch.delenv("TESSDATA_PREFIX", raising=False)
    monkeypatch.setenv("TESSERACT_CMD", str(exe))
    monkeypatch.setenv("APPDATA", str(tmp_path / "bos-app"))
    monkeypatch.setattr("verisonuc.ocr_motor.shutil.which", lambda *_a, **_k: None)
    bulunan = tesseract_exe()
    assert bulunan == str(exe)
    assert os.environ["TESSDATA_PREFIX"] == str(exe.parent)


def test_tessdata_prefix_kullaniciyi_ezmez(tmp_path, monkeypatch):
    exe = _exe(tmp_path / "Tesseract-OCR")
    (exe.parent / "tessdata").mkdir()
    monkeypatch.setenv("TESSDATA_PREFIX", "C:/ozel/tessdata")
    monkeypatch.setenv("TESSERACT_CMD", str(exe))
    monkeypatch.setenv("APPDATA", str(tmp_path / "bos-app"))
    monkeypatch.setattr("verisonuc.ocr_motor.shutil.which", lambda *_a, **_k: None)
    tesseract_exe()
    assert os.environ["TESSDATA_PREFIX"] == "C:/ozel/tessdata"


def test_tur_yok_mesaji(monkeypatch):
    monkeypatch.setattr("verisonuc.ocr_motor.tesseract_exe", lambda: "C:/kurulum/tesseract.exe")
    monkeypatch.setattr("verisonuc.ocr_motor._diller", lambda _exe: {"eng", "osd"})
    durum, metin = tesseract_durum()
    assert durum == "tur_yok"
    assert "Turkish" in metin
    assert "tesseract.exe" in metin


def test_bulunamadi_metni_appdata_yolunu_soyler():
    assert "AppData\\Local\\Tesseract-OCR" in _KURULUM


def test_gui_tesseract_dugmesi():
    import inspect
    import verisonuc.gui as gui
    kaynak = inspect.getsource(gui)
    assert "Tesseract'ı Göster..." in kaynak
    assert "Ayarlar" in kaynak
