# Örnek Kullanım Senaryoları (v3.2.5)

## 1. Sohbette Belge Okutma (Antigravity / Codex / Claude Code)
Belge görselini yükleyip şu istemlerden birini yazabilirsiniz:

- **Standart Akademik Okuma:**
  > `Bu Osmanlıca belgeyi Osmanlıca Uzmanı becerisiyle 11 aşamalı akışa göre oku; satır numaralı transkripsiyon, günümüz Türkçesine sadeleştirme ve diplomatik notları ayrı bölümlerde ver.`
- **Siyâkat Maliye Kaydı ve Yekûn Sağlaması:**
  > `Bu tahrir/maliye kaydındaki siyâkat rakamlarını siyakat_coz aracıyla doğrula ve kalem toplamlarını beyan edilen yekûn ile karşılaştır.`
- **Tarih, Ricâl ve Diplomatik Yapı Kontrolü:**
  > `Belgedeki Hicrî tarihi Milâdîye çevir, 36 padişah ve 1.300+ Osmanlı & yabancı ricâl kronolojisi ile diplomatik şablon uyumluluğunu metin_dogrula ile denetle.`

## 2. Kurulum Profilleri

```bash
# Standart hafif kurulum (MIT çekirdek, OpenCV, 17 MCP aracı)
python3 kurulum.py --client antigravity

# Akademik sinirsel dil modelleri profili (ticari olmayan Helsinki MLM/NER/Translit)
python3 kurulum.py --client antigravity --profile academic-nlp

# Yerel HTR / gelişmiş görüntü profili (Azra / CHURRO-3B / Kraken / YOLO kancaları)
python3 kurulum.py --client antigravity --profile local-htr
```

## 3. Doğrudan Komut Satırı (CLI) Örnekleri

```bash
# Sözlük sorgusu (otomatik lugatim.com bağlantısı ile)
python3 osmanlica_sorgula.py --kelime ferman

# Noktasız / silik kelime için rasm iskeleti araması
python3 skills/osmanlica-uzmani/scripts/rasm_ara.py "فرمان"

# Yer adı araması
python3 skills/osmanlica-uzmani/scripts/yer_adi_ara.py "Turgudlu"

# Çift / N-yönlü çoklu okuma konsensüsü + morfoloji + diplomatik şablon + tarihsel tutarlılık
python3 skills/osmanlica-uzmani/scripts/post_ocr_dogrula.py \
  --okumalar "Devlet-i Aliyye fermanı" "Devlet-i Aliyye fermanı" "Devlet-i Aliyye beratı" \
  --metin "Sultan Abdülhamid devrinde Devlet-i Aliyye fermanı" \
  --belge-turu ferman \
  --hicri-yil 1314 \
  --json

# Siyâkat yekûn (defter toplamı) sağlaması
python3 skills/osmanlica-uzmani/scripts/siyakat.py yekun 1000 500 250 --yekun 1750

# PAGE-XML içe aktarım / IIIF v2-v3 manifest çözümleme
python3 skills/osmanlica-uzmani/scripts/pagexml_iiif.py import-pagexml ornek.xml
python3 skills/osmanlica-uzmani/scripts/pagexml_iiif.py parse-iiif manifest.json

# Dönmeye dayanıklı mühür parmak izi ve katalog eşleştirme (lite veya isteğe bağlı seal/dinov2)
python3 skills/osmanlica-uzmani/scripts/muhur_eslestir.py --gorsel muhur.png --katalog muhurler.json --backend lite
```
