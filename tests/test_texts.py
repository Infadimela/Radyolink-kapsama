"""Arayuzde Turkce metin kalmadigini denetler (kod yorumlari ve ic alan adlari Turkce olabilir)."""
import os, re, sys
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
from api import Api
from core.db import load_products
from core.options import auto_options, parse_bands
from core.texts_en import tr

DB = os.path.join(ROOT, "data", "radyolink_urunler.db")
# Turkce harfler ve ASCII yazilabilen sik Turkce sozcukler; TÜBİTAK/BİLGEM ve Türkiye ozel addir
LETTERS = re.compile("[çğışöüÇĞİŞÖÜ]")
WORDS = re.compile(r"\b(ve|veya|ile|yok|var|evet|kadar|kanal|nokta|frekans|bant|maks|tek|harici|entegre|adaptif|opsiyon\w*|"
                     r"toplam|kademe|belirtilmemis|kaynak\w*|modulasyon|hassasiyet\w*|kapasite|dahil|dupleks|parabol)\b", re.I)


def _check(text, where):
    t = re.sub(r"TÜBİTAK|BİLGEM|Türkiye", "", str(text or ""))
    assert not LETTERS.search(t) and not WORDS.search(t), f"{where}: {text}"


def test_product_texts_are_english():
    api = Api({"db_path": DB})
    for p in load_products(DB):
        info = api.product_info(p.id)
        _check(info["label"], p.id)
        for lab, val in info["fields"]:
            _check(lab, p.id)
            if not str(val).startswith("http"):
                _check(val, (p.id, lab))
        for row in info["modlar"]:
            _check(row[0], p.id); _check(row[2], p.id)
        for k in info["mod_kosul"]:
            _check(k, p.id)
        for o in auto_options(p):
            for k in ("ad", "notlar", "bant", "modulasyon"):
                _check(o.get(k), (p.id, k))


def test_ceviri_ayristirmayi_ve_kimlikleri_degistirmez():
    ps = {p.id: p for p in load_products(DB)}
    assert ps[1].raw["topoloji"].startswith("Nokta-nokta") and ps[1].multipoint
    # Kayitli projeler secenegi kimligiyle bulur: kimlik kaynak metinden uretilir, cevrilmez
    o = [x for x in auto_options(ps[1]) if x["modulasyon"] == "64QAM 0.92 dual"][0]
    assert o["id"].endswith("64QAM 0.92 çift")
    assert tr("bilinmeyen metin") == "bilinmeyen metin" and tr(None) is None and tr(5) == 5
    assert [f for f, _ in parse_bands(ps[1].raw["frekans_bandi"])] == [5.1375]


def test_web_has_no_turkish_letters():
    for name in ("index.html", "app.js"):
        with open(os.path.join(ROOT, "web", name), encoding="utf-8") as f:
            for n, line in enumerate(f, 1):
                assert not LETTERS.search(line), f"{name}:{n}: {line.strip()}"
