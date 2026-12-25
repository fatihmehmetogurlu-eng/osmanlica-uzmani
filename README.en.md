# Osmanlıca Uzmanı (v2.4.2.4) — Ottoman Turkish Archival Reading Skill & Local MCP Suite

**Osmanlıca Uzmanı** is an open-source skill and local Model Context Protocol (MCP) toolset that works with **your own AI model** (Antigravity, Codex, Claude Code, or other MCP-compatible clients) to read, transcribe, and historically verify Ottoman Turkish archival documents and printed texts.

- **No extra paid API required:** Uses your existing AI client's model.
- **Offline-first verification:** Downloads and SHA-256-verifies the GitHub Release open-data SQLite database (`osmanlica_public_kb.db.gz`) with **90,456** open dictionary & corpus-attested forms, **8,320** Ottoman phrases, **127,019** historical place names, **158,293** Ottoman bigrams, **58,582** word frequencies, **51,396** Latin bigrams (rebuilt strictly from verified open-license and 19th-century public-domain corpora), **2,036** diplomatic formulas, **101** Siyâkat signs, **63** morphology rules, and **8 local MCP tools**.
- **Supported scripts:** Rik'a, Divanî, Siyâkat, Ta'lîk, Nesih, Matbu (printed Ottoman), and mixed-script documents.
- **Academic honesty:** Marks unreadable words as `[okunamadı]`, provides alternative readings, separates Transcription / Modern Turkish / Historical Notes, and links optional extended dictionary lookups to the official free Kubbealtı Lugatı (`https://lugatim.com/s/<word>`) without scraping.
- **Licensing:** Software code is MIT-licensed ([LICENSE](LICENSE)). The Release database is governed by its component open-data licenses, including **CC BY-NC 4.0 (Non-Commercial)** for Ottoman Gazetteer and BUCOLIN HisTR place/entity entries — see [LICENSE_NOTICES.md](LICENSE_NOTICES.md).

## Quick Installation (macOS, Linux, Raspberry Pi, Windows)

```bash
python3 kurulum.py --client antigravity   # or --client codex / --client claude / --client all
```

- Creates an isolated `.venv` under `~/.osmanlica-uzmani/.venv` (never modifies system Python, no admin/sudo required).
- Verifies database SHA-256 and SQLite integrity (`PRAGMA quick_check`).
- Preserves all existing skills and MCP servers; automatically rolls back on failure.
- Runs a post-install smoke test across all 8 MCP tools.

### Update & Uninstall
```bash
python3 kurulum.py --update
python3 kurulum.py --uninstall
```

### Documentation
- Turkish README: [README.md](README.md)
- ChatGPT integration options: [docs/KURULUM_CHATGPT.md](docs/KURULUM_CHATGPT.md)
- Usage examples: [docs/ORNEK_KULLANIM.md](docs/ORNEK_KULLANIM.md)
- Open-data licenses & attributions: [LICENSE_NOTICES.md](LICENSE_NOTICES.md)
