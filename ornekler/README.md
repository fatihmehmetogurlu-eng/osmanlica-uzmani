# Örnekler ve Hızlı Doğrulama

Bu klasör, kurulumdan sonra sistemin **hem görsel ön-işleme hem de çözümleme/doğrulama araçlarını** hemen test edebilmeniz için hazırlanmış temiz örnekleri içerir.

## İçerik
- **`Y.A.RES.00083.00078.001.jpg`** — Gerçek Osmanlı arşiv belgesi tıpkıbasımı (Sadâret Tezkiresi, Bâb-ı Âlî Rik‘ası, 15 Kasım 1896).
- **`Y.A.RES.00083.00078.001_cozumleme_raporu.pdf`** — Bu belge için sistem tarafından üretilen 4 sayfalık tam akademik çözümleme ve latinizasyon raporu (6 bölümlü format, TTK/TDV ilmî transkripsiyon, standart Latin harfli okunuş, sadeleştirme, Hicrî–Rûmî–Milâdî çapraz doğrulama, mimârî arşın metrik dönüşümleri ve lügatçe/paleografik teyit tablosu).
- `ornek_1_arzuhal_cikti.md` — Tipik bir Bâb-ı Âlî yazışması için beklenen **6 bölümlü standart akademik çözümleme** çıktısı (takvim doğrulaması ve şüpheli okumalar tablosuyla).
- `ornek_2_kitabe_ebced.md` — Kitâbe tarih düşürme (`بلدة طيبة` → H. 857 / M. 1453) ve Siyâkat rakam (`125.125`) doğrulama örnekleri.
- `ornek_belge_test.png` — `belge_hazirla.py` ve `satir_bol.py` araçlarını hemen deneyebileceğiniz sentetik test görseli.

## Hızlı Test Komutları
```bash
# 1. Görsel ön-işleme (Sauvola + CLAHE + şeritler + ±55° derkenar)
python3 skills/osmanlica-uzmani/scripts/belge_hazirla.py ornekler/ornek_belge_test.png --sauvola --outdir ./ciktilar/ornek_parcalar

# 2. Eğimli satır bölütleme (S.1, S.2...)
python3 skills/osmanlica-uzmani/scripts/satir_bol.py ornekler/ornek_belge_test.png --outdir ./ciktilar/ornek_satirlar --kes --egri-duzlestir

# 3. Hicrî–Rûmî çapraz doğrulama
python3 skills/osmanlica-uzmani/scripts/takvim_cevir.py --hicri "25 Şevvâl 311" --rumi "19 Nisan 310"

# 4. Ebced hesabı
python3 skills/osmanlica-uzmani/scripts/ebced_hesapla.py "بلدة طيبة" --hedef-yil 857

# 5. Siyâkat rakam çözümleme
python3 skills/osmanlica-uzmani/scripts/siyakat.py coz 100 5 20000 100 5 20
```
