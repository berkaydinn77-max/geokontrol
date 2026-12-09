"""ZeminProfil3D sekmesi. VeriSonuç penceresinin son sekmesine konur.

Bu modül tkinter yükler. VeriSonuç, profil ilk gerekene kadar import etmemelidir.
"""

from __future__ import annotations

from pathlib import Path

from tkinter import ttk


class ProfilSekmesi(ttk.Frame):
    """Son sekme. 3B tuval ve yan paneller bu çerçevenin içindedir.

    Örnek::

        sekme = ProfilSekmesi(defter)
        defter.add(sekme, text="3B Profil")
        sekme.yukle_sonuc(rapor)
    """

    def __init__(self, parent, **kwargs):
        import tkinter as tk
        from tkinter import filedialog, messagebox

        super().__init__(parent, **kwargs)
        self.cerceve = self
        from zeminprofil3d.gui import Arayuz

        self.panel = Arayuz(tk, ttk, filedialog, messagebox, cerceve=self)

    def yukle_sonuc(self, sonuc) -> None:
        self.panel.yukle_sonuc(sonuc)

    def yukle_excel(self, yol) -> None:
        self.panel.yukle_excel(Path(yol))

    def temizle(self) -> None:
        self.panel.temizle()
