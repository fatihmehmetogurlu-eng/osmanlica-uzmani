# Changelog

All notable changes to **Osmanlıca Uzmanı** are documented in this file.

[Türkçe değişiklik geçmişi](CHANGELOG.md)

## v3.2.9 (2027-01-02)

- Removed fabricated `0.70` fallback confidence for unmeasured HTR token scores (now `None`); `gate_ocr_prior` routes unmeasured confidences to mandatory review (`unmeasured_confidence_count`).
- Fixed `run_azra` anti-loop recovery flags (`loop_recovered`, `loop_unresolved`) and FIFO confidence mapping after tail trimming; forwarded loop/token-limit/squash diagnostics through `osmanlica_mcp_server.py`. Cleaned up dead `512/h` scaling and trimmed excess blank horizontal margins in `_azra_line`.
- `satir_bol.py`: label non-OpenCV fallback grid as `fallback_grid` with `h < 4` guard; scale vertical polygon mask padding to line height to preserve diacritics/dots; cluster YOLO lines right-to-left (RTL) for multi-column pages.
- `post_ocr_dogrula.py`: honor zero/reject negative voting weights, return `None` consensus with `needs_zoom=True` for single-source input, default threshold to `2/3`, do not re-insert deleted pivot tokens when `<bos>` wins, and reject mixed Arabic+Latin letter voting.
- `belge_hazirla.py`: raise `ValueError` on out-of-range PDF pages, fix OpenCV 4.5+ `minAreaRect` skew angle handling, and keep bright red ink (`V <= 255`) and >=2 px dots in the *sürh* mask.
- `neural_lm.py`: use word-boundary regex for legal/kadı sicili model routing (avoiding false triggers on words like `"eser"` or `"serasker"`).
- `feedback_memory.py`: fail closed (`{}`) on legacy schemas missing `uzman_onayi`, prevent empty-`rasm_iskelet` rows from crowding out exact rasm matches, and stop swallowing unexpected SQLite errors.
- `muhur_eslestir.py`: score JSON seal catalog entries before appending `--ekle-etiket`; `pagexml_iiif.py`: omit `<Baseline>` instead of fabricating a midline when no baseline/curve exists (`has_baseline`).
- `v3.2.8` edge-case fixes: `takvim_cevir.py` preserves 4-digit zero-padded years (`0287`) and validates month/day bounds (including leap years); `osmanlica_sorgula.py` skips main KB lookup for `--arsiv-db`-only commands and runs `--okuma-ekle` before `--okumalar`; `siyakat.py` prevents index drift on partial image directories (`gorsel_haritasi`, `eksik_gorseller`); `.gitignore` ignores standalone `.jsonl`/reading outputs and raw image folders.
- Reuse the unchanged v3.2.5 open KB. No new OCR/HTR CER/WER measurement or accuracy claim.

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

- **Isolated statistical phrase fallback (`ibare_ara.py`):** Added a secondary lookup in `latin_ibare_frekans` (5,450 records) for formal and archival expressions absent from the main `osmanlica_ibareler` table, paralleling `latin_unigram_frekans` in `post_ocr_dogrula.py`.
- **Expanded open statistical and factual knowledge base (`osmanlica_public_kb.db`):** `latin_bigram` **3,034,276** (+1,046,023), `latin_trigram` **2,024,804** (+238,558), `donem_kelime_frekans` **407,268** (+33,426), isolated `latin_unigram_frekans` **55,170** (+26,278), isolated `latin_ibare_frekans` **5,450**, `rical_kronoloji` **1,308**, `elkab_resmiyye` **44**, `diplomatik_kaliplar` **2,066**, `siyakat_tahrir_sozlugu` **46**, `olcu_sikke_birimleri` **36**. All raw-text tables contain zero records; leakage scan: `leak_count=0`.
- **Guide updates:** Updated `transkripsiyon_ve_paleografya_kilavuzu.md` with TTK/DİA transcription notation and spelling rules.

## v3.2.4 (2026-12-29)

- **Expanded open statistical knowledge base (`osmanlica_public_kb.db`):** `latin_bigram` **1,988,253**, `latin_trigram` **1,786,246**, century-normalized `donem_kelime_frekans` **373,842** (consistent PPM across the 14th–20th centuries), isolated `latin_unigram_frekans` **28,892**, `yer_adlari` **150,067** (+1,214) and **347** official BOA archival classification codes (+39). Raw-text tables were kept empty.
- **BOA classification, rasm and diacritic fixes:** Added `.d`/`.e` and Turkish/ASCII case folding, file-extension protection (`.md`) for two-letter classification codes, NFC/macron normalization, a `kelime_trigram` bridge and `latin_unigram_frekans` verification fallback in `olcu_sikke_fon.py`, `rasm_scoring_v252.py`, `rasm_ara.py` and `post_ocr_dogrula.py`.

## v3.2.3 (2026-12-28)

- **Adaptive repetition-loop protection (`htr_engine.py`):** Added two-stage protection that detects repetition loops in `Azra-1-Mini-0.8b` on dense *Dîvânî* and *Siyâkat* lines, retries automatically with `repetition_penalty=1.25` and `no_repeat_ngram_size=4`, and trims repeated output tails if necessary (`loop_detected`, `loop_recovered`).
- **README transparency and ordering:** Moved the Antigravity best-results guide and the “How is reading accuracy determined?” note ahead of release highlights.

## v3.2.2 (2026-12-27)

- **Security and automatic database discovery:** Removed a hardcoded local path in `osmanlica_mcp_server.py`; added automatic discovery via `OSMANLICA_HOME` and `osmanlica_public_kb.db` (updated the docstring to 17 tools). Synchronized `satir_bol.py` (YOLO polygon mask), `htr_engine.py` (`_clean_churro_text`), `muhur_eslestir.py` (TÜYEK `dinov3_vit`) and `neural_lm.py` (`_detect_peft_adapter`); removed a duplicated helper block in `rasm_ara.py`.

## v3.2.1 (2026-12-27)

- **Coarse orientation (`--oto-yon`) fix:** Corrected sensitivity to border/frame lines in `detect_coarse_orientation()` in `belge_hazirla.py` (incorrect 90° rotation rate on 50 real archival documents: **62% → 8%**; *Rik'a*: **0/18**).
- **Two-layer Ottoman suffix stripping and consonant softening:** Added chained suffix stripping and stem recovery (`ğ→k`, `b→p`, `c→ç`, `d→t`) in `post_ocr_dogrula.py` (higher dictionary coverage and lower latency on real archival texts).

## v3.2.0 (2026-12-27)

- **Comprehensive Ottoman and foreign prosopography (`rical_kronoloji` — 1,175 records, Wikidata CC0 1.0 and factual chronology):** 530 Ottoman statesmen (including all 36 sultans with Ottoman spellings and birth/death information), 424 foreign rulers (Byzantium, Habsburg/Austria, Russia, France, England/United Kingdom, Venice, Papacy, Spain, Prussia/Germany, Sweden, Poland, Hungary, Iran, Mamluks, etc.), 164 foreign diplomats/statesmen (ambassadors to the Sublime Porte) and 57 vassal/provincial rulers. Includes archival Ottoman names and spellings (`Şarlken`, `Deli Petro`, `Demirbaş Şarl`, `I. Fransuva`, `Şah İsmâil`, `Stratford Canning`, `Napolyon Bonapart`).
- **Fast inverted-index and diacritic-folding matcher:** Verification in under 50 ms using `_match_rical_in_text()` in `post_ocr_dogrula.py`, with false-positive protection for common words (`kanuni`, `fatih`, `Büyük Elçi`, `Ali`, `Mehmed`, `Sultan`).
- **308 official BOA classification codes and 2,054 diplomatic formulas:** `boa_fon_kodlari` 159 → 308; `diplomatik_kaliplar` 2,036 → 2,054 (entirely factual).
- **New search support:** `bilgi_bankasi_ara(tablo="rical")` (name/alias or Hijri/Gregorian year); CLI: `python3 osmanlica_sorgula.py -r "Petro" --devlet Rusya` / `-r "1536"`.

## v3.1.1 (2026-12-27)

- **17 local MCP tools:** New `pagexml_iiif_islem` supports PAGE-XML (2013/2019) and ALTO-XML v4 import/export, plus SSRF-protected IIIF v2/v3 manifest parsing.
- **Expanded factual knowledge base:** 212 statesman/sultan chronology entries (all 36 Ottoman sultans plus grand viziers, chief jurists, grand admirals and ministers), 159 BOA classification codes (`olcu_sikke_fon.py` provides 160 offline codes), 75 morphological suffixes and Arabic broken plurals (*mükesser cem'*).
- **New accuracy and visual preprocessing layers:** HSV+LAB separation of red ink (*sürh*); `--oto-yon` 0°/90° orientation correction; within-document entity cache (`belge_varliklari`, `<= 3.5`); N-way multi-model consensus (`align_multi_readings`); diplomatic structure checking (10 document types); Siyâkat *yekûn* (total) verification; and rotation-invariant radial/polar seal fingerprinting.
- **Optional new local AI hooks and profiles:** `stanford-oval/churro-3B` (`churro` backend), `enesyila/Ota-Translit-Qwen3.5-4B` (`--task translit`), `enesyila/ottoman-seal-embeddings` / `dinov2`, YOLO line segmentation and `kurulum.py --profile core|academic-nlp|local-htr`.

## v3.0.0 (2026-12-27)

- Optional University of Helsinki neural Ottoman language model layer (`ota-roberta-base`, `ota-roberta-base-kadisicilleri`, `ota-mdeberta-v3-base-ner`), providing `sinirsel_ner` and `sinirsel_sirala` in `metin_dogrula` (`MAX_NEURAL_LM_BONUS=6.0`; non-commercial academic use / `CC BY-NC 4.0`).
