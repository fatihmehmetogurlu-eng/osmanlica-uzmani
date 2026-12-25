# Örnek Kullanım Senaryoları

## 1. Sohbette Belge Okutma (Antigravity / Codex / Claude Code)
Belge görselini yükleyip şu istemlerden birini yazabilirsiniz:

- **Standart Akademik Okuma:**
  > `Bu Osmanlıca belgeyi Osmanlıca Uzmanı becerisiyle 11 aşamalı akışa göre oku; satır numaralı transkripsiyon, günümüz Türkçesine sadeleştirme ve diplomatik notları ayrı bölümlerde ver.`
- **Siyâkat Maliye Kaydı:**
  > `Bu tahrir/maliye kaydındaki siyâkat rakamlarını siyakat_coz aracıyla doğrula ve akçe toplamlarını kontrol et.`
- **Tarih ve Ricâl Kontrolü:**
  > `Belgedeki Hicrî tarihi Milâdîye çevir, padişah/ricâl uyumluluğunu post_ocr_dogrula ile denetle.`

## 2. Doğrudan Komut Satırı (CLI) Örnekleri

```bash
# Sözlük sorgusu (otomatik lugatim.com bağlantısı ile)
python3 osmanlica_sorgula.py --kelime ferman

# Noktasız / silik kelime için rasm iskeleti araması
python3 skills/osmanlica-uzmani/scripts/rasm_ara.py "فرمان"

# Yer adı araması
python3 skills/osmanlica-uzmani/scripts/yer_adi_ara.py "Turgudlu"

# Çift okuma konsensüsü + morfoloji + tarihsel tutarlılık kontrolü
python3 skills/osmanlica-uzmani/scripts/post_ocr_dogrula.py \
  --okuma-a "Devlet-i Aliyye fermanı" \
  --okuma-b "Devlet-i Aliyye beratı" \
  --metin "Sultan Abdülhamid devrinde Devlet-i Aliyye fermanı" \
  --hicri-yil 1314 \
  --json
```
