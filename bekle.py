"""Paylaşımları güne yayar (Serdar, 26 Ara 2026: "Yarım saatte bir").
  python bekle.py 07:30    TR saati 07:30'dan önceyse o saate kadar bekler, geçtiyse hemen döner
Elle erken çalıştırılırsa sonsuza dek beklememek için 2 saatten uzak saatlerde beklemez."""
import datetime, sys, time

TR = datetime.timezone(datetime.timedelta(hours=3))
BASLANGIC = datetime.date(2026, 12, 26)  # 26 Aralık akşamı eski saatlerinde kaldı
EN_COK = 2 * 3600


def sure(saat, simdi):
    h, m = map(int, saat.split(":"))
    s = (simdi.replace(hour=h, minute=m, second=0, microsecond=0) - simdi).total_seconds()
    return s if simdi.date() >= BASLANGIC and 0 < s <= EN_COK else 0


if __name__ == "__main__":
    s = sure(sys.argv[1], datetime.datetime.now(TR))
    print(f"{sys.argv[1]} için {s / 60:.0f} dk bekleniyor", flush=True)
    time.sleep(s)
