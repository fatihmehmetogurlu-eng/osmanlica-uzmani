# Örnek 2 — Kitâbe Ebced Hesabı ve Siyâkat Rakam Doğrulaması

## A. Ebced-i Kebîr (Tarih Düşürme) Örneği
Komut:
```bash
python3 skills/osmanlica-uzmani/scripts/ebced_hesapla.py "بلدة طيبة" --hedef-yil 857
```
Beklenen özet:
- **Ebced-i Kebîr (Tâm):** `857` (Hicrî 857 ≈ Milâdî **1453**)
- **Ebced-i Menkût (Cevherî / Noktalı):** `814`
- **Ebced-i Mühmel (Noktasız):** `43`

## B. Siyâkat Rakamı Çözümleme ve Yazma
Komut:
```bash
python3 skills/osmanlica-uzmani/scripts/siyakat.py coz 100 5 20000 100 5 20
python3 skills/osmanlica-uzmani/scripts/siyakat.py yaz 125125
```
Beklenen sonuç:
- **Okunan Sayı:** `125.125` (*Yüz Yirmi Beş Bin Yüz Yirmi Beş*)
- **Kanonik Dizi (Sağdan Sola):** `100 + 5 + 20000 + 100 + 5 + 20` (`kanonik_mi: true`)
