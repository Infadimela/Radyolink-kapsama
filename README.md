# Radyolink Kapsama Analizi (Windows masaüstü, v0.5)

Verici/alıcı koordinatlarına göre radyolink hattının **arazi profili, görüş hattı (LOS), 1. Fresnel bölgesi,
kırınım kaybı ve link bütçesini** hesaplar; verici çevresinde **kapsama haritası** üretir. Harita yalnızca
**uydu görüntüsü** kullanır, **3D ve 2D** görünüm arasında geçilir, haritada **verici ve alıcı sembolleri**
vardır. Aynı projede **birden çok link**, her linkte farklı **ürün** ve ürünün **seçenekleri** (bant, güç/modülasyon
varyantı, kullanıcı tanımlı konfigürasyon) kullanılabilir. Sonuçlar Google Earth için KML olarak dışa aktarılır.

## Tasarım özeti

| Katman | Seçim | Neden |
|---|---|---|
| Dil / paketleme | Python 3.12 + PyInstaller `--onefile` | Tek `.exe`, kod okunabilir |
| Pencere | pywebview (Windows'ta Edge WebView2) | Modern web haritası masaüstü penceresinde |
| Harita | **CesiumJS** (exe içine gömülü, Apache-2.0) | 3D küre + 2D harita, arazi, 3D Tiles |
| Uydu görüntüsü | **Google uydu (Map Tiles API)** veya Esri World Imagery | Yalnızca uydu; Google resmi API ile |
| Harita arazisi (3D) | **Google Fotogerçekçi 3D Tiles** (Google Earth verisi), Cesium World Terrain, **yerel SRTM .hgt** (çevrimdışı) | Arazi rölyefi ve imleçte yükseklik |
| Analiz yüksekliği | Google Elevation API, OpenTopoData (SRTM/ASTER/EU-DEM), yerel SRTM `.hgt` | Profil ve kapsama hesabı |
| Yükseklik katmanı | Kontur çizgileri, renkli yükseklik, ikisi birden; rölyef ×2 | Harita üzerinde yükseklik |
| Ürün verisi | SQLite `urunler` + kullanıcı seçenekleri (`%APPDATA%\RadyolinkKapsama\kullanici.db`) | Ürün DB salt okunur kalır |

### Arayüz
- **Linkler** listesi: "+ Yeni link" → haritanın üstündeki çubuktan **link türünü** ve anten yüksekliğini seçin, haritaya tıklayın.
  İstediğiniz kadar link ekleyebilirsiniz; semboller sürüklenebilir. Bir kez analiz edilen link, konum, yükseklik,
  ürün veya parametre değişince otomatik yenilenir.
  - **Nokta-Nokta**: verici, sonra alıcı.
  - **Çok verici → tek alıcı** (nokta-çok nokta, PMP): önce ortak alıcı (baz), sonra sırayla vericiler; Esc bitirir.
    Listedeki "+ Verici" ile sonradan verici eklenir. Her verici için ayrı link analizi yapılır. Alıcı konumu, alıcı yüksekliği,
    ürün, Rx anteni ve Rx hassasiyeti ortaktır; frekans, Tx gücü ve Tx anteni verici başınadır. Grup tablosu mesafe, bazdan yön,
    marj ve durumu listeler; aynı frekans, açı yayılımı ve ürünün PMP desteği için uyarır. Vericiler arası girişim hesaplanmaz.
- **Anten yüksekliği**: Konumlar bölümünden veya haritada sembole tıklayınca açılan kutudan (−/+, kaydırıcı) ayarlanır.
  "Zemin üstü" (AGL) ya da "deniz seviyesi üstü" (AMSL, haritada "DS") seçilir; geçişte değer DEM yüksekliğiyle çevrilir.
  Kapsamada AMSL alıcı yüksekliği, alıcının bulunduğu noktadaki zemin üstü karşılığına çevrilip her hücrede kullanılır.
- **Ürün 1–4**: aynı linkte 4 ürüne kadar karşılaştırma. Her ürün aynı arazi profiliyle ayrı hesaplanır; tabloda RSL, hassasiyet,
  fade marjı ve durum görünür. Seçili ürün harita rengini, profili, kapsamayı ve KML hattını belirler. Verisi eksik ürün
  "eksik" yazar, diğerlerini engellemez. ⁂ işareti üretici kaynağında PMP desteği yazan ürünleri gösterir.
- **Rx hassasiyeti** negatif dBm'dir; pozitif girilirse uyarıyla eksiye çevrilir, -30 dBm'den büyük değerler için uyarı verilir.
- **Ürün**: sınıf filtresi (Tümü / 350M / 2.5G), ürün, **seçenek**. Seçenekler DB metninden otomatik çıkarılır
  (ör. L3Harris: 47x/50x bant × OU/RP güç; Siklu: 71-76/81-86 GHz × BPSK/128QAM güç-hassasiyet çiftleri).
  "+" yeni kullanıcı seçeneği ekler, "✎" düzenler veya kopyalar. Kaynakta olmayan alanlar kırmızı çerçeveyle elle istenir.
- **Çizimler (engeller)**: bitki örtüsü veya bina olarak serbest çokgen, kare, dikdörtgen, altıgen çizilir;
  her çizime ortalama yükseklik verilir. Çizgi rengi/kalınlığı, dolgu aç/kapa, dolgu rengi/opaklığı, 3D'de
  yükseklik kadar yükseltme ve "analizde kullan" seçenekleri vardır. Çizimler link ve kapsama analizinde
  profil noktalarına engel yüksekliği olarak eklenir (bıçak sırtı kırınımı), profilde yeşil/gri gösterilir ve KML'e aktarılır.
- **Üst çubuk**: 3D/2D, yükseklik katmanı, kontur aralığı, rölyef ×2, tümünü analiz et, proje aç/kaydet (JSON), KML, ayarlar.
- **Alt panel**: arazi profili (eğrilik dahil arazi, LOS, 1. Fresnel, %60 F1, en kritik nokta) ve link bütçesi.
- **Durum çubuğu**: imleçteki koordinat ve harita yüksekliği; tıklanan noktanın analiz DEM'inden yüksekliği.
- Proje her değişiklikte `%APPDATA%\RadyolinkKapsama\autosave.json` dosyasına kaydedilir, açılışta geri yüklenir.

### Hesap yöntemi (`core/rf.py`)
- Serbest uzay kaybı ITU-R P.525: `FSPL = 92.45 + 20log f[GHz] + 20log d[km]`
- Dünya eğriliği, etkin yarıçap k faktörü (varsayılan 4/3): `h = d1·d2 / (2·k·R)`
- 1. Fresnel yarıçapı, ITU-R P.530 kriteri: engel noktasında en az %60 F1 açıklığı
- Kırınım: ITU-R P.526 bıçak sırtı `J(v)`, Deygout çoklu engel (link: 2 seviye, kapsama: 1 seviye)
- Link bütçesi: `RSL = Ptx + Gtx + Grx − FSPL − kırınım − ek kayıp`; `fade marjı = RSL − hassasiyet`
- Durum: İYİ (marj ≥ gerekli), MARJİNAL (0 … gerekli), YOK (< 0)
- Kapsama (`core/coverage.py`): N azimut × M örnek radyal profil; her noktada alıcı varsayılıp marj hesaplanır.
  Hücreler haritada yeşil / sarı / kırmızı renklenir ve KML ile Google Earth'e aktarılır.

Henüz yok (sonraki adımlar): yağmur zayıflaması ITU-R P.838/P.530 ile otomatik kullanılabilirlik (%99.99x),
gaz zayıflaması P.676, vericiler arası girişim (C/I), çoklu röle/zincir analizi, kapasite-modülasyon eşlemesi
(ACM tablosu), raster ısı haritası katmanı.

### Veritabanından okunan alanlar (`core/db.py`)
DB'deki teknik alanlar metin olduğu için sayısal varsayılan çıkarılır, arayüzde her değer düzeltilebilir:
`frekans_bandi` → ilk bandın ortası (GHz), `cikis_gucu_dbm` → ilk sayı, `anten_kazanci_dbi` → dBi değeri
(yalnızca çap verilmişse boş), `alici_hassasiyeti` → etiketli değerler ya da yalnızca aralık varsa en zayıf uç, `menzil_km` → kapsama yarıçapı, `topoloji` / `cok_nokta_maks` → çok nokta (PMP) desteği.
`radyo_modlari` tablosu (PTP 850E, PTP 700, WTM 4200, EtherHaul 8010FX, RL542A): kanal ve modülasyon başına Tx gücü, Rx hassasiyeti ve kapasite,
üreticinin aynı satırından. Arayüzde kanal/modülasyon seçilince bu değerler birlikte dolar; ürün seçilince sınıf hedefini
(350 / 2500 Mbps) karşılayan, link bütçesi en güçlü mod gelir. Tablonun tamamı ürün bilgisinde (i) görünür.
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

## Google Earth verisiyle 3D kurulum
1. Google Cloud Console'da bir proje açın, faturalandırmayı etkinleştirin.
2. **Map Tiles API** (uydu 2D karolar ve Photorealistic 3D Tiles) ve gerekirse **Elevation API**'yi açın.
3. Bir API anahtarı oluşturun, yalnızca bu iki API ile sınırlayın.
4. Uygulamada Ayarlar: anahtarı girin, *Uydu görüntüsü = Google uydu*, *Harita arazisi = Google Fotogerçekçi 3D*.
Kontur/renk katmanı küre arazisinde çalışır; Google 3D modelinde görünmez, bunun için 2D'ye geçin ya da
*Cesium World Terrain* / *Yerel SRTM* arazisini seçin. Tamamen çevrimdışı kullanım: SRTM `.hgt` karolarını
(ör. N39E032.hgt) bir klasöre koyun, hem harita arazisi hem analiz için *Yerel SRTM* seçin (uydu görüntüsü yine internet ister).

## Kullanım
1. Ayarlar: uydu kaynağı, harita arazisi, analiz yükseklik kaynağı, anahtarlar, ürün DB yolu.
2. "+ Yeni link" → link türünü seçin, haritada verici ve alıcı noktalarına tıklayın.
3. 1–4 ürün ve seçeneklerini seçin; eksik (kırmızı) parametreleri girin.
4. **Link analizi** veya **Tümünü analiz et**. Hat rengi: yeşil iyi, sarı marjinal, kırmızı yok.
5. **Kapsama analizi**: yarıçap, azimut, radyal başına örnek. Hücreler haritada renklenir.
6. **Google Earth (KML)** ile tüm linkleri ve kapsamaları dışa aktarın.

## Geliştirme ve exe üretimi
```bat
:: Windows, Python 3.12 (python.org) kurulu olmalı
git clone <repo>  (veya zip'i açın)
cd radyolink_app
build_exe.bat           :: testleri çalıştırır, dist\RadyolinkKapsama.exe üretir
```
Doğrudan çalıştırma: `pip install -r requirements.txt`, `python tools/fetch_cesium.py`, `python main.py`
(`python main.py --browser` arayüzü varsayılan tarayıcıda açar).
Testler: `pip install -r requirements-dev.txt` ve ardından `python -m pytest -q tests`.

GitHub'a yüklerseniz `.github/workflows/build-exe.yml` her `main` push'unda Windows'ta exe derler
(Actions > son çalışma > Artifacts > RadyolinkKapsama-exe).

`radyolink_urunler.db` exe içine gömülür. Güncel DB'yi exe ile aynı klasöre koyarsanız o kullanılır.

## Dosya yapısı
```
main.py              Başlatıcı (pywebview penceresi, --browser, --selftest)
api.py               Arayüz ↔ hesap API'si (link, kapsama, seçenekler, ayarlar, KML, proje)
server.py            Yerel HTTP sunucu (web/ + /api/*), yalnızca 127.0.0.1
web/index.html, app.js, app.css   Cesium harita arayüzü
web/cesium/          CesiumJS (tools/fetch_cesium.py indirir, repoda yok)
core/rf.py           Geometri, FSPL, Fresnel, eğrilik, kırınım, link bütçesi
core/elevation.py    Google / OpenTopoData / yerel HGT yükseklik sağlayıcıları
core/group.py        Çok verici → tek alıcı grubu: açı yayılımı, aynı frekans kontrolü
core/coverage.py     Radyal kapsama hesabı
core/db.py           Ürün DB okuyucu ve metin→sayı ayrıştırma
core/options.py      Ürün seçenekleri (DB'den otomatik + kullanıcı)
core/obstacles.py    Çizilen engeller (bitki/bina) ve profil noktalarına yükseklik ekleme
core/tiles.py        Uydu karo kaynakları (Google Map Tiles API oturumu)
core/kml.py          Google Earth KML
core/settings.py     Ayarlar (%APPDATA%)
tests/               Hesap, DB, seçenek ve API testleri
```
