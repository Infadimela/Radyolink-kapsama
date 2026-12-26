"""CesiumJS derlenmis dosyalarini npm deposundan indirip web/cesium/ altina koyar.

Kullanim: python tools/fetch_cesium.py [surum]
Cesium Apache-2.0 lisanslidir (web/cesium/LICENSE.md).
"""
import io
import os
import shutil
import sys
import tarfile
import urllib.request

VERSION = sys.argv[1] if len(sys.argv) > 1 else "1.148.1"
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DEST = os.path.join(ROOT, "web", "cesium")
URL = f"https://registry.npmjs.org/cesium/-/cesium-{VERSION}.tgz"

if os.path.exists(os.path.join(DEST, "Cesium.js")) and open(os.path.join(DEST, ".version")).read().strip() == VERSION:
    print("Cesium", VERSION, "already present")
    sys.exit(0)
print("Downloading:", URL)
data = urllib.request.urlopen(URL, timeout=300).read()
shutil.rmtree(DEST, ignore_errors=True)
prefix = "package/Build/Cesium/"
with tarfile.open(fileobj=io.BytesIO(data), mode="r:gz") as tf:
    for m in tf.getmembers():
        name = m.name
        if name == "package/LICENSE.md":
            rel = "LICENSE.md"
        elif name.startswith(prefix) and m.isfile():
            rel = name[len(prefix):]
        else:
            continue
        if ".." in rel.split("/") or rel.startswith("/"):
            continue
        out = os.path.join(DEST, *rel.split("/"))
        os.makedirs(os.path.dirname(out), exist_ok=True)
        with tf.extractfile(m) as src, open(out, "wb") as dst:
            shutil.copyfileobj(src, dst)
with open(os.path.join(DEST, ".version"), "w") as f:
    f.write(VERSION)
print("Done:", DEST)
