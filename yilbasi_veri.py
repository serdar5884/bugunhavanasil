"""Yılbaşı haberi için ham MGM verisi (paylaşmaz): 81 ilin 5 günlük tahmini ve MeteoUyarı"""
import datetime, json, sys
import ulke_bot, uyari_bot
simdi = datetime.datetime.now(ulke_bot.TR).isoformat(timespec="minutes")
json.dump({"okundu": simdi, "tahmin": ulke_bot.tum_tahminler(), "uyari": uyari_bot.mgm_uyarilar()}, open(sys.argv[1], "w"), ensure_ascii=False, indent=0)
