# Radyolink Kapsama Analizi (Windows masaüstü, v0.1 iskelet)

Verici/alıcı koordinatlarına göre radyolink hattının **arazi profili, görüş hattı (LOS), 1. Fresnel bölgesi,
kırınım kaybı ve link bütçesini** hesaplar; verici çevresinde **kapsama haritası** üretir. Radyo parametrelerini
`radyolink_urunler.db` ürün veritabanından çeker. Sonuçları haritada gösterir ve Google Earth için KML verir.

## Tasarım özeti

| Katman | Seçim | Neden |
|---|---|---|
| Dil / paketleme | Python 3.12 + PyInstaller `--onefile` | Tek `.exe`, kod okunabilir, hesap kütüphaneleri hazır |
| Arayüz | Tkinter + `tkintermapview` + Matplotlib | Ek çalışma zamanı gerektirmez, exe küçük kalır |
| Harita (raster) | OSM, Esri uydu, **Google Map Tiles API** (uydu/yol/arazi) | Google karoları yalnızca resmi API ile |
| Yükseklik | **Google Elevation API**, OpenTopoData (SRTM 30/90 m, ASTER, EU-DEM), yerel SRTM `.hgt` | Google yoksa ya da çevrimdışıysa açık veri |
| Google Earth | KML dışa aktarma (link hattı + kapsama hücreleri) | Earth'ün masaüstü API'si yok, KML resmi yol |
| Veri | SQLite `urunler` tablosu, `v_350m` / `v_2500m` görünümleri | Ürün veritabanı thread'inin şeması |

### Hesap yöntemi (`core/rf.py`)
- Serbest uzay kaybı ITU-R P.525: `FSPL = 92.45 + 20log f[GHz] + 20log d[km]`
- Dünya eğriliği, etkin yarıçap k faktörü (varsayılan 4/3): `h = d1·d2 / (2·k·R)`
- 1. Fresnel yarıçapı, ITU-R P.530 kriteri: engel noktasında en az %60 F1 açıklığı
- Kırınım: ITU-R P.526 bıçak sırtı `J(v)`, Deygout çoklu engel (link: 2 seviye, kapsama: 1 seviye)
- Link bütçesi: `RSL = Ptx + Gtx + Grx − FSPL − kırınım − ek kayıp`; `fade marjı = RSL − hassasiyet`
- Durum: İYİ (marj ≥ gerekli), MARJİNAL (0 … gerekli), YOK (< 0)
- Kapsama (`core/coverage.py`): N azimut × M örnek radyal profil; her noktada alıcı varsayılıp marj hesaplanır.
  Haritada vericiden kesintisiz İYİ (yeşil) ve MARJİNAL (turuncu) sınırları çizilir; tüm hücreler KML'de.

Henüz yok (sonraki adımlar): yağmur zayıflaması ITU-R P.838/P.530 ile otomatik kullanılabilirlik (%99.99x),
gaz zayıflaması P.676, bitki örtüsü/bina katmanı, çoklu röle/zincir analizi, kapasite-modülasyon eşlemesi
(ACM tablosu), raster ısı haritası katmanı.

### Veritabanından okunan alanlar (`core/db.py`)
DB'deki teknik alanlar metin olduğu için sayısal varsayılan çıkarılır, arayüzde her değer düzeltilebilir:
`frekans_bandi` → ilk bandın ortası (GHz), `cikis_gucu_dbm` → ilk sayı, `anten_kazanci_dbi` → dBi değeri
(yalnızca çap verilmişse boş), `alici_hassasiyeti` → en hassas dBm, `menzil_km` → kapsama yarıçapı.
Kaynakta olmayan değer boş kalır, uydurulmaz; uygulama hangi alanların elle girilmesi gerektiğini yazar.

## Google kullanım şartları (önemli)
- Google karoları **yalnızca Map Tiles API** (`tile.googleapis.com`, oturum belirteci) ile alınır.
  `mt0.google.com` gibi resmi olmayan adresler şartlara aykırıdır, kullanılmaz. Atıf ekranda gösterilir.
- **Elevation API** verisi Google haritası dışında gösterilmemeli ve kalıcı önbelleğe alınmamalıdır.
  Uygulama bu veriyi yalnızca bellekte tutar. Google yükseklik kullanıyorsanız altlık haritayı da Google seçin.
- Her iki API ücretli ve kotalıdır. Google Cloud'da faturalandırma açılmalı; anahtarı yalnızca
  *Elevation API* ve *Map Tiles API* ile ve IP/uygulama kısıtıyla sınırlayın.
- Kısıtsız veya çevrimdışı (ör. askeri sahada) kullanım için **SRTM / Copernicus** önerilir:
  OpenTopoData'yı kendi sunucunuzda çalıştırın ya da `.hgt` karolarını yerel klasörden okuyun.
  Genel `api.opentopodata.org` sunucusu 1 istek/sn ve günde 1000 istekle sınırlıdır.
- OpenStreetMap karo sunucusu yoğun kullanım için değildir; kurum içi kullanımda kendi karo sunucunuzu kullanın.

API anahtarı koda gömülmez. **Dosya > Ayarlar**'dan girilir ve `%APPDATA%\RadyolinkKapsama\settings.json`
içinde saklanır.

## Kullanım
1. Dosya > Ayarlar: yükseklik kaynağı, altlık harita, (gerekirse) Google API anahtarı, ürün DB yolu.
2. Sınıf (Tümü / 350M / 2.5G) ve ürün seçin; parametreler dolar, eksikleri elle girin.
3. Koordinatları yazın veya haritada **sağ tık > Verici/Alıcı buraya**.
4. **Link analizi**: profil sekmesinde arazi, LOS, F1 ve %60 F1; solda RSL ve fade marjı.
5. **Kapsama analizi**: yarıçap, azimut sayısı, radyal başına örnek. Sonra Dosya > Kapsama KML ile Google Earth'te açın.

## Geliştirme ve exe üretimi
```bat
:: Windows, Python 3.12 (python.org) kurulu olmalı
git clone <repo>  (veya zip'i açın)
cd radyolink_app
build_exe.bat           :: testleri çalıştırır, dist\RadyolinkKapsama.exe üretir
```
Doğrudan çalıştırma: `pip install -r requirements.txt` ve ardından `python main.py`.
Testler: `pip install -r requirements-dev.txt` ve ardından `python -m pytest -q tests`.

GitHub'a yüklerseniz `.github/workflows/build-exe.yml` her `main` push'unda Windows'ta exe derler
(Actions > son çalışma > Artifacts > RadyolinkKapsama-exe).

`radyolink_urunler.db` exe içine gömülür. Güncel DB'yi exe ile aynı klasöre koyarsanız o kullanılır.

## Dosya yapısı
```
main.py              Arayüz (harita, profil grafiği, ayarlar, KML)
core/rf.py           Geometri, FSPL, Fresnel, eğrilik, kırınım, link bütçesi
core/elevation.py    Google / OpenTopoData / yerel HGT yükseklik sağlayıcıları
core/coverage.py     Radyal kapsama hesabı
core/db.py           Ürün DB okuyucu ve metin→sayı ayrıştırma
core/tiles.py        Harita karo kaynakları (Google Map Tiles API oturumu)
core/kml.py          Google Earth KML
core/settings.py     Ayarlar (%APPDATA%)
tests/test_core.py   Hesap ve DB testleri
```
