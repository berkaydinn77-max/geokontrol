"""Windows'ta Plotly görünümünü program penceresinin içine yerleştirir.

WebView2 (pywebview) ayrı bir Python sürecindedir. Başarılı olursa pencere
tutamacı sekmenin çerçevesine alınır. Linux'ta ve hata durumunda False döner;
asıl çizim matplotlib ile pencerede kalır.
"""

from __future__ import annotations

import os
import subprocess
import sys
import tempfile
import threading
from pathlib import Path


class WebGorunum:
    def __init__(self) -> None:
        self.surec: subprocess.Popen | None = None
        self.hwnd: int | None = None
        self._nesil = 0

    def goster(self, html: str, kuyruk, nesil: int) -> None:
        """Süreci başlatır ve hemen döner. Sonuç kuyruğa yazılır."""
        if sys.platform != "win32":
            return
        self.kapat()
        self._nesil = nesil
        self.hwnd = None
        yol = Path(tempfile.gettempdir()) / "zeminprofil3d_gorunum.html"
        yol.write_text(html, encoding="utf-8")
        env = os.environ.copy()
        env["PYTHONUNBUFFERED"] = "1"
        try:
            self.surec = subprocess.Popen(
                [sys.executable, "-m", "zeminprofil3d.webview_pencere", str(yol)],
                stdin=subprocess.PIPE,
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
                text=True,
                env=env,
                creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
            )
        except OSError as exc:
            kuyruk.put(("webview_yok", nesil, str(exc)))
            return
        threading.Thread(target=self._bekle, args=(kuyruk, nesil, self.surec), daemon=True).start()

    def _bekle(self, kuyruk, nesil: int, surec: subprocess.Popen) -> None:
        satir = ""
        try:
            satir = surec.stdout.readline() if surec.stdout else ""
        except Exception as exc:
            kuyruk.put(("webview_yok", nesil, str(exc)))
            return
        if satir.startswith("HWND"):
            try:
                hwnd = int(satir.split()[1])
            except (IndexError, ValueError):
                hwnd = 0
            if hwnd:
                self.hwnd = hwnd
                kuyruk.put(("webview_hwnd", nesil, hwnd))
            else:
                kuyruk.put(("webview_yok", nesil, satir.strip()))
        else:
            hata = satir.strip()
            if surec.stderr:
                try:
                    ek = surec.stderr.read(400)
                except Exception:
                    ek = ""
                hata = (hata + " " + ek).strip()
            kuyruk.put(("webview_yok", nesil, hata or "WebView2 açılmadı"))
        try:
            surec.wait(timeout=1)
        except Exception:
            pass
        # Süreç açık kaldıysa bekle; kapanınca haber ver.
        if surec.poll() is None:
            surec.wait()
        kuyruk.put(("webview_bitti", nesil))

    def kapat(self) -> None:
        surec = self.surec
        self.surec = None
        self.hwnd = None
        if surec is None or surec.poll() is not None:
            return
        surec.kill()
        try:
            surec.wait(timeout=3)
        except Exception:
            pass
