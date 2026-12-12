@echo off
REM Windows'ta tek dosya exe uretir: dist\RadyolinkKapsama.exe
REM Gereksinim: Python 3.11+ (python.org surumu, "tcl/tk" secenegi isaretli)
python -m venv .venv
call .venv\Scripts\activate
python -m pip install --upgrade pip
pip install -r requirements-dev.txt
python -m pytest -q tests || exit /b 1
pyinstaller --noconfirm --onefile --windowed --name RadyolinkKapsama ^
  --add-data "data\radyolink_urunler.db;data" ^
  --collect-data tkintermapview ^
  main.py
echo.
echo Hazir: dist\RadyolinkKapsama.exe
