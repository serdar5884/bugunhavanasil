# Bugün Hava Nasıl? – Türkiye bölge bölge hava durumu botu

Meteoroloji Genel Müdürlüğü (MGM) verileriyle her sabah 7 coğrafi bölge için Instagram görseli üretir;
her 30 dakikada MGM uyarılarını, hava haberlerini ve okul tatili duyurularını kontrol eder.

| Dosya | Görev |
|---|---|
| `hava_bot.py` | 7 bölge görseli + açıklama metni (`--demo`, `--gun 2`) |
| `uyari_bot.py` | Turuncu/kırmızı uyarı hikâye ve gönderi görselleri (`--demo`, `--kesif`, `--min-seviye`) |
| `okul_tatil.py` | Okul tatili duyuruları (Claude teyidinden geçmeyen il paylaşılmaz) |
| `.github/workflows/` | Günlük (07:17) ve saatlik otomatik çalışma |
| `durum.json` | Daha önce paylaşılan uyarılar (tekrar paylaşmamak için) |

Veri kaynağı: MGM (mgm.gov.tr). Kapalı yol paylaşımları kaldırıldı.
