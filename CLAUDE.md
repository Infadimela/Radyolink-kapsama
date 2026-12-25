# Radyolink Kapsama Analizi – Claude Code notları

- Arayüz dili İngilizcedir (v0.6'dan beri, kullanıcı isteği): arayüz, hata mesajları, KML ve README İngilizce. Kod yorumları ve iç alan adları Türkçe (ASCII) kalır.
- Ürün DB metinleri Türkçedir; gösterimde `core/texts_en.py` ile çevrilir (ayrıştırma Türkçe kaynak metinle yapılır, seçenek kimlikleri çevrilmez). DB'ye metin eklenince çevirisini de ekleyin; `tests/test_texts.py` eksikleri bildirir.
- Hedef: Windows tek dosya exe (PyInstaller, `build_exe.bat`). Python 3.12 + pywebview (WebView2) penceresinde CesiumJS arayüzü (web/). Arayüz /api/<metot> ile api.Api'yi çağırır (server.py).
- Hesap çekirdeği `core/` altında, arayüzden bağımsızdır; yeni hesaplar için `tests/test_core.py`'ye test ekleyin.
- Testler: `python -m pytest -q tests`. Arayüzü denemek için: `python tools/fetch_cesium.py` sonra `python main.py --browser`.
- web/cesium/ repoda tutulmaz; build sırasında indirilir.
- Ürün DB şeması: tablo `urunler` (metin alanları), görünümler `v_350m`, `v_2500m`. Kaynakta olmayan değerleri uydurmayın; boş bırakıp arayüzde kullanıcıdan isteyin.
- Google: karolar yalnızca Map Tiles API ile; Elevation verisi kalıcı önbelleğe yazılmaz. API anahtarı asla koda/repoya girmez.
- Kullanım: askeri veri aktarımı; gecikme ve paket kaybı minimum öncelikli.
- Proje JSON v4: her linkte `urunler` (4 bölme, bölme başına radyo parametreleri) ve `aktif`; ortak parametreler `params`'ta. `gruplar` + link `grup` = çok verici → tek alıcı; alıcı alanları (`rx`, `h_rx_*`) üyelerde kopyalıdır, `setPoint`/`setHeight` ile birlikte değiştirin. Eski projeler `migrateLink` ile dönüştürülür.
- Anten yüksekliği: `h_tx_agl`/`h_rx_agl` değeri `h_*_ref` = `agl` | `amsl` ile yorumlanır (`core.rf.antenna_agl`).
- `radyo_modlari` tablosu: kanal/modülasyon başına Tx gücü + Rx hassasiyeti; ikisi hep aynı üretici satırından alınır, ayrı ayrı değiştirilmez.
- `data/radyolink_urunler.db` başka yerde `build_db.py` (+ `radyo_modlari.py`) ile üretilir; şema değişirse ikisini birlikte güncelleyin.
