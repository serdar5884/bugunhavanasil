"""Okul tatili Reels'i, kırmızı siyah "SON DAKİKA" düzeninde (Serdar, 27 Ara 2026). Kurallar aynı: ilk sayfada yalnız kaç ilde
tatil olduğu (il / ilçe adı yok), sonraki sayfalarda adlar tek tek belirir, valilik karar kartı yok."""
import datetime
from PIL import Image, ImageDraw
import haber_kirmizi as hk
from haber_kirmizi import Haber, X0, X1, W, SARI, KART, FPS
from hava_bot import font, metni_sigdir
from tasarim import cam_kart

ALT, ARALIK = 1430, .34  # gövdenin alt sınırı; adların arka arkaya gelme aralığı (sn)
YER = 640                # bir sayfada satırlara ayrılan yükseklik
_D = ImageDraw.Draw(Image.new("L", (1, 1)))


def haber(iller, gun, simdi, anons, paragraf):
    """okul_tatil etiketleri ('Kars', 'Bolu (Gerede, Mengen)', 'Sakarya (yalnızca taşımalı eğitim)') -> haber kaydı"""
    tas = [x for x in iller if "taşımalı" in x]; n = len(iller) - len(tas); g = "BUGÜN" if gun == simdi.date() else "YARIN"
    return dict(okul=True, baslik=["OKULLAR", "TATİL!"] if n else ["TAŞIMALI", "EĞİTİME ARA!"], serit=f"{g} {n or len(tas)} İLDE", sayi=n or len(tas), tarih=gun, sahne="karli", ek_kar=True,
                iller=list(iller), anons=anons, cumleler=[paragraf.strip()], vurgu=[str(n or len(tas))], kutular=[], kaynak="Kaynak: Valilik açıklamaları")


def _bol(metin, f, en):
    out, s = [], ""
    for p in metin.split(", "):
        a = f"{s}, {p}" if s else p
        if s and _D.textlength(a, font=f) > en: out.append(s + ","); s = p
        else: s = a
    return out + [s]


def sayfalar(iller):
    """[(başlık, [satır, ...], sütun)]; satır: (il, [alt satırlar], yükseklik)"""
    tam = [x for x in iller if " (" not in x]; ilce = [x for x in iller if " (" in x and "taşımalı" not in x]; tas = [x.split(" (")[0] for x in iller if "taşımalı" in x]; out = []
    def adlar(b, xs):
        sut = 1 if len(xs) <= 6 else 2; sig = 6 * sut; k = -(-len(xs) // sig); boy = -(-len(xs) // k) if k else 1
        for i in range(0, len(xs), boy): out.append((b + (" (devam)" if i else ""), [(x, [], 94) for x in xs[i:i + boy]], sut))
    adlar("İl genelinde tatil", tam)
    grup, h = [], 0; ilk = True
    def kapat():
        nonlocal grup, h, ilk
        if grup: out.append(("İlçe bazında tatil" + ("" if ilk else " (devam)"), grup, 1)); grup, h, ilk = [], 0, False
    for x in ilce:
        il, ic = x.split(" (", 1); sat = _bol(ic.rstrip(")"), font("Bold", 34), X1 - X0 - 60); hx = 78 + 44 * len(sat) + 10
        if grup and h + hx > YER: kapat()
        grup.append((il, sat, hx)); h += hx + 12
    kapat(); adlar("Okullar açık, taşımalı eğitime ara", tas)
    return out


def zamanla(o, sureler):
    """sureler: [anons, kapanış]; ilk sayfa ~3 sn, sayfalar konuşma bitene kadar yayılır, kapanış sonda"""
    sf = sayfalar(o["iller"]); an, kap = sureler[0], sureler[-1]; ilk = 3.0
    d = [.35 + ARALIK * len(s) + (2.0 if any(x[1] for x in s) else 1.4) + .30 * sum(len(x[1]) for x in s) for _, s, _ in sf]
    carp = max(1, (.5 + an + .4 - ilk) / sum(d)); d = [x * carp for x in d]; bas, t = [], ilk
    for x in d: bas.append(t); t += x
    return {"bas": [.5, t + .1], "cumle": [], "kapanis": t + .1, "toplam": t + kap + 1.0, "sayfa": bas}


class Okul(Haber):
    def govde(self, y):
        o = self.o; self.y = y; self.sf = sayfalar(o["iller"]); self.ilk = Image.new("RGBA", (W, hk.H)); d = ImageDraw.Draw(self.ilk)
        # ilk sayfa: büyük sayı + kısa açıklama; ad yazılmaz
        cam_kart(self.ilk, (X0, y, X1, ALT), 26, renk=KART, opak=228); d = ImageDraw.Draw(self.ilk); m = (X0 + X1) / 2
        d.text((m + 5, y + 176 + 6), str(o["sayi"]), font=font("ExtraBold", 300), fill=(0, 0, 0, 160), anchor="mm"); d.text((m, y + 176), str(o["sayi"]), font=font("ExtraBold", 300), fill=SARI, anchor="mm")
        s = "İLDE OKULLAR TATİL" if o["baslik"][0] == "OKULLAR" else "İLDE TAŞIMALI EĞİTİME ARA"
        d.text((m, y + 350), s, font=metni_sigdir(d, s, "ExtraBold", 62, X1 - X0 - 60), fill="white", anchor="mm")
        for fs in range(40, 25, -1):
            f = font("SemiBold", fs); sat = hk.Haber._diz(d, o["cumleler"], f, X1 - X0 - 80, int(fs * 1.34))[0]; h = sat[-1][2] + int(fs * 1.34)
            if y + 410 + h <= ALT - 90: break
        for k, x, yy, w in sat: d.text((X0 + 40 + x, y + 410 + yy), k, font=f, fill=(255, 236, 236))
        d.text((m, ALT - 42), "İller ve ilçeler birazdan »", font=font("ExtraBold", 36), fill=SARI, anchor="mm")

    def ust_kat(self, img, t, z):
        img = super().ust_kat(img, t, z); i = next((k for k in range(len(z["sayfa"]) - 1, -1, -1) if t >= z["sayfa"][k]), None)
        if i is None: img.paste(self.ilk, (0, 0), self.ilk); return img
        b, sat, sut = self.sf[i]; t0 = z["sayfa"][i]; kat = Image.new("RGBA", img.size); d = ImageDraw.Draw(kat)
        fk = font("ExtraBold", 40); ew = int(d.textlength(b, font=fk)) + 56
        kat.alpha_composite(hk.sd._katla(ew + 12, 62, lambda dd, S, s: dd.polygon(S(hk.sd._egik(0, 0, ew, 62)), fill=(214, 10, 24, 255))), (X0, int(self.y + 4))); d.text((X0 + 32, self.y + 35), b, font=fk, fill="white", anchor="lm")
        gap = 12; kw = (X1 - X0 - gap * (sut - 1)) / sut; y = self.y + 84; dik = min(1.0, (ALT - y) / max(1, sum(s[2] + gap for s in sat[::sut])))
        for k, (il, alt, h) in enumerate(sat):
            a = max(0, min(1, (t - t0 - .15 - k * ARALIK) / .3)); a = 1 - (1 - a) ** 3; hh = h * dik; x = X0 + (k % sut) * (kw + gap)
            if a > 0:
                p = Image.new("RGBA", img.size); yy = y + (1 - a) * 36; cam_kart(p, (x, yy, x + kw, yy + hh), 20, renk=KART, opak=235); dd = ImageDraw.Draw(p)
                fi = metni_sigdir(dd, il, "ExtraBold", 56 if sut == 1 else 46, kw - 56); dd.rounded_rectangle([x + 14, yy + 16, x + 22, yy + hh - 16], radius=4, fill=SARI)
                dd.text((x + 40, yy + (hh / 2 if not alt else 42)), il, font=fi, fill=SARI if alt else "white", anchor="lm")
                for j, s in enumerate(alt): dd.text((x + 40, yy + 78 + j * 44), s, font=font("Bold", 34), fill="white")
                if a < 1: p.putalpha(p.getchannel("A").point(lambda v: int(v * a)))
                kat.alpha_composite(p)
            if k % sut == sut - 1 or k == len(sat) - 1: y += hh + gap
        img.paste(kat, (0, 0), kat); return img
