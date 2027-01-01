# OttoArch-Gold v2.7.2 Benchmark Şeması (`SCHEMA.md`)

Bu şema, uzman onaylı ve sızıntısız Osmanlıca belge/satır test kümelerinin **tek standart JSONL biçimini** tanımlar.

## 1. Standart JSONL Alanları

| Alan | Tür | Zorunlu | Açıklama |
| :--- | :--- | :---: | :--- |
| `id` | `string` | Evet | Benzersiz kayıt kimliği (ör. `SD_0001_001`) |
| `archive_ref` | `string` | Hayır | Arşiv künyesi (ör. `ŞD 1234/56`) |
| `fon_kodu` | `string` | Hayır | BOA fon kodu (ör. `ŞD`, `BEO`, `DH.MKT`) |
| `script` | `string` | Evet | Hat türü: `rika`, `divani`, `talik`, `siyakat`, `nesih`, `matbu` |
| `image_path` | `string` | Evet | Orijinal veya temiz kırpılmış belge/satır görsel yolu |
| `image_sha256` | `string` | Evet | Görsel dosyasının SHA-256 özeti; veri kümesini hazırlayan tarafından sağlanır |
| `image_phash` | `string` | Evet | Görselin algısal dHash özeti (bölünme/sızıntı kontrolü için) |
| `orientation_deg` | `number` | Hayır | Görsel yönü (varsayılan `0`; 90° dikey taranmış belgeler işaretlenmelidir) |
| `reference_latin` | `string` | Evet | Uzman onaylı akademik Latin transkripsiyon |
| `reference_arabic` | `string` | Hayır | Varsa Arap harfli referans yazılış (Azra/Kraken ölçümü için) |
| `scribe_id` | `string` | Hayır | Kâtip kimliği (aynı kâtibin eğitim ve test kümelerine karışmasını önlemek için) |
| `entities` | `object` | Hayır | İsteğe bağlı altın varlık listeleri: `{"proper_names": [...], "dates": [...], "numbers": [...]}` |
| `verified_by_expert` | `boolean` | Evet | `true` ise altın standart; `false` ise yalnızca taslak (`DRAFT_UNVERIFIED`) |
| `verifier` | `string` | Hayır | Doğrulayan uzman adı/kısaltması |
| `verified_at` | `string` | Hayır | ISO tarih (`YYYY-MM-DD`) |
| `source_overlap_risk` | `string` | Evet | `none_private_archive`, `public_benchmark_only`, `possible_pretrain_overlap` |
| `split` | `string` | Evet | `test_private_sd`, `test_public_akis`, `candidate_pilot` |

## 2. Küme Ayrımı Kuralları

- **`test_private_sd`:** Özel tez/arşiv belgeleri (ör. ŞD fonu). Hiçbir açık model eğitiminde yer almadığı için **en yüksek akademik savunulabilirliğe** sahiptir. GitHub'a **yüklenmez**.
- **`test_public_akis`:** Sabancı Üniversitesi Akis test kümesi gibi yayımlanmış açık test kümeleri. Yalnızca değerlendirme amaçlıdır; eğitime sokulmaz.
- **`candidate_pilot`:** Henüz uzman onayı bekleyen taslak kayıtlar (`verified_by_expert: false`). `eval_ottoarch_gold.py` bunları varsayılan olarak reddeder; yalnızca `--allow-unverified` ile `DRAFT_UNVERIFIED` olarak raporlar.

## 3. Belge/Defter Bazlı Bölünme Kuralı

Eğitim ve test kümeleri aynı belgenin farklı satırlarından oluşturulmaz. `eval_ottoarch_gold.py --train-refs train.jsonl` komutu `archive_ref`, `scribe_id`, `source_filename + image_page`, `image_sha256` ve `image_phash` (Hamming ≤ 6) üzerinden sızıntıyı otomatik denetler.

## 4. İsteğe Bağlı Tahmin (`preds.jsonl`) Alanları

- **`prediction_arabic`:** Arap/Osmanlı harfli ham tahmin metni (iki aşamalı Arapça vs. Latinize etme farkını ölçmek için).
- **`word_confidences`:** Kelime düzeyinde güven puanları: `[{"word": "...", "confidence": 0.82}]` (kalibrasyon eğrisi ve ECE hesabı için).
