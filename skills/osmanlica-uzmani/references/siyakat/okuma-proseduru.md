# Belge Görüntüsünden Siyakat Rakamı Okuma ve Raporlama Prosedürü

Bu prosedür, kullanıcı bir Osmanlı arşiv belgesi (fotoğraf, tarama, PDF sayfası veya kırpılmış rakam kesiti) yüklediğinde yapay zekâ modelinin izleyeceği standart adımları tanımlar.

---

## Adım 1: Bağlam ve Birim Tespiti

Rakamı okumaya başlamadan hemen önce belgenin türünü ve rakamın bağlı olduğu birimi belirleyin. Birim ve defter türü, sayının büyüklük mertebesi hakkında güçlü bir ön doğrulama sağlar:

| Belge / Kayıt Türü | Sık Görülen Birimler | Tipik Mertebe |
|---|---|---|
| Tahrir / Temettüat / Nüfus / Avârız | `hâne`, `nefer`, `mücerred`, `bennâk`, `dönüm` | 1 – 5.000 |
| Tımar / Zeâmet / Has İcmal & Mufassal | `akçe`, `kılıç`, `hisse`, `kile`, `keyl`, `mud` | 100 – 2.000.000 |
| Hazine-i Âmire / Rûznâmçe / Bütçe / Muhasebe | `akçe`, `kuruş (guruş)`, `para`, `kîse (kese)` | 1.000 – yüz milyonlarca (`merre mie elf` sık kullanılır) |
| Şer'iyye Sicili / Tereke / Vakıf Muhasebesi | `akçe`, `guruş`, `para`, `altın (sikkeyi hasene)` | 10 – 500.000 |

- **Satır düzeni:** Osmanlı muhasebe defterlerinde kalem açıklaması üstte, tutar onun hemen altında (çoğu zaman `el-meblağ`, `kıymet`, `hâsıl`, `yekûn`, `cem'an` başlığı veya keşîdesi altında) yer alır.
- **Kesir ve küsurat işaretleri:** Kuruş–para–akçe hesaplarında ana siyakat sayısının solunda küçük kesir/para işaretleri veya noktalama çizgileri bulunabilir; bunları ana tam sayı gövdesine katmayın.

---

## Adım 2: Görsel Ön İşleme (Kod Çalıştırma Ortamı Varsa)

Python (Pillow / OpenCV) çalıştırabiliyorsanız, görüntüyü tam sayfa üzerinden uzaktan okumaya çalışmayın:
1. Siyakat sayısının bulunduğu bölgeyi yüksek çözünürlüklü olarak kırpın (`crop`) ve `2x–3x` büyütün.
2. Kontrastı artırın (gerekirse gri tonlama + hafif eşikleme uygulayın, ancak **ince bağlantı çizgilerini yok edecek aşırı sert ikili eşiklemeden kaçının** — bağlantı çizgisinin gövdeden daha soluk olması bölütlemede en önemli ipucudur!).
3. Referans tablolarını (`assets/tablo/siyakat-tablosu-temel.png`, `siyakat-tablosu-buyuk.png` ve `bitisik-ornekler.png`) yan yana açarak şekil eşleştirmesi yapın.

---

## Adım 3: Sağdan Sola Bölütleme ve İşaret Eşleştirme

`references/bitisik-yazim.md` kurallarına göre:
1. Zinciri **en sağdan en sola** doğru tarayın.
2. Varsa `merre mie elf` (`×100.000`) ve `elf` (`×1000` bin formları) çapalarını işaretleyin.
3. İnce bağlantı çizgilerinden (vasl) ayırarak her parçayı `assets/sayilar/<değer>.png` kataloğundaki bir işarete eşleyin.
4. Belirsiz veya mürekkebi dağılmış/silik parçalar için en yakın **2 veya 3 aday işareti** not alın (ör. `5` vs `4`, `30` vs `40`, `200` vs `500`, `7000` vs `4000`).

---

## Adım 4: Matematiksel ve Gramatik Doğrulama

1. **Gramer ve Kanoniklik Testi:**
   Aday diziyi `scripts/siyakat.py coz` (veya `scripts/siyakat.js coz`) ile çözün; kod ortamı yoksa `references/algoritma.md` §3 tablosunu elle uygulayın.
   - `YÜZ → BİR → ON` sırası bozuluyor mu?
   - Aynı basamak sınıfından iki işaret üst üste geldi mi?
   - `kanonik_mi` değeri `true` mu?
2. **Yekûn (Toplam) Sağlaması — Altın Standart:**
   Defter sayfasında birden fazla kalem ve altta bir **yekûn / cem'an (toplam)** ya da **ana meblağ = `منها` (*minhâ*) + `الباقي` (*el-bâkî*)** düzeni varsa, bütün kalemleri ayrı ayrı çözüp toplayın!
   - Toplam, yekûn veya ana meblağla birebir tutuyorsa okumanız **kesin doğrulanmıştır**.
   - Arada fark varsa, farkın büyüklüğü hangi basamakta hangi iki benzer işaretin (`2 ↔ 8`, `60 ↔ 80`, `300 ↔ 500`, `4000 ↔ 7000`) karıştığını matematiksel olarak doğrudan ortaya çıkarır!
   - **Gerçek Arşiv Örneği:** Bir kayıtta ana meblağ ilk bakışta `340.538`, `minhâ` kalemi `335.785`, `el-bâkî` kalemi `4.787` okunursa toplam `340.572` eder ve `34` fark çıkar. Yazım eğikliği kuralları (`2 ↔ 8` ve `60 ↔ 80`) uygulandığında doğru okuma **`335.765 + 4.767 = 340.532`** olarak **sıfır farkla** kesinleşir!
3. **Kîse / Kuruş / Akçe Çarpan Sağlaması:**
   Belgede aynı meblağ hem `kîse` hem `kuruş` (1 kîse = 500 kuruş vb. döneme göre) veya kenar şerhinde normal **Hint-Arap rakamlarıyla (`١٢٥١٢٥`)** yazılmışsa çapraz kontrol yapın.

---

## Adım 5: Kullanıcıya Sunulacak Standart Rapor Biçimi

Çözüm sonucunu her zaman şeffaf, denetlenebilir ve öğretici biçimde sunun:

```markdown
### Siyakat Sayısı Çözümü

- **Okunan Sayı:** `125.125`
- **Türkçe Okunuşu:** Yüz Yirmi Beş Bin Yüz Yirmi Beş
- **Birim / Bağlam:** akçe *(belgede varsa)*
- **Güven Düzeyi:** Yüksek / Orta / Düşük *(yekûn ile doğrulandıysa belirtin)*

#### Sağdan Sola İşaret Tahlili (Yazım Sırası)
| Sıra (Sağ→Sol) | İşaret Kodu | Kaynak Kelime | Görevi / Değeri | Bitişme Notu |
|---|---|---|---|---|
| 1 (en sağ) | `100` | *mie* | 100 (binler grubu yüzlüğü) | Soldaki `5`'e alttan ince çizgiyle bağlı |
| 2 | `5` | *hamse* | 5 (binler grubu birliği) | `20000`'in sağ başlangıcına bitişik |
| 3 | `20000` | *ışrûn + elf* | +20 ve grubu `×1000` kapatır → **(100+5+20)×1000 = 125.000** | *elf* kuyruğu grubu kapattı |
| 4 | `100` | *mie* | 100 (birler grubu yüzlüğü) | Müstakil başlangıç |
| 5 | `5` | *hamse* | 5 (birler grubu birliği) | `20`'ye hafif temaslı |
| 6 (en sol) | `20` | *ışrûn* | 20 (birler grubu onluğu) → **+125** | Sol uçta bitiş keşîdesi var |

- **Kanonik Dizi Kontrolü:** `100 + 5 + 20000 + 100 + 5 + 20` ✅ *(Siyakat gramerine tam uyumlu)*
- **Alternatif Okuma (varsa):** 2. işaret silikse `4` (*erbaa*) ihtimaliyle `124.125` — kontrol için yekûn satırına bakılmalıdır.
```
