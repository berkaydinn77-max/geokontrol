# 3B profil sekmesi

VeriSonuç penceresinin **son sekmesi** bu bileşendir. Ayrı ZeminProfil3D penceresi açılmaz. Bileşen, ilk ihtiyaçta kurulur; program açılışında import edilmez.

```python
def _profil(self):
    if getattr(self, "_profil", None) is None:
        from zeminprofil3d.sekme import ProfilSekmesi
        self._profil = ProfilSekmesi(self.defter)
        self.defter.add(self._profil, text="3B Profil")
    return self._profil
```

Özet bitince, sekme daha seçilmemiş olsa da: `self._profil().yukle_sonuc(self.rapor)`. Bellekteki VeriSonuç raporu gider; geçici Excel yazılmaz. Sekmeyi boşaltmak için `temizle()`, dosyadan açmak için `yukle_excel(yol)`.
