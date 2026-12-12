"""Tarayici / gelistirme modu: web/ klasorunu ve /api/<metot> uclarini yerel olarak sunar.

Kullanim: python main.py --browser   (http://127.0.0.1:8765 acilir)
Yalnizca 127.0.0.1'e baglanir.
"""
from __future__ import annotations

import json
import os
import traceback
from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer

from core.settings import resource_path


def make_handler(api):
    web_dir = resource_path("web")

    class Handler(SimpleHTTPRequestHandler):
        def log_message(self, *a):  # sessiz
            pass

        def do_POST(self):
            if not self.path.startswith("/api/"):
                self.send_error(404)
                return
            name = self.path[5:].split("?")[0]
            n = int(self.headers.get("Content-Length") or 0)
            try:
                args = json.loads(self.rfile.read(n) or b"[]")
                if name.startswith("_") or not callable(getattr(api, name, None)):
                    raise AttributeError(f"Bilinmeyen API: {name}")
                body = {"result": getattr(api, name)(*args)}
            except Exception as e:  # noqa: BLE001
                traceback.print_exc()
                body = {"error": str(e)}
            data = json.dumps(body, ensure_ascii=False).encode("utf-8")
            self.send_response(200)
            self.send_header("Content-Type", "application/json; charset=utf-8")
            self.send_header("Content-Length", str(len(data)))
            self.end_headers()
            self.wfile.write(data)

    return partial(Handler, directory=web_dir)


def serve(api, port=8765):
    httpd = ThreadingHTTPServer(("127.0.0.1", port), make_handler(api))
    return httpd


if __name__ == "__main__":
    from api import Api
    s = serve(Api(), int(os.environ.get("PORT", 8765)))
    print("http://127.0.0.1:%d" % s.server_address[1])
    s.serve_forever()
