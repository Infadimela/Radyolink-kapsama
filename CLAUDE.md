# Radyolink Kapsama Analizi – Claude Code notları

- Kullanıcı Türkçe çalışır; arayüz metinleri ve yorumlar Türkçe (kodda ASCII, README'de Türkçe karakter).
- Hedef: Windows tek dosya exe (PyInstaller, `build_exe.bat`). Python 3.12, Tkinter + tkintermapview + Matplotlib.
- Hesap çekirdeği `core/` altında, arayüzden bağımsızdır; yeni hesaplar için `tests/test_core.py`'ye test ekleyin.
- Testler: `python -m pytest -q tests`.
- Ürün DB şeması: tablo `urunler` (metin alanları), görünümler `v_350m`, `v_2500m`. Kaynakta olmayan değerleri uydurmayın; boş bırakıp arayüzde kullanıcıdan isteyin.
- Google: karolar yalnızca Map Tiles API ile; Elevation verisi kalıcı önbelleğe yazılmaz. API anahtarı asla koda/repoya girmez.
- Kullanım: askeri veri aktarımı; gecikme ve paket kaybı minimum öncelikli.
