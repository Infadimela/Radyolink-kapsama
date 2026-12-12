@echo off
REM Windows'ta tek dosya exe uretir: dist\RadyolinkKapsama.exe
REM Gereksinim: Python 3.12 (python.org), Windows 10/11 (Edge WebView2 calisma zamani hazir gelir)
python -m venv .venv
call .venv\Scripts\activate
python -m pip install --upgrade pip
pip install -r requirements-dev.txt
python -m pytest -q tests || exit /b 1
python tools\fetch_cesium.py || exit /b 1
pyinstaller --noconfirm --onefile --windowed --name RadyolinkKapsama ^
  --add-data "data\radyolink_urunler.db;data" ^
  --add-data "web;web" ^
  --collect-all webview ^
  main.py || exit /b 1
dist\RadyolinkKapsama.exe --selftest selftest.txt
type selftest.txt
echo.
echo Hazir: dist\RadyolinkKapsama.exe
