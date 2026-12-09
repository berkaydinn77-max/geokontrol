"""Pencere içi çizim ve çevrimdışı HTML."""

from matplotlib.backends.backend_agg import FigureCanvasAgg
from matplotlib.figure import Figure

from zeminprofil3d.cizim import en_yakin, kesit_ciz, kesit_sirasi, matris_ciz, profil_ciz
from zeminprofil3d.gorsel import html_kaydet
from zeminprofil3d.ornek import ornek_saha
from zeminprofil3d.sahne import sahne_hazirla
from zeminprofil3d.schema import Secenek


def _sahne():
    return sahne_hazirla(ornek_saha(), Secenek(), n=12)


def test_profil_bilgi_ve_png(tmp_path):
    sahne = _sahne()
    fig = Figure()
    FigureCanvasAgg(fig)
    bilgi = profil_ciz(fig, sahne, Secenek())
    fig.canvas.draw()
    assert any("SK-1" in b.metin and "SPT" in b.metin for b in bilgi)
    assert any("YASS" in b.metin for b in bilgi)
    assert any("MASW" in b.metin for b in bilgi)
    nokta = next(b for b in bilgi if "SPT" in b.metin)
    yakin = en_yakin(fig.axes[0], * _ekran(fig.axes[0], nokta), bilgi, piksel=30)
    assert yakin is not None and "SPT" in yakin.metin
    yol = tmp_path / "profil.png"
    fig.savefig(yol, dpi=80)
    assert yol.stat().st_size > 10_000


def test_kesit_ve_matris():
    sahne = _sahne()
    sira = kesit_sirasi(sahne)
    assert len(sira) == 6
    fig = Figure()
    bilgi = kesit_ciz(fig, sahne, sira[:3], Secenek())
    assert any("SPT" in b.metin for b in bilgi)
    fig2 = Figure()
    hucre = matris_ciz(fig2, sahne, Secenek())
    assert any("SK-1" in b.metin and "SPT" in b.metin for b in hucre)


def test_html_gomulu_ve_tarayicisiz(tmp_path):
    sahne = _sahne()
    yol = html_kaydet(sahne, tmp_path / "profil.html", Secenek())
    metin = yol.read_text(encoding="utf-8")
    assert "Plotly.newPlot" in metin
    assert "SK-1" in metin
    assert 'src="https://cdn.plot.ly' not in metin
    assert "<script" in metin
    assert yol.stat().st_size > 500_000
    assert "Düşey abartı" in metin


def _ekran(ax, bilgi):
    from mpl_toolkits.mplot3d import proj3d

    xs, ys, _ = proj3d.proj_transform(bilgi.x, bilgi.y, bilgi.z, ax.get_proj())
    return ax.transData.transform((xs, ys))
