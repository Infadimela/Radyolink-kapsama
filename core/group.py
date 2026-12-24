"""Cok verici -> tek alici (baz) grubu icin ozet hesaplar.

Her verici-baz hatti ayri link olarak analiz edilir; burada yalnizca grubun tamamini
ilgilendiren iki kontrol yapilir: vericilerin bazdan gorulen aci yayilimi (anten secimi)
ve ayni frekansi kullanan vericiler (karsilikli girisim riski).
"""
from __future__ import annotations


def azimuth_spread_deg(azimuths):
    """Tum azimutlari iceren en dar yayin genisligi (derece). 350 ve 10 icin 20 doner."""
    a = sorted(x % 360 for x in azimuths)
    if len(a) < 2:
        return 0.0
    gaps = [b - c for b, c in zip(a[1:], a[:-1])] + [360 - a[-1] + a[0]]
    return 360.0 - max(gaps)


def cochannel_groups(freqs, tol_ghz=0.0005):
    """freqs: [(ad, f_ghz)] -> ayni merkez frekansi kullanan ad listeleri (en az 2 uyeli).

    Kanal genisligi bilinmedigi icin komsu kanal cakismasi denetlenmez.
    """
    out, last = [], None
    for name, f in sorted(freqs, key=lambda x: x[1]):
        if last is not None and f - last <= tol_ghz:
            out[-1].append(name)
        else:
            out.append([name])
        last = f
    return [g for g in out if len(g) > 1]
