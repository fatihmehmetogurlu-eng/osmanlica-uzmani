# Osmanlıca Uzmanı (v3.2.9) — Ottoman Turkish Archival Reading Skill & Local MCP Suite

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

> **Recent releases**
> - **`v3.2.9`** — Core accuracy & audit fixes: unmeasured HTR confidence stays `None` (no fake `0.70`), honest anti-loop flags forwarded via MCP, dot-preserving polygon padding and YOLO RTL column sorting, consensus voting/mixed-script guards, deskew/sürh/PDF-page validation, word-boundary legal LM routing, fail-closed feedback boosts, seal catalog ordering, no fabricated PAGE-XML baselines, and calendar/archive/Siyakat edge-case fixes. The v3.2.5 public KB is unchanged; no new CER/WER claim.
> - **`v3.2.8`** — Audit fixes: safe reading entries in a separate private archive, FTS searches, MCP error reporting, exact-date validation and safer uninstall. The v3.2.5 public KB is unchanged.
> - **`v3.2.7`** — Added Gemini CLI support. The installer checks updates in a temporary directory and attempts to restore the previous installation on failure. Use `--doctor` to check your setup. Reading comparisons preserve Ottoman letter distinctions and flag changed numbers and missing words.
> - **`v3.2.6`:** F7–F12 security & cross-platform fixes (SQLite `file:` URI escaping, PAGE-XML `DOCTYPE` and IIIF `requiredStatement` guards, `PALEO_TWIN_MAP` / Latin trigram fallback), CI caching (`macos-latest` timeout fix), pure MIT `LICENSE`, `CHANGELOG.md`, and `CITATION.cff` (reuses the unchanged `v3.2.5` open KB asset).
> - **`v3.2.5`:** Isolated `latin_ibare_frekans` (`5,450`) fallback in `ibare_ara.py` and expanded open statistical/factual KB (`3,034,276` bigrams, `2,024,804` trigrams, `407,268` period freqs, `55,170` unigrams, `1,308` prosopography entries, `2,066` diplomatic formulas; zero raw-text leaks).
> - For full release history, see [CHANGELOG.en.md](CHANGELOG.en.md) · [Türkçe](CHANGELOG.md).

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
3. **Kraken scope & setup:** `--with-htr` (`requirements-htr.txt`) automatically prepares `OttomanNLP/Azra-1-Mini-0.8b` and the Helsinki neural LMs (downloaded lazily on first use). **`kraken` itself is not bundled in `requirements-htr.txt`**: to use Kraken for line segmentation/polygon masking (`satir_bol`) or local HTR (`satir_htr_oku`), install it separately inside `.venv_kraken_yolo` (`pip install kraken`) and set `OSMANLICA_KRAKEN_MODEL=<path.mlmodel>` for Kraken recognition. OpenCV is the default. Explicit requests for unavailable engines report errors.
4. **Target architecture:**
   ```text
   OpenCV + Kraken + Ottoman Turkish HTR model + user's GPT/Gemini/Claude model + dictionary, rasm, and optional neural verification
   ```

## Quick Installation (macOS, Linux, Raspberry Pi, Windows)

> **Instruction for Installing AI Agents (Antigravity / Codex / Claude Code):** If the user simply shares this repository URL and asks to *"install"* it without specifying whether they want `--with-htr`, ask the user one brief question before running `kurulum.py`: *"Alongside the lightweight core install, would you also like me to install the optional local HTR (`Azra-1-Mini-0.8b`) and Helsinki neural language models (`--with-htr`) for higher reading and verification accuracy on difficult manuscripts? (Requires Python 3.10+ and ~5.75 GB on macOS / ~7.5–9 GB with CUDA; models download lazily on first use; Helsinki models are `CC BY-NC 4.0` non-commercial academic use only.)"* Run with `--with-htr` if they say **yes**, or run the standard install if they say **no**.

```bash
python3 kurulum.py --client antigravity   # or --client codex / --client claude / --client gemini / --client all

# Optional: also create isolated .venv_htr for Azra HTR + Helsinki neural LMs (Python 3.10+; works with antigravity, codex, claude, gemini, and all)
python3 kurulum.py --client antigravity --with-htr   # or --client codex / claude / gemini / all --with-htr
```
*(In Antigravity chat, you can also ask directly to install with `--with-htr` for local HTR and neural language models. No manual model download is needed: once `.venv_htr` is created, each model downloads automatically from Hugging Face on first use.)*

- Creates an isolated `.venv` under `~/.osmanlica-uzmani/.venv` (never modifies system Python, no admin/sudo required).
- Verifies database SHA-256 and SQLite integrity (`PRAGMA quick_check`).
- Preserves all existing skills and MCP servers; automatically rolls back on failure.
- Runs a post-install smoke test across all 17 MCP tools and verifies the v2.5.2 rasm scorer. Optional profiles (`--profile core|academic-nlp|local-htr`) isolate non-MIT ML dependencies in `.venv_htr` (`requirements-htr.txt`, Python >= 3.10).

### Gemini CLI and Gemini desktop

- **macOS / Linux / Raspberry Pi:** `python3 kurulum.py --client gemini`
- **Windows PowerShell:** `py -3 kurulum.py --client gemini`
- **Gemini for Mac:** In Task mode, connect the installed runtime manually via Customize → Connectors → Custom → Local MCP. A real `rasm_ara` tool call was verified on Mac; full file access is never enabled by the installer.
- **Gemini for Windows:** Desktop Local MCP availability has not been verified. Use Gemini CLI on Windows and Linux/Raspberry Pi.

CLI and desktop connectors are separate. Follow the [Gemini installation guide](docs/INSTALL_GEMINI.en.md) for setup, verification and security considerations ([Turkish](docs/KURULUM_GEMINI.md)).

### Update & Uninstall

For updates, diagnostics and removal, use the original client name. Replace `codex` with `gemini`, `claude` or `antigravity`. Use `py -3` on Windows. The read-only check verifies paths and the database digest. It does not run models.

`python3 kurulum.py --client codex --doctor`

```bash
python3 kurulum.py --client codex --update
python3 kurulum.py --client codex --update --with-htr   # Add optional .venv_htr (Azra HTR + Helsinki neural LMs) to an existing install
python3 kurulum.py --client codex --uninstall
```

### Documentation
- Turkish README: [README.md](README.md)
- Changelog: [CHANGELOG.en.md](CHANGELOG.en.md) · [Türkçe](CHANGELOG.md)
- Citation metadata: [CITATION.cff](CITATION.cff)
- ChatGPT desktop with local computer access and MCP support: download the repository, run `python3 kurulum.py --client chatgpt` (Windows: `py -3 kurulum.py --client chatgpt`), then restart the server under Settings → MCP servers and open a new chat. Python 3.9+ is required. This uses the shared Codex configuration; a separate Codex CLI installation is not required. ChatGPT web needs a separate remote connection. See [docs/KURULUM_CHATGPT.md](docs/KURULUM_CHATGPT.md).
- Usage examples: [docs/ORNEK_KULLANIM.md](docs/ORNEK_KULLANIM.md)
- Open-data licenses & attributions: [LICENSE_NOTICES.md](LICENSE_NOTICES.md)

For isolated segmentation, point `OSMANLICA_KRAKEN_YOLO_PYTHON` to the absolute Python executable in the environment containing Kraken or Ultralytics. Set `OSMANLICA_YOLO_LINE_MODEL` to your local YOLO weights.

### Adding a reading to a private archive

The public knowledge base is read-only. To add a reading, use `python osmanlica_sorgula.py --arsiv-db /path/private_archive.db --okuma-ekle reading.json`. Use `--arsiv-db` with `--okumalar` to search that same archive. The archive file and its `dogrulanmis_okumalar` table must already exist.

Siyakat image assets and example data are not included in this package; `siyakat.py test` reports the missing examples.

For Hijri and Rumi dates, three-digit years from 200 through 399 are interpreted as Ottoman archival abbreviations by adding 1000. Check the historical context; missing or approximate days are not converted as exact dates.
