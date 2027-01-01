# Changelog

All notable changes to **Osmanlıca Uzmanı** are documented in this file.

## v3.2.8 (2027-01-02)

- Keep the public KB read-only and require a separate existing private archive for adding readings.
- Escape FTS5 input; report MCP failures with `isError`; accept Gregorian dates and reject incomplete dates.
- Preserve unmanaged files during uninstall and exclude private database files and sidecars from Git.
- Document missing Siyakat resources and evaluation limitations; refresh source checksums.
- Extend CI coverage across Linux, Windows and macOS, including Python 3.9 on Ubuntu 24.04.
- Reuse the unchanged v3.2.5 open KB. No new OCR/HTR accuracy claim.

## v3.2.7 (2026-12-31)

- Gemini CLI configuration and skill installation via `--client gemini` on macOS, Windows and Linux; separate from Antigravity settings.
- Turkish and English Gemini setup guides including manually verified Gemini for Mac Local MCP connection and security limitations.
- Stage and verify updates before replacing files. Preserve client settings, attempt rollback on failure and retain recovery copies if restoration fails.
- Add read-only installation diagnostics with `--doctor` and a reproducible source manifest check. Resolve equivalent paths when recording installation ownership for Gemini CLI removal.
- Preserve Ottoman letter distinctions and detect number changes and omitted words when comparing readings.
- Run optional Kraken and YOLO line detectors in a separate Python process. Keep OpenCV as the default and report a mismatch if CHURRO was requested but another backend responded.
- The public knowledge base remains at v3.2.5. This maintenance release makes no claim of improved handwriting recognition accuracy.

## v3.2.6 (2026-12-30)

- **Security & cross-platform fixes (F7–F12):**
  - Escaped remaining read-only SQLite `file:` URIs for paths containing `#` (`osmanlica_core.py`, `rasm_ara.py`, `post_ocr_dogrula.py`, `feedback_memory.py`, `scripts/eval_ottoarch_gold.py`).
  - Rejected `DOCTYPE` declarations beyond the initial 4 KB in `pagexml_iiif.py` XML import (F8) and safely handled `null` `requiredStatement` in IIIF manifests (F9).
  - Mapped v3.2.4 Unicode variants in `PALEO_TWIN_MAP` (F10) and added Latin `prev2`/`next2` trigram fallback in `rasm_ara.py` scoring (F11).
  - Fixed `kurulum.py` argparse description to use `_read_version()`.
- **CI reliability & speed:** Added pip caching, `.ci_cache` caching for `osmanlica_public_kb.db.gz`, single download per runner, and `--db-source` + `--skip-pip` reuse across the 3 client install tests (resolving `macos-latest` 15-minute timeouts).
- **Repository & licensing hygiene:**
  - Converted `LICENSE` to pure standard MIT so GitHub detects the license cleanly (data licensing remains documented in `LICENSE_NOTICES.md`).
  - Added `CHANGELOG.md` and restored `CITATION.cff` (`v3.2.6`).
  - Synchronized stale `README.md` v3.2.4 statistics to match the v3.2.5 open KB.
- **Database asset:** Reuses the unchanged `v3.2.5` `osmanlica_public_kb.db.gz` via `db_release_manifest.json`.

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
