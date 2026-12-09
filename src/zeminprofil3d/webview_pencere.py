"""Plotly HTML'ini pywebview ile açar. Ana program bu modülü ayrı süreçte çalıştırır.

pywebview ana iş parçacığında durmak zorundadır; tkinter de öyle. Ayrı süreç
bu yüzden vardır. stdout ilk satırı ``HWND <sayı>`` veya ``HATA ...`` olur.
"""

from __future__ import annotations

import sys
from pathlib import Path


def main(argv: list[str] | None = None) -> int:
    argv = list(sys.argv[1:] if argv is None else argv)
    if len(argv) != 1:
        print("HATA HTML dosyası gerekli", flush=True)
        return 1
    try:
        html = Path(argv[0]).read_text(encoding="utf-8")
    except OSError as exc:
        print(f"HATA {exc}", flush=True)
        return 1
    try:
        import webview
    except Exception as exc:
        print(f"HATA {exc}", flush=True)
        return 1
    pencere = webview.create_window(
        "ZeminProfil3D",
        html=html,
        frameless=True,
        easy_drag=False,
        background_color="#FFFFFF",
        width=1100,
        height=760,
        text_select=True,
    )

    def gosterildi() -> None:
        try:
            yerli = pencere.native
            tutamac = yerli.Handle
            if hasattr(tutamac, "ToInt64"):
                hwnd = int(tutamac.ToInt64())
            else:
                hwnd = int(tutamac.ToInt32())
            print(f"HWND {hwnd}", flush=True)
        except Exception as exc:
            print(f"HATA {exc}", flush=True)

    pencere.events.shown += gosterildi
    try:
        webview.start(gui="edgechromium")
    except Exception as exc:
        print(f"HATA {exc}", flush=True)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
