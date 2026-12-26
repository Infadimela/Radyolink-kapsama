"""Radyolink Kapsama Analizi - masaustu uygulamasi.

Arayuz: web/ (CesiumJS 3D/2D harita) pywebview penceresinde (Windows'ta Edge WebView2).
Hesap: core/ (Python). Kopru: api.Api.

  RadyolinkKapsama.exe              -> masaustu penceresi
  RadyolinkKapsama.exe --browser    -> varsayilan tarayicida acar (WebView2 yoksa)
  RadyolinkKapsama.exe --selftest F -> paketleme testi, sonucu F dosyasina yazar
"""
from __future__ import annotations

import os
import sys
import threading
import webbrowser

from api import VERSION, Api
from core import settings as cfg
from server import serve

TITLE = f"Radio Link Coverage Analysis v{VERSION}"


def selftest(out_path):
    lines = []
    try:
        import webview  # noqa: F401
        lines.append("webview ok")
        if os.name == "nt":
            import webview.platforms.winforms  # noqa: F401  (pythonnet/clr)
            lines.append("winforms ok")
        api = Api()
        lines.append(f"db: {api._settings.get('db_path')}")
        lines.append(f"products: {len(api.products())}")
        lines.append("cesium: " + str(os.path.exists(cfg.resource_path(os.path.join('web', 'cesium', 'Cesium.js')))))
        lines.append("OK")
    except Exception as e:  # noqa: BLE001
        lines.append(f"ERROR: {e!r}")
    with open(out_path, "w", encoding="utf-8") as f:
        f.write("\n".join(lines))


def main():
    args = sys.argv[1:]
    if "--selftest" in args:
        selftest(args[args.index("--selftest") + 1])
        return
    api = Api()
    # Web arayuzu ve API ayni yerel sunucudan sunulur (Cesium worker'lari icin http gerekir)
    httpd = serve(api, 0)
    url = f"http://127.0.0.1:{httpd.server_address[1]}/index.html"
    threading.Thread(target=httpd.serve_forever, daemon=True).start()
    if "--browser" in args:
        webbrowser.open(url)
        print(url)
        try:
            threading.Event().wait()
        except KeyboardInterrupt:
            pass
        return
    import webview
    win = webview.create_window(TITLE, url + "?desktop=1", width=1500, height=920,
                                min_size=(1000, 650))
    api._window = win
    webview.start(private_mode=False, storage_path=os.path.join(cfg.app_dir(), "webview"))


if __name__ == "__main__":
    main()
