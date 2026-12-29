# Osmanlıca Uzmanı (v3.2.5) — Ottoman Turkish Archival Reading Skill & Local MCP Suite

**Osmanlıca Uzmanı** is an open-source skill and local Model Context Protocol (MCP) toolset that works with **your own AI model** (Antigravity, Codex, Claude Code, or other MCP-compatible clients) to read, transcribe, and historically verify Ottoman Turkish archival documents and printed texts.

> **Best results are achieved with Antigravity:** For the highest reading accuracy and full local verification, **Antigravity** is recommended.
>
> **How to get the best result:**
> 1. **Install for Antigravity:** Run `python3 kurulum.py --client antigravity` or ask Antigravity directly to install the skill from this repository URL.
> 2. **Use high-resolution local files:** Keep your document (`JPG`/`PNG`/`WEBP`/`PDF`) in an accessible local folder so the `belge_hazirla` and `satir_bol` MCP tools can automatically apply Sauvola background cleanup, curved-line deskewing, and line-by-line zoomed crops.
> 3. **Choose a strong multimodal (vision) model:** For dense **Rik'a**, **Divanî**, and **Siyâkat** manuscripts in particular, select the strongest vision-capable model available in your client.
> 4. **Explicitly trigger the skill:** Invoke `/osmanlica-uzmani` or ask to *"read this line by line using the Osmanlıca Uzmanı skill, with date/place-name and rasm verification."*
> 5. **Add `--with-htr` for extra reading & verification accuracy *(Optional, recommended)*:** Installing with `python3 kurulum.py --client antigravity --with-htr` enables local Arabic-script manuscript HTR (`Azra-1-Mini-0.8b`), contextual OOV word reranking (`ota-roberta-base` / `kadisicilleri`), and historical person/place/institution NER (`ota-mdeberta-v3-base-ner`), noticeably improving reading and verification quality on challenging manuscripts. *(Disk footprint: isolated `.venv_htr` ~850 MB on macOS / ~2.5–4 GB with CUDA + 4 models downloaded lazily on first use, ~4.9 GB combined → ~5.75 GB total on macOS, ~7.5–9 GB with CUDA. Helsinki models are `CC BY-NC 4.0` non-commercial academic use only.)*

> **How Reading Accuracy Works (Important Note):**
> This package provides image preprocessing (`belge_hazirla`), curved-line segmentation (`satir_bol`), 17 local MCP tools for rasm/lexicon/prosopography/diplomatic verification, and the reading workflow. **Raw character accuracy (CER/WER) depends primarily on the multimodal (vision) model chosen in your client (Gemini / Claude / GPT) or the optional local HTR model installed with `--with-htr` (`Azra-1-Mini-0.8b` / `CHURRO-3B`).** For best results, pair a strong vision model with the local file path and (optionally) `--with-htr`.

> **What's new in v3.2.5:**
> - **Isolated statistical phrase fallback (`ibare_ara.py`):** Added a safe `latin_ibare_frekans` (`5,450` entries) fallback query for archival phrases not present in the curated `osmanlica_ibareler` table (mirroring `latin_unigram_frekans` in `post_ocr_dogrula.py`).
> - **Expanded open statistical & factual KB (`osmanlica_public_kb.db`):** **`3,034,276`** Latin bigrams (`+1,046,023`), **`2,024,804`** Latin trigrams (`+238,558`), **`407,268`** period-normalized word frequencies (`+33,426`), **`55,170`** isolated unigram frequencies (`+26,278`), **`5,450`** isolated phrase frequencies, **`1,308`** `rical_kronoloji`, **`44`** `elkab_resmiyye`, **`2,066`** `diplomatik_kaliplar`, **`46`** `siyakat_tahrir_sozlugu`, and **`36`** `olcu_sikke_birimleri`. All raw-text tables remain `0`, leak scan `leak_count=0`.
>
> **What's new in v3.2.4:**
> - **Expanded statistical open KB (`osmanlica_public_kb.db`):** **`1,988,253`** Latin bigrams, **`1,786,246`** Latin trigrams, **`373,842`** century-normalized word frequencies (consistent PPM across centuries 14–20), **`28,892`** isolated `latin_unigram_frekans` entries, **`150,067`** historical place names (`+1,214`), and **`347`** official BOA archive fund codes (`+39`). All raw-text tables remain `0`.
> - **BOA fund, rasm & diacritic fixes:** Added `.d`/`.e` & Turkish/ASCII case folding, 2-char fund dot-boundary guard (avoids `.md` false matches), NFC/macron normalization, `kelime_trigram` support, and `latin_unigram_frekans` fallback across `olcu_sikke_fon.py`, `rasm_scoring_v252.py`, `rasm_ara.py`, and `post_ocr_dogrula.py`.
>
> **Fixes in v3.2.3:**
> - **Adaptive anti-loop guard (`htr_engine.py`):** Added a 2-stage guard for `Azra-1-Mini-0.8b` that detects repetition loops on dense *Dîvânî* / *Siyâkat* lines, automatically retries with `repetition_penalty=1.25` + `no_repeat_ngram_size=4`, and trims any remaining trailing loop (`loop_detected`, `loop_recovered`).
> - **README clarity & ordering:** Moved the Antigravity best-results guide and *"How Reading Accuracy Works"* notice ahead of version release notes.
>
> **Fixes in v3.2.2:**
> - **Sanitized DB fallback & script parity:** Removed hardcoded local path from `osmanlica_mcp_server.py`, added `OSMANLICA_HOME` & `osmanlica_public_kb.db` auto-discovery (updated docstring to 17 tools), synced `satir_bol.py` (YOLO polygon masks), `htr_engine.py` (`_clean_churro_text`), `muhur_eslestir.py` (TÜYEK `dinov3_vit`), and `neural_lm.py` (`_detect_peft_adapter`), and removed a duplicate helper block in `rasm_ara.py`.
>
> **Fixes in v3.2.1:**
> - **Coarse orientation (`--oto-yon`) fix:** Updated `detect_coarse_orientation()` in `belge_hazirla.py` with margin cropping, smoothed clipped projection energy, and morphological run-orientation voting (false `90°` rotations on 50 real archival manuscripts dropped **`62% → 8%`**, **`0/18`** on *Rik'a*).
> - **2-layer Ottoman suffix & consonant-softening stemmer:** Added chained suffix stripping and `ğ→k`, `b→p`, `c→ç`, `d→t` restoration in `post_ocr_dogrula.py` for higher real-world dictionary coverage and faster verification.
>
> **What's new in v3.2.0:**
> - **Comprehensive Ottoman & Foreign Prosopography (`rical_kronoloji` — 1,175 entries, Wikidata CC0 1.0 + factual chronology):** 530 Ottoman figures (all 36 Sultans enriched with Arabic-script names & birth/death dates), 424 foreign monarchs (Byzantium, Habsburg/Austria, Russia, France, England/UK, Venice, Papacy, Spain, Prussia/Germany, Sweden, Poland, Hungary, Iran, Mamluk), 164 foreign diplomats/statesmen (ambassadors to the Sublime Porte), and 57 vassal/provincial rulers — including Ottoman archival aliases (`Şarlken`, `Deli Petro`, `Demirbaş Şarl`, `I. Fransuva`, `Şah İsmâil`, `Stratford Canning`, `Napolyon Bonapart`).
> - **Fast inverted-index & diacritic-folded matcher:** `_match_rical_in_text()` in `post_ocr_dogrula.py` (`< 50 ms`) with false-positive guards for generic single words (`kanuni`, `fatih`, `Ali`, `Mehmed`, `Sultan`).
> - **308 official BOA archive fund codes & 2,054 diplomatic formulas** (purely factual).
> - **New prosopography search:** `bilgi_bankasi_ara(tablo="rical")` (name/alias or Hijri/Gregorian year) and `osmanlica_sorgula.py -r "Petro" --devlet Rusya` / `-r "1536"`.

> **Important tip for long, faded, or dense documents:** Rather than only dragging the image into chat, sharing its **local file path** (e.g., `/Users/.../Desktop/document.webp`) is specifically recommended. This lets `belge_hazirla` and `satir_bol` run at full original resolution without chat-upload downscaling, applying Sauvola background cleanup, curved-line deskewing, and line-by-line zoomed crops for the highest reading accuracy. *(On macOS Finder, right-click the file, hold `Option (⌥)`, and choose **"Copy ... as Pathname"**.)*

- **No extra paid API required:** Uses your existing AI client's model.
- **Offline-first verification:** Downloads and SHA-256-verifies the GitHub Release open-data SQLite database (`osmanlica_public_kb.db.gz`) with **382,818** open dictionary & corpus-attested records (**110,251** unique Arabic-script spellings, **69,185** verified Latin transcriptions, **40,181** direct meanings + **29,892** inflected forms), **38,760** Ottoman phrases, **150,067** historical place names, **164,679** Ottoman bigrams, **3,034,276** Latin bigrams, **2,024,804** Latin trigrams, **407,268** period-normalized word frequencies (`ppm`), **55,170** isolated Latin unigram frequencies, **5,450** isolated Latin phrase frequencies, **2,066** diplomatic formulas, **101** Siyâkat signs, **347** official BOA archive fund codes, **1,308** Ottoman & foreign prosopography/reign entries (all 36 Ottoman Sultans + Grand Viziers/Şeyhülislâmlar/Admirals/Ministers + foreign monarchs & Sublime Porte ambassadors), **75** morphology rules (+ Arabic broken plurals), and **17 local MCP tools** (including new `pagexml_iiif_islem` for PAGE-XML 2013/2019, ALTO-XML v4, and SSRF-guarded IIIF v2/v3 manifests; `belge_hazirla` with HSV+LAB red-ink *sürh* separation & `--oto-yon`; `satir_bol` with optional `yolo` backend & `--pagexml`; `rasm_ara`/`satir_rasm_coz` with document-level entity cache `belge_varliklari`; `metin_dogrula` with N-way consensus voting `okumalar` & diplomatic structure validator; `siyakat_coz` with ledger sum *yekûn* verification; `muhur_eslestir.py` rotation-invariant radial/polar fingerprint + optional `seal`/`dinov2`; and optional `CHURRO-3B` / `Ota-Translit-Qwen3.5-4B` hooks).
- **Academic honesty:** Marks unreadable words as `[okunamadı]`, provides alternative readings, separates Transcription / Modern Turkish / Historical Notes, and links optional extended dictionary lookups to the official free Kubbealtı Lugatı (`https://lugatim.com/s/<word>`) without scraping.
- **Licensing:** Software code is MIT-licensed ([LICENSE](LICENSE)). The Release database is governed by its component open-data licenses, including **CC BY-NC 4.0 (Non-Commercial)** for Ottoman Gazetteer and BUCOLIN HisTR place/entity entries — see [LICENSE_NOTICES.md](LICENSE_NOTICES.md).

## Sample Analysis Report (`ornekler/`)

A real Ottoman archival document facsimile and its **4-page full academic transcription and analysis report** are included in [`ornekler/`](ornekler/):

- **Original Document (Facsimile):** [`ornekler/Y.A.RES.00083.00078.001.jpg`](ornekler/Y.A.RES.00083.00078.001.jpg)
- **4-Page Full Analysis Report (PDF):** [`ornekler/Y.A.RES.00083.00078.001_cozumleme_raporu.pdf`](ornekler/Y.A.RES.00083.00078.001_cozumleme_raporu.pdf)
- **More Examples:** [`ornekler/README.md`](ornekler/README.md) · [`docs/ORNEK_KULLANIM.md`](docs/ORNEK_KULLANIM.md)

## Kraken, Local HTR & Neural LM Strategy

1. **OpenCV remains the default engine:** OpenCV and the local lexicon/rasm verifier keep the core installation lightweight, fast, and fully offline.
2. **Why Kraken, local HTR, and Helsinki neural LMs are optional:**
   - **License separation:** Code is MIT-licensed, while the optional Helsinki models (`ota-roberta-base`, `ota-roberta-base-kadisicilleri`, `ota-mdeberta-v3-base-ner`) are **CC BY-NC 4.0** (non-commercial academic use).
   - **Lightweight core:** PyTorch, Transformers, Kraken, and model weights require ~5.75 GB of disk on macOS (`.venv_htr` ~850 MB + 4 lazily downloaded models ~4.9 GB) or ~7.5–9 GB on Windows/Linux with CUDA (each model downloads only on first use), and are isolated in an optional `.venv_htr` (`requirements-htr.txt`).
   - **Visual-evidence priority:** Core reading and rasm verification work without external ML layers; neural models provide optional advisory signals only.
3. **Kraken scope & setup:** `--with-htr` (`requirements-htr.txt`) automatically prepares `OttomanNLP/Azra-1-Mini-0.8b` and the Helsinki neural LMs (downloaded lazily on first use). **`kraken` itself is not bundled in `requirements-htr.txt`**: to use Kraken for line segmentation/polygon masking (`satir_bol`) or local HTR (`satir_htr_oku`), install it separately inside `.venv_htr` (`pip install kraken`) and set `OSMANLICA_KRAKEN_MODEL=<path.mlmodel>` for Kraken recognition. Without Kraken, `satir_bol` seamlessly falls back to OpenCV.
4. **Target architecture:**
   ```text
   OpenCV + Kraken + Ottoman Turkish HTR model + user's GPT/Gemini/Claude model + dictionary, rasm, and optional neural verification
   ```

## Quick Installation (macOS, Linux, Raspberry Pi, Windows)

> **Instruction for Installing AI Agents (Antigravity / Codex / Claude Code):** If the user simply shares this repository URL and asks to *"install"* it without specifying whether they want `--with-htr`, ask the user one brief question before running `kurulum.py`: *"Alongside the lightweight core install, would you also like me to install the optional local HTR (`Azra-1-Mini-0.8b`) and Helsinki neural language models (`--with-htr`) for higher reading and verification accuracy on difficult manuscripts? (Requires Python 3.10+ and ~5.75 GB on macOS / ~7.5–9 GB with CUDA; models download lazily on first use; Helsinki models are `CC BY-NC 4.0` non-commercial academic use only.)"* Run with `--with-htr` if they say **yes**, or run the standard install if they say **no**.

```bash
python3 kurulum.py --client antigravity   # or --client codex / --client claude / --client all

# Optional: also create isolated .venv_htr for Azra HTR + Helsinki neural LMs (Python 3.10+; works with antigravity, codex, claude, and all)
python3 kurulum.py --client antigravity --with-htr   # or --client codex / claude / all --with-htr
```
*(In Antigravity chat, you can also ask directly to install with `--with-htr` for local HTR and neural language models. No manual model download is needed: once `.venv_htr` is created, each model downloads automatically from Hugging Face on first use.)*

- Creates an isolated `.venv` under `~/.osmanlica-uzmani/.venv` (never modifies system Python, no admin/sudo required).
- Verifies database SHA-256 and SQLite integrity (`PRAGMA quick_check`).
- Preserves all existing skills and MCP servers; automatically rolls back on failure.
- Runs a post-install smoke test across all 17 MCP tools and verifies the v2.5.2 rasm scorer. Optional profiles (`--profile core|academic-nlp|local-htr`) isolate non-MIT ML dependencies in `.venv_htr` (`requirements-htr.txt`, Python >= 3.10).

### Update & Uninstall
```bash
python3 kurulum.py --update
python3 kurulum.py --update --with-htr   # Add optional .venv_htr (Azra HTR + Helsinki neural LMs) to an existing install
python3 kurulum.py --uninstall
```

### Documentation
- Turkish README: [README.md](README.md)
- ChatGPT integration options: [docs/KURULUM_CHATGPT.md](docs/KURULUM_CHATGPT.md)
- Usage examples: [docs/ORNEK_KULLANIM.md](docs/ORNEK_KULLANIM.md)
- Open-data licenses & attributions: [LICENSE_NOTICES.md](LICENSE_NOTICES.md)
