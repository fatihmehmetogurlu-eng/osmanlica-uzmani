# Siyakat Algoritması (Siyâkat Rehberi – "Siyakat Sayıları" uygulaması)

Bu belge, uygulamadaki `SiyakatLogic` sınıfının (bkz. `kaynak-uygulama/lib/main.dart`) kurallarını
kod okumadan uygulanabilecek biçimde anlatır. Python/JS portları (`scripts/`) bu kuralların birebir
karşılığı olarak uyarlanmıştır. Kaynak projedeki 1524 örnek bu pakete dahil değildir; bu pakette test sonucu iddia edilmez.

> **Gösterim:** "dizi" = yazım sırası. **İlk eleman en sağdaki işarettir.** Örneğin `100 + 5 + 20` dizisi
> kâğıtta sağdan sola `[100] [5] [20]` diye durur; soldan sağa bakıldığında `[20] [5] [100]` görünür.

---

## 1. İşaret envanteri

| Sınıf | İşaretler | Görev |
|---|---|---|
| Birler | 1 … 9 | temel |
| Onlar | 10 … 90 | temel |
| Yüzler | 100 … 900 | temel |
| Binler | 1.000 … 9.000 | **bin formu** (taban 1…9 + elf) |
| On binler | 10.000 … 90.000 | **bin formu** (taban 10…90 + elf) |
| Yüz binler | 100.000 … 900.000 | **bin formu** (taban 100…900 + elf) |
| merre mie elf | `merremieelf` | **×100.000** çarpanı |
| Büyük etiketler | `1000000`, `10000000`, `100000000`, `1000000000` | ≥ 100 milyarda kesim çarpanı |
| Bitişik büyük formlar | 2.000.000 … 90.000.000.000 (görseller) | `X + merremieelf` zincirinin bitişik yazılmış hâli |
| Varyant | `4_alt` | 4'ün alternatif yazımı |

Bin formu, tabanın ardına **elf** (ألف) kuyruğunun bitişmesiyle oluşur. Görsellerde bu kuyruk,
işaretin solunda "ال"‑benzeri dik çizgiler ve altta uzanan bir çanak olarak görünür
(`1000.png` yalnızca elf'in kendisidir).

---

## 2. Sayı → Siyakat (yazma)

### 2.1 Üç haneli grup ("hut motoru")
Bir grup `d = Y·100 + O·10 + B` için:
1. `Y > 0` ise `Y·100` yaz,
2. `B > 0` ise `B` yaz,
3. `O > 0` ise `O·10` yaz.

→ **YÜZ, BİR, ON** sırası. Örnek: `347 = 300 + 7 + 40`, `305 = 300 + 5`, `340 = 300 + 40`, `47 = 7 + 40`.

**Bin çarpanı** (grup binler grubu ise): grubun **son** işareti ×1000 yapılır (bin formuna çevrilir).
- `125` bin → `100 + 5 + 20` → son işaret `20` → `20000` ⇒ `100 + 5 + 20000`
- `3` bin → `3000`; `11` bin → `1 + 10000`; `100` bin → `100000`; `250` bin → `200 + 50000`
- **İstisna – 101…901 bin** (`Y > 0`, `O = 0`, `B = 1`): son işaret değiştirilmez, ayrıca `1000` (elf) eklenir:
  `101.000 = 100 + 1 + 1000`, `901.000 = 900 + 1 + 1000`.

### 2.2 Temel tahlil (< 1.000.000)
`binler = n ÷ 1000`, `birler = n mod 1000` → önce binler grubu (bin çarpanıyla), sonra birler grubu.
`125.125 = 100 + 5 + 20000 + 100 + 5 + 20`

### 2.3 Milyonlar: merre mie elf (1.000.000 ≤ n < 100.000.000.000)
`q = n ÷ 100.000`, `r = n mod 100.000`
→ `temel_tahlil(q) + merremieelf + temel_tahlil(r)` (r = 0 ise son kısım yok).

| Sayı | q | Dizi |
|---|---|---|
| 1.000.000 | 10 | `10 + merremieelf` |
| 2.000.000 | 20 | `20 + merremieelf` |
| 12.500.000 | 125 | `100 + 5 + 20 + merremieelf` |
| 125.000.000 | 1250 | `1000 + 200 + 50 + merremieelf` |
| 1.234.567 | 12 | `2 + 10 + merremieelf + 4 + 30000 + 500 + 7 + 60` |
| 12.345.678.901 | 123456 | `100 + 3 + 20000 + 400 + 6 + 50 + merremieelf + 8 + 70000 + 900 + 1` |

### 2.4 ≥ 100.000.000.000: büyük etiketler
| Aralık | bölen / etiket |
|---|---|
| 100 milyar ≤ n < 1 trilyon | `1000000` |
| 1 trilyon ≤ n < 10 trilyon | `10000000` |
| 10 trilyon ≤ n < 100 trilyon | `100000000` |
| n ≥ 100 trilyon | `1000000000` |

`q = n ÷ bölen` (daima 100.000 – 999.999), `r = n mod bölen`
→ `temel_tahlil(q) + etiket + siyakat(r)` (r, yukarıdaki kurallarla **özyinelemeli** yazılır).

Örnek – `123.456.789.012.345`: q = 123456, etiket `1000000000`, r = 789.012.345 →
`100 + 3 + 20000 + 400 + 6 + 50 + 1000000000 + 7000 + 800 + 90 + merremieelf + 2 + 10000 + 300 + 5 + 40`

Uygulamanın tasarım sınırı 999.999.999.999.999'dur.

---

## 3. Siyakat → Sayı (ters çözüm / okuma)

Üç sayaç tutun: **toplam**, **kesim** (son büyük çarpandan beri), **bekleyen** (son bin formundan beri).
Diziyi baştan (en sağdan) sona işleyin:

| Gelen işaret | İşlem |
|---|---|
| 1…900 (temel) | `bekleyen += değer` (grup içi sıra YÜZ→BİR→ON olmalı) |
| Bin formu `k×1000` | `kesim += (bekleyen + k) × 1000`; `bekleyen = 0` |
| `1000` ve bekleyen > 0 (101 bin istisnası) | `kesim += bekleyen × 1000`; `bekleyen = 0` |
| `merremieelf` | `toplam += (kesim + bekleyen) × 100.000`; `kesim = bekleyen = 0` |
| Büyük etiket E ve `kesim + bekleyen ≥ 100.000` | `toplam += (kesim + bekleyen) × E`; sıfırla |
| Bitişik büyük form V (ör. 2.000.000) | `toplam += (kesim + bekleyen + V/100.000) × 100.000`; sıfırla |

Sonuç = `toplam + kesim + bekleyen`.

**El ile örnek** – `100 + 5 + 20000 + 400 + 6 + 50 + merremieelf + 8 + 70000 + 900 + 1`:
- 100, 5 → bekleyen 105 → `20000` (k=20): kesim = (105+20)×1000 = 125.000
- 400, 6, 50 → bekleyen 456 → merre mie elf: toplam = (125.000+456)×100.000 = 12.545.600.000
- 8 → `70000` (k=70): kesim = 78.000 → 900, 1 → bekleyen 901
- Sonuç: 12.545.600.000 + 78.000 + 901 = **12.545.678.901**

### 3.1 Denetim (çok önemli)
Bulunan sayıyı tekrar §2 ile yazın. **Okunan dizi bu kanonik diziyle aynı değilse** okuma/bölütleme
hatalı olabilir; `scripts/siyakat.py coz` bunu otomatik yapar ve uyarır. Tipik işaretler:
- Aynı grupta iki "birler" ya da iki "onlar" işareti → büyük ihtimalle bir bağlantı çizgisi rakam sanıldı.
- Grup içinde ONLAR, BİRLER'den önce geldi → sıra bozuk; bölütlemeyi yeniden yapın.
- Bin formundan sonra yine aynı gruptan işaret → elf kuyruğu yanlış yere bağlandı.

> Not: Arşivdeki her kâtip bu kanonik düzeni %100 izlemeyebilir. Kanonik olmayan ama sayısal olarak
> anlamlı bir dizi bulunursa, sonucu **uyarıyla birlikte** verin; kararı bağlam ve yekûn belirlesin.
