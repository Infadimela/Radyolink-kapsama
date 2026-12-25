"""Urun DB'sindeki Turkce metinlerin arayuzde gosterilen Ingilizce karsiliklari.

DB ve ayristirma (core/db.py, core/options.py) Turkce kaynak metinle calisir; ceviri yalnizca gosterimde
yapilir. Karsiligi olmayan metin oldugu gibi gosterilir. DB'ye yeni Turkce metin eklenirse
tests/test_texts.py eksik ceviriyi bildirir.
"""
from __future__ import annotations

EN = {
    # sinif
    "REFERANS (eşik altı)": "REFERENCE (below threshold)",
    # model
    "High-Capacity Radio (HCR) – AN/GRC-245/512 halefi": "High-Capacity Radio (HCR) – AN/GRC-245/512 successor",
    "SRC-GB Yüksek Hızlı Sayısal Radyolink (56 MHz konfig.)": "SRC-GB High-Speed Digital Radio Link (56 MHz config.)",
    "SRC-GB Yüksek Hızlı Sayısal Radyolink (112 MHz + XPIC)": "SRC-GB High-Speed Digital Radio Link (112 MHz + XPIC)",
    "WTM 4200 (WTM 4000 ailesi)": "WTM 4200 (WTM 4000 family)",
    # kapasite_notu
    "45 MHz, 5 km, 256QAM dual: 451.7 Mbps (toplam). TDD: tek yön değeri simetri oranına bağlı; 1:1'de ~225 Mbps":
        "45 MHz, 5 km, 256QAM dual: 451.7 Mbps (total). TDD: the one-way value depends on the symmetry ratio; ~225 Mbps at 1:1",
    "430 Mbps Ethernet hızı (ürün sayfasında 428). TDD: tek yön değeri doğrulanmalı":
        "430 Mbps Ethernet rate (428 on the product page). TDD: the one-way value must be verified",
    "400 Mbps'e kadar (2012 basın bülteni; güncel veri sayfası bulunamadı)":
        "Up to 400 Mbps (2012 press release; no current data sheet found)",
    "56 MHz'de ~530 Mbit/s": "~530 Mbit/s at 56 MHz",
    "112 MHz: >1000 Mbps; XPIC ile >2000 Mbps": "112 MHz: >1000 Mbps; >2000 Mbps with XPIC",
    "WTM 4200: 1.8 Gbps; Multi-Layer Header Compression ile 2.5 Gbps'e kadar":
        "WTM 4200: 1.8 Gbps; up to 2.5 Gbps with Multi-Layer Header Compression",
    "Lisans anahtarı Tx kanalı başına 650 Mbps (x2); 4+0 L1 aggregasyon ile 'multi-gigabit' (tek sayı verilmemiş)":
        "Licence key 650 Mbps per Tx channel (x2); 'multi-gigabit' with 4+0 L1 aggregation (no single figure given)",
    "10 Gbps full duplex (her yön); 2G lisans → 5G/10G yükseltilebilir":
        "10 Gbps full duplex (each direction); 2G licence, upgradable to 5G/10G",
    "Taşıyıcı başına 2 Gbps; 4x4 MIMO 28 MHz'de 1 Gbps, 56 MHz'de 2 Gbps":
        "2 Gbps per carrier; 4x4 MIMO 1 Gbps at 28 MHz, 2 Gbps at 56 MHz",
    "2 taşıyıcıda 2.5 Gbps": "2.5 Gbps on 2 carriers",
    "200 Mbps toplam; link başına 0.05–100 Mbps": "200 Mbps total; 0.05–100 Mbps per link",
    "1–34 Mbit/s kademeleri + 70 ve 100 Mbit/s": "1–34 Mbit/s steps + 70 and 100 Mbit/s",
    "50 Mbps'e kadar (TAC WIN waveform)": "Up to 50 Mbps (TAC WIN waveform)",
    "Taktik SDR kanalı başına 400 Mbps'e kadar, 2 taktik kanal (+1 802.11/LTE erişim kanalı)":
        "Up to 400 Mbps per tactical SDR channel, 2 tactical channels (+1 802.11/LTE access channel)",
    "Kanal başına >200 Mbps; LBH dalga formunda 400 Mbps": ">200 Mbps per channel; 400 Mbps with the LBH waveform",
    "Sayısal değer yayımlanmamış (datasheet form arkasında)": "No figure published (data sheet is behind a form)",
    "200 Mbit/s her yön": "200 Mbit/s each direction",
    "2–34 Mbit/s kademeleri, 70 ve 100 Mbit/s": "2–34 Mbit/s steps, 70 and 100 Mbit/s",
    "Net 2.5 Gbps iki yönün TOPLAMI (160 MHz); 80 MHz'de 1.25 Gbps. 75/25 oranında tek yön en çok ~1.9 Gbps (hesap)":
        "Net 2.5 Gbps is the TOTAL of both directions (160 MHz); 1.25 Gbps at 80 MHz. At a 75/25 ratio one way is at most ~1.9 Gbps (calculated)",
    # tek_yon_350_uygun / tek_yon_2500_uygun
    "Koşullu (asimetrik TDD oranıyla; doğrulanmalı)": "Conditional (with an asymmetric TDD ratio; must be verified)",
    "Koşullu (TDD; doğrulanmalı)": "Conditional (TDD; must be verified)",
    "Belirsiz (dupleks bilgisi yok)": "Unclear (no duplex information)",
    "Evet (FDD; her yön için kapasite varsayımı üreticiden teyit edilmeli)":
        "Yes (FDD; the assumption that capacity is per direction must be confirmed with the manufacturer)",
    "Evet": "Yes",
    "Hayır": "No",
    "Evet, doğrulanmalı (FDD modunda kanal başı 400; tek yön değeri üreticiden teyit edilmeli)":
        "Yes, must be verified (400 per channel in FDD mode; the one-way value must be confirmed with the manufacturer)",
    "Evet, doğrulanmalı (400 Mbps LBH; toplam mı tek yön mü belirtilmemiş)":
        "Yes, must be verified (400 Mbps LBH; not stated whether total or one-way)",
    "Doğrulanmadı": "Not verified",
    "Evet (kanal genişliğine bağlı)": "Yes (depends on channel width)",
    "Hayır (bu konfig.)": "No (this config.)",
    "Hayır (2.0 Gbps; 2.5 için 2 link/aggregasyon gerekir)": "No (2.0 Gbps; 2.5 needs 2 links/aggregation)",
    "Koşullu (header compression ile; ham radyo 1.8 Gbps)": "Conditional (with header compression; raw radio 1.8 Gbps)",
    "Koşullu (4+0 aggregasyonla; doğrulanmalı)": "Conditional (with 4+0 aggregation; must be verified)",
    "Hayır (2 Gbps; 2.5 için çoklu taşıyıcı)": "No (2 Gbps; 2.5 needs multiple carriers)",
    "Evet (2 taşıyıcı)": "Yes (2 carriers)",
    "Hayır (2.5 Gbps toplam; tek yön ~1.9 Gbps)": "No (2.5 Gbps total; one way ~1.9 Gbps)",
    # topoloji
    "Nokta-nokta": "Point-to-point",
    "Nokta-nokta; çok nokta (HCMP)": "Point-to-point; multipoint (HCMP)",
    "Nokta-nokta; çok nokta (PMP)": "Point-to-point; multipoint (PMP)",
    "Nokta-nokta; çok nokta (1:6)": "Point-to-point; multipoint (1:6)",
    "Nokta-nokta; çok nokta (PMP); mesh": "Point-to-point; multipoint (PMP); mesh",
    # frekans_bandi
    "4.4–5.875 GHz (NATO Band IV 4.4–4.99 dahil)": "4.4–5.875 GHz (including NATO Band IV 4.4–4.99)",
    "6–18 GHz (11 ve 18 GHz modelleri)": "6–18 GHz (11 and 18 GHz models)",
    "4.4–5.0 GHz (NATO IV); 1.35–2.7 GHz (NATO III+, opsiyon)": "4.4–5.0 GHz (NATO IV); 1.35–2.7 GHz (NATO III+, option)",
    "NATO Band III, III+, IV ve ISM (eşzamanlı çok bant)": "NATO Band III, III+, IV and ISM (simultaneous multi-band)",
    "2.2–2.5 + 4.4–5.0 GHz / 4.4–5.0 + 5.25–5.85 GHz / 1.35–2.5 + 4.4–5.0 GHz (fabrika konfig.)":
        "2.2–2.5 + 4.4–5.0 GHz / 4.4–5.0 + 5.25–5.85 GHz / 1.35–2.5 + 4.4–5.0 GHz (factory config.)",
    "NATO Band IV ve V": "NATO Band IV and V",
    "4.9–6.0 GHz (RW-2U50-E1MM, entegre anten); 4.9–6.4 GHz (RW-2U50-E2MM harici, RW-2U5X-E1MM entegre); 5.9–7.1 GHz (RW-2U60-E2MM, harici)":
        "4.9–6.0 GHz (RW-2U50-E1MM, integrated antenna); 4.9–6.4 GHz (RW-2U50-E2MM external, RW-2U5X-E1MM integrated); 5.9–7.1 GHz (RW-2U60-E2MM, external)",
    # frekans_bandi ve cikis_gucu_dbm icindeki parantezli etiketler (secenek adlari)
    "NATO Band IV 4.4-4.99 dahil": "including NATO Band IV 4.4-4.99",
    "11 ve 18 GHz modelleri": "11 and 18 GHz models",
    "NATO III+, opsiyon": "NATO III+, option",
    "fabrika konfig.": "factory config.",
    "RW-2U50-E1MM, entegre anten": "RW-2U50-E1MM, integrated antenna",
    "RW-2U50-E2MM harici, RW-2U5X-E1MM entegre": "RW-2U50-E2MM external, RW-2U5X-E1MM integrated",
    "RW-2U60-E2MM, harici": "RW-2U60-E2MM, external",
    "RP, entegre PA": "RP, integrated PA",
    # dupleks
    "TDD (split frekans opsiyonel)": "TDD (split frequency optional)",
    "FDD (dupleks frekans planlı bantlar)": "FDD (bands with a duplex frequency plan)",
    "Dupleks (min. 60 MHz aralık)": "Duplex (min. 60 MHz spacing)",
    "TDD ve FDD desteği": "TDD and FDD supported",
    "Her iki yönde 200 Mbit/s": "200 Mbit/s in both directions",
    # kanal_genisligi
    "3.75–100 MHz (bazı planlarda 112 MHz)": "3.75–100 MHz (112 MHz in some plans)",
    "2000 MHz'e kadar": "Up to 2000 MHz",
    "125 kHz kanal aralığı": "125 kHz channel spacing",
    # modulasyon
    "BPSK–256QAM, 13 kademe, dual-payload MIMO": "BPSK–256QAM, 13 steps, dual-payload MIMO",
    "QPSK–4096QAM, ACM; LDPC veya RS FEC": "QPSK–4096QAM, ACM; LDPC or RS FEC",
    "BPSK–128QAM, 9 kademe, hitless AMC": "BPSK–128QAM, 9 steps, hitless AMC",
    "QPSK–2048QAM, 10 kademe hitless ACM; 4x4 LoS MIMO": "QPSK–2048QAM, 10 steps, hitless ACM; 4x4 LoS MIMO",
    "Aile genelinde 8k QAM'a kadar": "Up to 8k QAM across the family",
    "ACM; sabit ve frekans atlamalı taşıyıcı": "ACM; fixed and frequency-hopping carrier",
    "Adaptif": "Adaptive",
    "OFDM, BPSK–4096QAM, 2x2 MIMO, adaptif": "OFDM, BPSK–4096QAM, 2x2 MIMO, adaptive",
    # gecikme
    "1–3 ms tek yön (PtP); 2–4 ms (HCMP)": "1–3 ms one way (PtP); 2–4 ms (HCMP)",
    "Sayısal değer yok ('extremely low latency')": "No figure ('extremely low latency')",
    "Datasheet'te yok (Aviat ayrıca 'ODU LLR' ultra düşük gecikmeli model sunuyor)":
        "Not in the data sheet (Aviat also offers an ultra-low-latency 'ODU LLR' model)",
    "Sayısal değer yok ('ultra-low latency')": "No figure ('ultra-low latency')",
    "Sayısal değer yok ('low')": "No figure ('low')",
    "Sayısal değer yok ('extremely low-latency mode', hava savunma için)":
        "No figure ('extremely low-latency mode', for air defence)",
    "Ortalama <2.5 ms": "Average <2.5 ms",
    # kullanilabilirlik_ber
    "%99.95 kullanılabilirlikte 2.7–3.7 km (yağmur bölgesi E/K)": "2.7–3.7 km at 99.95% availability (rain zone E/K)",
    # cikis_gucu_dbm
    "22 (OU), 37 (RP, entegre PA)": "22 (OU), 37 (RP, integrated PA)",
    "+30.5'e kadar (high power)": "Up to +30.5 (high power)",
    "20 maks (512QAM'da 14)": "20 max (14 at 512QAM)",
    "35'e kadar": "Up to 35",
    "36'ya kadar (RF port başına)": "Up to 36 (per RF port)",
    "26 dBm, zincir başına maks": "26 dBm, max per chain",
    # anten_kazanci_dbi
    "23 (entegre); harici anten opsiyonu": "23 (integrated); external antenna option",
    "60/90/120/180 cm parabol (kazanç belirtilmemiş)": "60/90/120/180 cm parabolic (gain not stated)",
    "Parabol 60–180 cm": "Parabolic 60–180 cm",
    "43 (entegre anten modeli)": "43 (integrated antenna model)",
    "0.5/1/2 ft (2 ft ≈ 50 dBi, satıcı listesi)": "0.5/1/2 ft (2 ft ≈ 50 dBi, reseller listing)",
    "27 dBi (yönlü, 25–27); sektör 15–17; omni 7": "27 dBi (directional, 25–27); sector 15–17; omni 7",
    "24 dBi (entegre); harici anten 36 dBi'ye kadar": "24 dBi (integrated); external antenna up to 36 dBi",
    # alici_hassasiyeti
    "Modülasyon ve kanala göre: -93.5 … -57.8 dBm (tam tablo: radyo_modlari)":
        "By modulation and channel: -93.5 … -57.8 dBm (full table below)",
    "Modülasyon ve kanala göre: -90 … -52.5 dBm (tam tablo: radyo_modlari)":
        "By modulation and channel: -90 … -52.5 dBm (full table below)",
    "Modülasyon ve kanala göre: -81.8 … -48 dBm (tam tablo: radyo_modlari)":
        "By modulation and channel: -81.8 … -48 dBm (full table below)",
    "Modülasyon ve kanala göre: -86 … -76 dBm (tam tablo: radyo_modlari)":
        "By modulation and channel: -86 … -76 dBm (full table below)",
    # sistem_kazanci_db, menzil_km
    "169'a kadar": "Up to 169",
    "250'ye kadar": "Up to 250",
    "255'e kadar (açık LOS); ürün sayfasında >160": "Up to 255 (clear LOS); >160 on the product page",
    "Sayısal değer yok ('long distances')": "No figure ('long distances')",
    "~10+ (\"six miles and beyond\"; multi-band ile)": "~10+ (\"six miles and beyond\"; with multi-band)",
    "2.7 (küçük anten) – 3.7 (2 ft) @%99.95": "2.7 (small antenna) – 3.7 (2 ft) at 99.95%",
    "70+ (röle ile uzatılabilir)": "70+ (can be extended with relays)",
    "Sayısal değer yok ('extended')": "No figure ('extended')",
    "90'a kadar": "Up to 90",
    "120'ye kadar": "Up to 120",
    # sifreleme
    "AES-128/256 (opsiyonel), HTTPS, SNMPv3, RADIUS": "AES-128/256 (optional), HTTPS, SNMPv3, RADIUS",
    "Belirtilmemiş ('secure')": "Not stated ('secure')",
    "AES payload şifreleme (FIPS 197)": "AES payload encryption (FIPS 197)",
    "AES-256 payload (10 Gbps'e kadar)": "AES-256 payload (up to 10 Gbps)",
    "AES opsiyonlu SKU mevcut": "SKU with AES option available",
    "AES-256 radyo şifreleme; HTTPS/TLS/SSH/SNMPv3": "AES-256 radio encryption; HTTPS/TLS/SSH/SNMPv3",
    "Belirtilmemiş ('secured')": "Not stated ('secured')",
    "Gömülü şifreleme, 3 ayrı anahtar (bağımsız veri akışları)": "Embedded encryption, 3 separate keys (independent data streams)",
    # fips
    "FIPS 140-3 doğrulanmış (Sertifika #5107)": "FIPS 140-3 validated (Certificate #5107)",
    "FIPS 140-3 (Sertifika #5107)": "FIPS 140-3 (Certificate #5107)",
    "Datasheet'te belirtilmemiş": "Not stated in the data sheet",
    "Belirtilmemiş": "Not stated",
    "Sayfada belirtilmemiş": "Not stated on the page",
    "ORION ailesi FIPS uyumlu; NSA Type 1 / High-Grade opsiyonu (Gen 6 broşürü)":
        "ORION family is FIPS compliant; NSA Type 1 / High-Grade option (Gen 6 brochure)",
    "FIPS 140-3 Level 2 için tasarlanmış (Suite B); Type 1 opsiyonu": "Designed for FIPS 140-3 Level 2 (Suite B); Type 1 option",
    # cevresel_sertifika
    "MIL-STD-810G (şok, titreşim, sıcaklık), IP66/IP67": "MIL-STD-810G (shock, vibration, temperature), IP66/IP67",
    "MIL-STD-810G (titreşim, şok, daldırma, nem); IP sınıfı belirtilmemiş":
        "MIL-STD-810G (vibration, shock, immersion, humidity); IP rating not stated",
    "'Highly ruggedized', tek kutu mast montaj; standart belirtilmemiş": "'Highly ruggedized', single-box mast mount; standard not stated",
    "IP66; MIL-STD belirtilmemiş": "IP66; MIL-STD not stated",
    "Belirtilmemiş; -40…+60 °C test": "Not stated; tested at -40…+60 °C",
    "IP67, NEMA 4/4X; MIL-STD belirtilmemiş": "IP67, NEMA 4/4X; MIL-STD not stated",
    # eccm_antijam
    "Üreticinin taktik sayfasında anti-jam olarak: Dynamic Spectrum Optimization + tam zamanlı spektrum analizörü (girişimden kaçınma); frekans atlama yok":
        "Listed as anti-jam on the manufacturer's tactical page: Dynamic Spectrum Optimization + full-time spectrum analyser (interference avoidance); no frequency hopping",
    "Enhanced Interference Mitigation (EIM), ATPC, adaptif modülasyon; anti-jam/ECCM açıkça belirtilmemiş":
        "Enhanced Interference Mitigation (EIM), ATPC, adaptive modulation; anti-jam/ECCM not explicitly stated",
    "Tam bant ECCM radyo röle modu (detay yok)": "Full-band ECCM radio relay mode (no details)",
    "Dar huzme (E-band) doğal LPI/LPD avantajı; aktif anti-jam yok": "Narrow beam (E-band) gives inherent LPI/LPD advantage; no active anti-jam",
    "Dar huzme doğal LPI/LPD": "Narrow beam, inherent LPI/LPD",
    "Hızlı frekans atlama (EW ortamına dayanıklı)": "Fast frequency hopping (resilient in EW environments)",
    "Tam bant frekans atlama (konvansiyonel + adaptif), frekans kaçınma, darbe karıştırıcı koruması":
        "Full-band frequency hopping (conventional + adaptive), frequency avoidance, pulse jammer protection",
    "Frekans atlama + adaptif modülasyon (ECCM)": "Frequency hopping + adaptive modulation (ECCM)",
    "LPI/LPD ve anti-jam mekanizmaları, TDD/FDD ile girişim azaltma, Spectrum Scan":
        "LPI/LPD and anti-jam mechanisms, interference mitigation with TDD/FDD, Spectrum Scan",
    "Adaptif frekans atlama, adaptif güç kontrolü, otomatik frekans kontrolü, spektrum tarama, bant çeşitliliği, LPI/LPD":
        "Adaptive frequency hopping, adaptive power control, automatic frequency control, spectrum scanning, band diversity, LPI/LPD",
    "'Unrivalled protection against jamming and interference' (yöntem belirtilmemiş)":
        "'Unrivalled protection against jamming and interference' (method not stated)",
    "Frekans atlamalı ECCM, FEC, adaptif güç": "Frequency-hopping ECCM, FEC, adaptive power",
    "Düşük yan lob, dinamik kanal genişliği seçimi, adaptif MIMO; frekans atlama/anti-jam belirtilmemiş":
        "Low side lobes, dynamic channel width selection, adaptive MIMO; frequency hopping/anti-jam not stated",
    # degerlendirme
    "350M sınıfında en iyi belgelenmiş; gecikme sayısal verilmiş; uzun menzil. Tek yön 350 için asimetri ayarı şart.":
        "Best documented in the 350M class; latency given as a figure; long range. Needs an asymmetric setting for 350 one way.",
    "Askeri HCLOS standardı; TFS ile trafik analizi koruması. Gecikme verisi üreticiden istenmeli.":
        "Military HCLOS standard; TFS protects against traffic analysis. Latency data must be requested from the manufacturer.",
    "ECCM modu olan nadir yüksek kapasiteli ürün; ancak veri eski ve eksik, üreticiden güncel datasheet alınmalı.":
        "A rare high-capacity product with an ECCM mode; but the data is old and incomplete, a current data sheet is needed from the manufacturer.",
    "Yerli, ASELSAN projesi kapsamında TSK için geliştirildi; ihracat/lisans riski düşük. Gecikme ve şifreleme bilgisi Karel'den istenmeli.":
        "Made in Türkiye, developed for the Turkish Armed Forces under an ASELSAN project; low export/licence risk. Latency and encryption details must be requested from Karel.",
    "2.5G hedefine en yakın yerli seçenek (2 Gbps). 2.5G için 2+0 veya aggregasyon değerlendirilmeli.":
        "The option made in Türkiye closest to the 2.5G target (2 Gbps). Consider 2+0 or aggregation for 2.5G.",
    "FIPS 140-3 olan az sayıdaki ticari linkten; uzun menzilli alt bantlarla (6–11 GHz) 2.5G'ye yakın tek link.":
        "One of the few commercial links with FIPS 140-3; the only link near 2.5G with long-range lower bands (6–11 GHz).",
    "2.5G için en güçlü aday: E-band kapasitesi + MB yedek (yağmurda düşmez). Menzil kısa (~10 km).":
        "Strongest candidate for 2.5G: E-band capacity + MB backup (does not drop in rain). Short range (~10 km).",
    "Yüksek kapasite, AES-256; FIPS ve MIL-STD yok. Sabit tesis/üs içi kısa hatlar için.":
        "High capacity, AES-256; no FIPS or MIL-STD. For short links inside fixed sites/bases.",
    "Uzun menzilli alt bantlarda yüksek kapasite; askeri sertifika verisi eksik.":
        "High capacity in long-range lower bands; military certification data is missing.",
    "Kısa mesafede çok yüksek kapasite; menzil/kullanılabilirlik verisi olan tek E-band ürünü.":
        "Very high capacity over short distances; the only E-band product with range/availability data.",
    "Güvenlik odaklı 'Assured' sürüm; 350M için rahat, 2.5G için 2 taşıyıcı gerekir.":
        "Security-focused 'Assured' version; comfortable for 350M, needs 2 carriers for 2.5G.",
    "Operatör sınıfı; askeri güvenlik sertifikası verisi yok. Referans/kıyas için.":
        "Carrier grade; no military security certification data. For reference/comparison.",
    "Kapasite eşiğin altında ama gerçek frekans atlamalı ECCM var; elektronik harp riski yüksek hatlarda yedek.":
        "Capacity is below the threshold but it has true frequency-hopping ECCM; a backup for links with high electronic warfare risk.",
    "En güçlü ECCM ve tam MIL-STD seti; kapasite düşük. Komuta/kontrol yedek hattı için.":
        "Strongest ECCM and a full MIL-STD set; low capacity. For a command/control backup link.",
    "ECCM odaklı; kapasite eşiğin çok altında.": "ECCM focused; capacity is far below the threshold.",
    "350M + aktif anti-jam koşulunu en iyi karşılayan ürün. ABD Ordusu kullanıyor. Gecikme ve tek yön kapasite RFI ile teyit edilmeli.":
        "Best match for the 350M + active anti-jam requirement. Used by the US Army. Latency and one-way capacity must be confirmed with an RFI.",
    "Aktif frekans atlama + MIL-STD-810H/461G + LPI/LPD. 350M sınıfının en sağlam askeri adayı; 400 Mbps'in yönü teyit edilmeli.":
        "Active frequency hopping + MIL-STD-810H/461G + LPI/LPD. The most solid military candidate in the 350M class; the direction of the 400 Mbps must be confirmed.",
    "NATO sınıfı aday; kapasite doğrulanamadı. Thales'ten datasheet istenmeli.":
        "NATO-class candidate; capacity could not be verified. A data sheet must be requested from Thales.",
    "Eşik altı.": "Below the threshold.",
    "Düşük gecikme (<2.5 ms), AES-256, uzun menzil; FIPS, MIL-STD ve aktif anti-jam yok. Modülasyon bazlı Rx hassasiyeti yayımlanmamış, RADWIN'den istenmeli.":
        "Low latency (<2.5 ms), AES-256, long range; no FIPS, MIL-STD or active anti-jam. Rx sensitivity per modulation is not published; it must be requested from RADWIN.",
    # radyo_modlari: bant, modulasyon, kosul
    "4.7 GHz (üretici ölçüm frekansı)": "4.7 GHz (manufacturer's test frequency)",
    "BPSK (1/2 kanal)": "BPSK (1/2 channel)",
    "BPSK (1/4 kanal)": "BPSK (1/4 channel)",
    "BER 10^-6; kapasite çerçeve boyuna göre değişir": "BER 10^-6; capacity varies with frame size",
    "Tek/çift = tek/çift veri akışı (payload). Kapasite 5 km'de; kaynak yönü belirtmiyor, TDD'de iki yönün toplamı sayılmalı":
        "Single/dual = single/dual data stream (payload). Capacity at 5 km; the source does not state the direction, for TDD treat it as the total of both directions",
    "BER 10^-6, tipik değer, OMT; garanti için Tx -2 dB, hassasiyet +2 dB. Kapasite çift kanal (tek kanal yarısı)":
        "BER 10^-6, typical value, OMT; for guaranteed values Tx -2 dB, sensitivity +2 dB. Capacity is dual channel (single channel is half)",
    "BER 10^-6, tipik değer, OMT; garanti için Tx -2 dB, hassasiyet +2 dB. Kapasite çift kanal (tek kanal yarısı); 80 MHz yalnızca U6":
        "BER 10^-6, typical value, OMT; for guaranteed values Tx -2 dB, sensitivity +2 dB. Capacity is dual channel (single channel is half); 80 MHz only on U6",
    "Kaynakta yalnızca en düşük ve en yüksek modülasyon var; ara kademeler ve BPSK hızı yok":
        "The source gives only the lowest and highest modulation; no intermediate steps or BPSK rate",
    "Tx gücü kaynakta yalnızca CPM için (+36 dBm); QAM gücü üreticiden istenmeli":
        "The source gives Tx power only for CPM (+36 dBm); QAM power must be requested from the manufacturer",
}
# '16QAM 0.63 tek' / '... cift': tek ya da cift veri akisi
_STREAM = {" tek": " single", " çift": " dual"}


def tr(text):
    """DB metninin Ingilizcesi; karsiligi yoksa (ya da metin degilse) degerin kendisi."""
    if not isinstance(text, str):
        return text
    if text in EN:
        return EN[text]
    for old, new in _STREAM.items():
        if text.endswith(old) and text[:1].isalnum() and ("QAM " in text or "PSK " in text):
            return text[:-len(old)] + new
    return text
