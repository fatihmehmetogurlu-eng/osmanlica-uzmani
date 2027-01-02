# Değişiklik Geçmişi

**Osmanlıca Uzmanı** projesindeki önemli değişiklikler bu dosyada belgelenir.

[English changelog](CHANGELOG.en.md)

## v3.2.9 (2027-01-02)

- Ölçülemeyen HTR token olasılıklarında sahte `0.70` güven skoru kaldırıldı (`None`); `gate_ocr_prior` ölçülmemiş güveni zorunlu incelemeye alır (`unmeasured_confidence_count`).
- `run_azra` anti-loop kurtarmasında `loop_recovered` yalnız döngü gerçekten çözüldüğünde `True` döner, `loop_unresolved` ve FIFO güven kuyruğu eklendi; `osmanlica_mcp_server.py` döngü/sıkışma bayraklarını istemciye iletir. `_azra_line` ölü `512/h` hesabı temizlendi ve aşırı yatay boş kenar kırpması eklendi.
- `satir_bol.py`: OpenCV yokken `backend="fallback_grid"` etiketi ve `h < 4` koruması; poligon maskesinde satır yüksekliğine duyarlı dikey i’câm/nokta genişletme; YOLO çıktısında sağdan sola (RTL) çok sütunlu sıralama.
- `post_ocr_dogrula.py`: Sıfır/negatif ağırlık düzeltmesi, tek kaynakta `konsensus_yuzde=None` ve `needs_zoom=True`, 2/3 çoğunluk eşiği (`2/3`), silme (`<bos>`) oyu kazandığında pivot kelimenin geri eklenmemesi ve karışık Arap/Latin alfabe koruması.
- `belge_hazirla.py`: Aralık dışı PDF sayfa numarasında `ValueError`, OpenCV 4.5+ uyumlu `minAreaRect` eğim hesabı ve sürh maskesinde parlak kırmızı (`V <= 255`) ile küçük nokta koruması.
- `neural_lm.py`: Kelime sınırı (`\b`) tabanlı hukuk/kadı sicili model yönlendirmesi (`"eser"` / `"askeri"` / `"serasker"` yanlış tetiklenmez).
- `feedback_memory.py`: `uzman_onayi` sütunu olmayan eski şemada fail-closed `{}`, boş `rasm_iskelet` kayıtlarının eşleşen kayıtları ilk 100'den itmemesi ve DB hatalarının gizlenmemesi.
- `muhur_eslestir.py`: JSON katalogda `--ekle-etiket` eklemeden önce benzerlik sıralaması; `pagexml_iiif.py`: gerçek baseline yoksa `<Baseline>` uydurulmaz (`has_baseline`).
- `v3.2.8` kenar düzeltmeleri: `takvim_cevir.py` 4 haneli `0287` yılını korur ve geçersiz ay/günü (artık yıl dahil) reddeder; `osmanlica_sorgula.py` yalnız `--arsiv-db` işleminde ana KB gerektirmez ve `--okuma-ekle`'yi `--okumalar`'dan önce çalıştırır; `siyakat.py` kısmi görsel dizininde indeks kaymasını önler (`gorsel_haritasi`, `eksik_gorseller`); `.gitignore` bağımsız `.jsonl`/okuma çıktılarını ve ham görsel dökümlerini hariç tutar.
- v3.2.5 açık bilgi bankası değişmeden kullanılıyor. Yeni bir OCR/HTR CER/WER ölçümü veya doğruluk artışı iddia edilmiyor.

## v3.2.8 (2027-01-02)

- Açık bilgi bankası salt okunur tutuldu; yeni okuma kayıtları eklemek için mevcut, ayrı bir özel arşiv kullanılması zorunlu kılındı.
- FTS5 girişleri güvenli biçimde kaçışlandı; MCP hataları `isError` ile bildiriliyor; Milâdî tarihler kabul ediliyor, eksik tarihler reddediliyor.
- Kaldırma işlemi sırasında kurulumun yönetmediği dosyalar korunuyor; özel veritabanları ve yardımcı dosyaları Git dışında tutuluyor.
- Eksik Siyâkat kaynakları ve değerlendirme sınırlamaları belgelendi; kaynak dosyaların sağlama toplamları güncellendi.
- Linux, Windows ve macOS için sürekli entegrasyon (CI) kapsamı genişletildi; Ubuntu 24.04 üzerinde Python 3.9 da test kapsamına alındı.
- v3.2.5 açık bilgi bankası değişmeden kullanılıyor. OCR/HTR okuma doğruluğunda yeni bir artış iddia edilmiyor.

## v3.2.7 (2026-12-31)

- macOS, Windows ve Linux üzerinde `--client gemini` ile Gemini CLI yapılandırması ve beceri kurulumu eklendi; Antigravity ayarlarından ayrı tutuluyor.
- Gemini için Türkçe ve İngilizce kurulum kılavuzları eklendi; elle doğrulanan Gemini for Mac yerel MCP bağlantısı ve güvenlik sınırlamaları belgelendi.
- Güncellemeler dosyalar değiştirilmeden önce hazırlanıp doğrulanıyor. İstemci ayarları korunuyor, hata durumunda geri alma deneniyor ve geri yükleme başarısız olursa kurtarma kopyaları saklanıyor.
- `--doctor` ile salt okunur kurulum tanılaması ve yeniden üretilebilir kaynak manifestosu denetimi eklendi. Gemini CLI kaldırma işlemi için kurulum sahipliği kaydedilirken eşdeğer dosya yolları çözümleniyor.
- Okumalar karşılaştırılırken Osmanlıca harf ayrımları korunuyor; sayı değişiklikleri ve atlanan kelimeler tespit ediliyor.
- İsteğe bağlı Kraken ve YOLO satır tespit araçları ayrı bir Python sürecinde çalıştırılıyor. OpenCV varsayılan olarak korunuyor; CHURRO istendiği hâlde başka bir arka uç yanıt verirse uyumsuzluk bildiriliyor.
- Açık bilgi bankası v3.2.5 olarak kaldı. Bu bakım sürümü, el yazısı tanıma doğruluğunda artış iddia etmiyor.

## v3.2.6 (2026-12-30)

- **Güvenlik ve platformlar arası düzeltmeler (F7–F12):**
  - Yolunda `#` bulunan dosyalar için kalan salt okunur SQLite `file:` URI'lerinde kaçış işlemi uygulandı (`osmanlica_core.py`, `rasm_ara.py`, `post_ocr_dogrula.py`, `feedback_memory.py`, `scripts/eval_ottoarch_gold.py`).
  - `pagexml_iiif.py` XML içe aktarımında ilk 4 KB'ın ötesindeki `DOCTYPE` bildirimleri de reddedildi (F8); IIIF manifestolarındaki `null` değerli `requiredStatement` güvenle işlendi (F9).
  - v3.2.4 Unicode varyantları `PALEO_TWIN_MAP` içinde eşlendi (F10); `rasm_ara.py` puanlamasına Latin `prev2`/`next2` üçlü kelime dizisi yedeği eklendi (F11).
  - `kurulum.py` argparse açıklaması `_read_version()` kullanacak biçimde düzeltildi.
- **CI güvenilirliği ve hızı:** pip önbelleği, `osmanlica_public_kb.db.gz` için `.ci_cache` önbelleği, her çalıştırıcıda tek indirme ve üç istemci kurulum testinde `--db-source` + `--skip-pip` ile yeniden kullanım eklendi (`macos-latest` 15 dakikalık zaman aşımı sorunları giderildi).
- **Depo ve lisans düzenlemeleri:**
  - GitHub'ın lisansı doğru tanıması için `LICENSE` standart MIT metnine dönüştürüldü (veri lisansları `LICENSE_NOTICES.md` dosyasında belgelenmeye devam ediyor).
  - `CHANGELOG.md` eklendi ve `CITATION.cff` geri yüklendi (`v3.2.6`).
  - `README.md` dosyasındaki eski v3.2.4 istatistikleri v3.2.5 açık bilgi bankasıyla uyumlu hâle getirildi.
- **Veritabanı dosyası:** `db_release_manifest.json` üzerinden değişmemiş `v3.2.5` `osmanlica_public_kb.db.gz` dosyası yeniden kullanılıyor.

## v3.2.5 (2026-12-29)

- **İzole istatistiksel ibare yedeği (`ibare_ara.py`):** Ana `osmanlica_ibareler` tablosunda bulunmayan resmî/arşiv kalıpları için `latin_ibare_frekans` (`5.450` kayıt) ikincil (fallback) sorgusu eklendi (`post_ocr_dogrula.py` içindeki `latin_unigram_frekans` ile paralel).
- **Genişletilmiş açık istatistiksel ve olgusal bilgi bankası (`osmanlica_public_kb.db`):** `latin_bigram` **`3.034.276`** (`+1.046.023`), `latin_trigram` **`2.024.804`** (`+238.558`), `donem_kelime_frekans` **`407.268`** (`+33.426`), izole `latin_unigram_frekans` **`55.170`** (`+26.278`), izole `latin_ibare_frekans` **`5.450`**, `rical_kronoloji` **`1.308`**, `elkab_resmiyye` **`44`**, `diplomatik_kaliplar` **`2.066`**, `siyakat_tahrir_sozlugu` **`46`**, `olcu_sikke_birimleri` **`36`**. Tüm ham-metin tabloları `0`, sızıntı taraması `leak_count=0`.
- **Kılavuz güncellemeleri:** `transkripsiyon_ve_paleografya_kilavuzu.md` TTK/DİA çeviriyazı aparat ve imlâ kurallarıyla güncellendi.

## v3.2.4 (2026-12-29)

- **Genişletilmiş açık istatistiksel bilgi bankası (`osmanlica_public_kb.db`):** `latin_bigram` **`1.988.253`**, `latin_trigram` **`1.786.246`**, yüzyıl-normalize `donem_kelime_frekans` **`373.842`** (14.–20. yy tutarlı PPM), izole `latin_unigram_frekans` **`28.892`**, `yer_adlari` **`150.067`** (`+1.214`) ve **`347`** resmî BOA fon kodu (`+39`). Ham metin tabloları `0` tutulmuştur.
- **BOA fon, rasm ve diyakritik düzeltmeleri:** `olcu_sikke_fon.py`, `rasm_scoring_v252.py`, `rasm_ara.py` ve `post_ocr_dogrula.py` içinde `.d`/`.e` & Türkçe/ASCII büyük-küçük harf katlama, 2 harfli fon kodlarında dosya uzantısı (`.md`) koruması, NFC/makron normalizasyonu, `kelime_trigram` köprüsü ve `latin_unigram_frekans` doğrulama yedeği eklendi.

## v3.2.3 (2026-12-28)

- **Uyarlanabilir tekrar döngüsü (anti-loop) koruması (`htr_engine.py`):** Yoğun *Dîvânî* ve *Siyâkat* satırlarında `Azra-1-Mini-0.8b`'nin tekrar döngüsüne girmesini yakalayıp otomatik olarak `repetition_penalty=1.25` + `no_repeat_ngram_size=4` ile yeniden deneyen ve gerekirse kuyruk tekrarı budayan 2 aşamalı koruma eklendi (`loop_detected`, `loop_recovered`).
- **README şeffaflığı ve sıralaması:** Antigravity en-iyi-sonuç rehberi ve *"Okuma Doğruluğu Nasıl Belirlenir?"* notu sürüm yeniliklerinin önüne taşındı.

## v3.2.2 (2026-12-27)

- **Güvenlik ve otomatik DB keşfi:** `osmanlica_mcp_server.py` içindeki sabit yerel yol temizlendi, `OSMANLICA_HOME` ve `osmanlica_public_kb.db` otomatik keşfi eklendi (docstring 17 araca güncellendi); `satir_bol.py` (YOLO poligon maske), `htr_engine.py` (`_clean_churro_text`), `muhur_eslestir.py` (TÜYEK `dinov3_vit`) ve `neural_lm.py` (`_detect_peft_adapter`) eşitlendi; `rasm_ara.py` çift tanımlı yardımcı blok temizlendi.

## v3.2.1 (2026-12-27)

- **Kaba yönelim (`--oto-yon`) düzeltmesi:** `belge_hazirla.py` içindeki `detect_coarse_orientation()` kenar/çerçeve çizgisi hassasiyeti düzeltildi (50 gerçek arşiv belgesinde yanlış `90°` dönüş oranı **`%62 → %8`**, *Rik'a*'da **`0/18`**).
- **2 katmanlı Osmanlıca ek soyma & ünsüz yumuşaması:** `post_ocr_dogrula.py` içinde zincirleme ek soyma ve `ğ→k`, `b→p`, `c→ç`, `d→t` kök geri kazanımı eklendi (gerçek arşiv metinlerinde daha yüksek sözlük kapsaması ve daha düşük gecikme).

## v3.2.0 (2026-12-27)

- **Kapsamlı Osmanlı & Yabancı Prosopografi (`rical_kronoloji` — 1.175 kayıt, Wikidata CC0 1.0 + olgusal kronoloji):** 530 Osmanlı devlet adamı (36 padişah Osmanlıca imlâ & doğum/ölüm bilgileriyle), 424 yabancı hükümdar (Bizans, Habsburg/Avusturya, Rusya, Fransa, İngiltere/Birleşik Krallık, Venedik, Papalık, İspanya, Prusya/Almanya, İsveç, Polonya, Macaristan, İran, Memlûk vb.), 164 yabancı diplomat/devlet adamı (Bâb-ı Âlî sefîrleri) ve 57 tâbi/eyalet yöneticisi. Osmanlıca arşiv lakap ve imlâlarıyla (`Şarlken`, `Deli Petro`, `Demirbaş Şarl`, `I. Fransuva`, `Şah İsmâil`, `Stratford Canning`, `Napolyon Bonapart`).
- **Hızlı ters-indeksli & diyakritik-katlamalı eşleyici:** `post_ocr_dogrula.py` içinde `_match_rical_in_text()` ile `< 50 ms` doğrulama ve genel kelimelerde (`kanuni`, `fatih`, `Büyük Elçi`, `Ali`, `Mehmed`, `Sultan`) yanlış pozitif koruması.
- **308 resmî BOA fon kodu & 2.054 diplomatik kalıp:** `boa_fon_kodlari` `159 → 308`, `diplomatik_kaliplar` `2.036 → 2.054` (tamamen olgusal).
- **Yeni arama desteği:** `bilgi_bankasi_ara(tablo="rical")` (isim/alias veya Hicrî/Milâdî yıl) ve CLI'da `python3 osmanlica_sorgula.py -r "Petro" --devlet Rusya` / `-r "1536"`.

## v3.1.1 (2026-12-27)

- **17 yerel MCP aracı:** Yeni **`pagexml_iiif_islem`** ile **PAGE-XML (2013/2019)**, **ALTO-XML v4** dışa/içe aktarım ve SSRF korumalı **IIIF v2/v3** manifest çözümleme.
- **Genişletilmiş olgusal bilgi bankası:** **212** ricâl/padişah kronolojisi (36 Osmanlı padişahının tamamı + sadrazam/şeyhülislâm/kaptan-ı deryâ/nâzır), **159** BOA fon kodu (`olcu_sikke_fon.py` çevrimdışı 160 fon), **75** morfoloji eki ve **Arapça kırık çoğullar** (*mükesser cem'*).
- **Yeni doğruluk ve görsel ön-işleme katmanları:** HSV+LAB **sürh (kırmızı mürekkep)** ayrıştırma, `--oto-yon` 0°/90° yönelim düzeltme, **belge-içi varlık önbelleği** (`belge_varliklari`, `<= 3.5`), **N-yönlü çoklu model konsensüsü** (`align_multi_readings`), **diplomatik yapı kontrolü** (10 belge türü), **Siyâkat *yekûn* sağlaması** ve dönmeye dayanıklı radyal/polar mühür parmak izi.
- **İsteğe bağlı yeni yerel AI kancaları & profiller:** `stanford-oval/churro-3B` (`churro` backend), `enesyila/Ota-Translit-Qwen3.5-4B` (`--task translit`), `enesyila/ottoman-seal-embeddings` / `dinov2`, YOLO satır bölütleme ve `kurulum.py --profile core|academic-nlp|local-htr`.

## v3.0.0 (2026-12-27)

- İsteğe bağlı Helsinki Üniversitesi sinirsel Osmanlıca dil modeli katmanı (`ota-roberta-base`, `ota-roberta-base-kadisicilleri`, `ota-mdeberta-v3-base-ner`) — `metin_dogrula` içinde `sinirsel_ner` ve `sinirsel_sirala` (`MAX_NEURAL_LM_BONUS=6.0`, ticari olmayan akademik kullanım / `CC BY-NC 4.0`).
