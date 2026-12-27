# Osmanlıca Uzmanı (v3.0.0) — Ottoman Turkish Archival Reading Skill & Local MCP Suite

**Osmanlıca Uzmanı** is an open-source skill and local Model Context Protocol (MCP) toolset that works with **your own AI model** (Antigravity, Codex, Claude Code, or other MCP-compatible clients) to read, transcribe, and historically verify Ottoman Turkish archival documents and printed texts.

> **Best results are achieved with Antigravity:** For the highest reading accuracy and full local verification, **Antigravity** is recommended.
>
> **How to get the best result:**
> 1. **Install for Antigravity:** Run `python3 kurulum.py --client antigravity` or ask Antigravity directly to install the skill from this repository URL.
> 2. **Use high-resolution local files:** Keep your document (`JPG`/`PNG`/`WEBP`/`PDF`) in an accessible local folder so the `belge_hazirla` and `satir_bol` MCP tools can automatically apply Sauvola background cleanup, curved-line deskewing, and line-by-line zoomed crops.
> 3. **Choose a strong multimodal (vision) model:** For dense **Rik'a**, **Divanî**, and **Siyâkat** manuscripts in particular, select the strongest vision-capable model available in your client.
> 4. **Explicitly trigger the skill:** Invoke `/osmanlica-uzmani` or ask to *"read this line by line using the Osmanlıca Uzmanı skill, with date/place-name and rasm verification."*
> 5. **Add `--with-htr` for extra reading & verification accuracy *(Optional, recommended)*:** Installing with `python3 kurulum.py --client antigravity --with-htr` enables local Arabic-script manuscript HTR (`Azra-1-Mini-0.8b`), contextual OOV word reranking (`ota-roberta-base` / `kadisicilleri`), and historical person/place/institution NER (`ota-mdeberta-v3-base-ner`), noticeably improving reading and verification quality on challenging manuscripts. *(Disk footprint: isolated `.venv_htr` ~850 MB on macOS / ~2.5–4 GB with CUDA + 4 models downloaded lazily on first use, ~4.9 GB combined → ~5.75 GB total on macOS, ~7.5–9 GB with CUDA. Helsinki models are `CC BY-NC 4.0` non-commercial academic use only.)*

> **Important tip for long, faded, or dense documents:** Rather than only dragging the image into chat, sharing its **local file path** (e.g., `/Users/.../Desktop/document.webp`) is specifically recommended. This lets `belge_hazirla` and `satir_bol` run at full original resolution without chat-upload downscaling, applying Sauvola background cleanup, curved-line deskewing, and line-by-line zoomed crops for the highest reading accuracy. *(On macOS Finder, right-click the file, hold `Option (⌥)`, and choose **"Copy ... as Pathname"**.)*

- **No extra paid API required:** Uses your existing AI client's model.
- **Offline-first verification:** Downloads and SHA-256-verifies the GitHub Release open-data SQLite database (`osmanlica_public_kb.db.gz`) with **380,637** open dictionary & corpus-attested records (**110,251** unique Arabic-script spellings, **69,174** verified Latin transcriptions, **40,166** direct meanings + **29,892** inflected forms), **38,760** Ottoman phrases, **130,591** historical place names, **164,679** Ottoman bigrams, **1,248,966** Latin bigrams, **1,154,893** Latin trigrams, **97,423** period-normalized word frequencies (`ppm`), **2,036** diplomatic formulas, **101** Siyâkat signs, **79** BOA archive fund codes, **63** morphology rules, and **16 local MCP tools** (including `gorsel_kelime_ara` visual paleography bank, `duzeltme_kaydet` with lossless word-crop persistence & expert-approval gating, `satir_htr_oku` with Azra-1-Mini-0.8b/Kraken support, `belge_hazirla`, `satir_bol` with RTL multi-column/dense-line split, optional Kraken polygon masking & dual-view output, optional lossless PNG via `kayipsiz=true` / `OSMANLICA_MCP_LOSSLESS=1`, `bolge_yakinlastir` 3-panel micro-zoom + rasm loop, `satir_rasm_coz` beam-search decoder, `satir_htr_oku` with per-word confidence slicing, and `metin_dogrula` dual-reading consensus & bidirectional OOV ranking), plus startup self-reporting and `OSMANLICA_MIN_VERSION` stale-server protection.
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
3. **Kraken scope (v3.0.0):** When installed in `.venv_htr`, Kraken provides advanced line segmentation/polygon masking (especially for Rik'a, Divanî, Ta'lîk, curved/dense, multi-column, or faded documents) as well as optional local HTR via `satir_htr_oku` alongside `OttomanNLP/Azra-1-Mini-0.8b`.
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
- Runs a post-install smoke test across all 16 MCP tools and verifies the v2.5.2 rasm scorer. Optional local HTR/LM dependencies are pinned in `requirements-htr.txt` (isolated `.venv_htr`, Python >= 3.10).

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
