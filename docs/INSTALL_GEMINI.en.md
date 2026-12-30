# Install Osmanlıca Uzmanı for Gemini

[Turkish guide](KURULUM_GEMINI.md)

## Platform support

| Client | Installation |
| --- | --- |
| Gemini CLI — macOS, Windows, Linux (including ARM64/Raspberry Pi) | Automated MCP and skill configuration using `--client gemini` |
| Gemini for Mac desktop, Task mode | Manual Local MCP connection below; a real `rasm_ara` call was verified on Apple Silicon |
| Gemini for Windows desktop | Local MCP availability was not verified; use Gemini CLI on Windows |
| Linux / Raspberry Pi | Use Gemini CLI; no official native desktop client was verified |
| Gemini web/mobile | This local stdio setup does not directly connect; an authorized remote MCP connection is separate |

CLI and desktop connectors are separate clients. A local runtime and its 17 tools can be shared, but the desktop app does not automatically import the CLI settings.

## Gemini CLI: macOS, Linux, Raspberry Pi

Install Python 3.9+, Git and [Gemini CLI](https://geminicli.com/docs/get-started/installation/) (check its supported operating systems and Node.js 20+ requirement).

```bash
git clone https://github.com/fatihmehmetogurlu-eng/osmanlica-uzmani.git
cd osmanlica-uzmani
python3 kurulum.py --client gemini
```

## Gemini CLI: Windows PowerShell

```powershell
git clone https://github.com/fatihmehmetogurlu-eng/osmanlica-uzmani.git
Set-Location osmanlica-uzmani
py -3 kurulum.py --client gemini
```

Use `python` if the Python launcher is unavailable. The installer provisions an isolated runtime and verified public database under `~/.osmanlica-uzmani`, using `.venv/bin/python` on macOS/Linux or `.venv/Scripts/python.exe` on Windows. It manages only:

- `~/.gemini/settings.json` → `mcpServers.osmanlica-uzmani`, or `%USERPROFILE%\.gemini\settings.json` on Windows.
- `~/.gemini/skills/osmanlica-uzmani/` (equivalent user directory on Windows).

Antigravity uses a separate `.gemini/config/mcp_config.json`. Existing unrelated settings, MCP servers and global MCP policies are preserved. Invalid/ambiguous JSON and unmanaged same-name entries are not silently overwritten. The installer does not automatically enable trust. If a same-name manual entry exists, use a separate target or back it up and review it rather than automatically forcing replacement.

### Verification

Check the installer's `status=OK`, `smoke_test.ok=true`, 17 tools and `public_local` profile, then open a new CLI session:

```bash
gemini mcp list
gemini
```

Use `/mcp list` and `/skills list`. Work only in explicitly trusted workspaces; review any existing global MCP allow/exclude policy without weakening it automatically. Model inference requires the usual Gemini account/network connection; local lookup tools need no additional paid API key.

Test prompt: **Call the Osmanlıca Uzmanı MCP connector's rasm_ara tool with query="کتاب", limit=1. Report the first result and source; do not use other tools or answer from memory.** Confirm actual tool execution, not merely a plausible model answer.

Update: `python3 kurulum.py --client gemini --update` (Windows: `py -3`).
Uninstall: `python3 kurulum.py --client gemini --uninstall`. Only managed Gemini CLI entries are removed; the runtime is retained when other managed clients still use it. Manually attached desktop connectors are not counted as installed clients, so consider those before removing the shared runtime. `--client all` also includes Gemini CLI.

## Gemini for Mac: manual Local MCP connector

If the common runtime is already installed, reuse it rather than downloading another database. Otherwise run the Python installer above; you need not launch Gemini CLI. The CLI installer does not change the desktop application's private settings.

1. Go to **Task** mode in Gemini for Mac.
2. Open **Customize → Connectors → + Custom → Local MCP**.
3. Set the name to `osmanlica-uzmani-mcp` or `osmanlica-uzmani`. If a skill has the same name, select the connector rather than merely the skill.
4. Use a command with absolute paths. Replace `YOUR_USERNAME` and the install path with your actual values from the installer output (`install_home`, `python_bin`):

```bash
/usr/bin/env OSMANLICA_HOME="/Users/YOUR_USERNAME/.osmanlica-uzmani" OSMANLICA_PROFILE=public_local OSMANLICA_PUBLIC_ONLY=1 PYTHONUTF8=1 PYTHONIOENCODING=utf-8 "/Users/YOUR_USERNAME/.osmanlica-uzmani/.venv/bin/python" "/Users/YOUR_USERNAME/.osmanlica-uzmani/osmanlica_mcp_server.py"
```

Run the same command in Terminal first if needed: `mcp_startup` and `tool_count: 17` should appear on stderr. Waiting on stdin is normal; press Ctrl+C to exit.

5. Leave **Allow full file access** off initially and connect only the required install/work folders. In the tested Mac app, restricted startup failed; the user explicitly enabled full file access and the subsequent connection and `rasm_ara` call succeeded. This option may grant broad access to all files and folders. It is never enabled automatically by the installer. If you do not accept that access, use Gemini CLI instead. Do not unintentionally share private documents or credentials.
6. Select **Next / Connect**, then choose the Osmanlıca Uzmanı **connector** under the @ menu in Task mode and run the verification prompt. A one-time tool approval is sufficient.

The Mac-specific local MCP interface has not been verified on the Windows desktop application. Use the supported Windows/Linux Gemini CLI installation rather than assuming desktop parity.

## References

- [Gemini CLI MCP servers](https://geminicli.com/docs/tools/mcp-server/)
- [Gemini CLI settings](https://geminicli.com/docs/cli/settings/)
- [Gemini CLI agent skills](https://geminicli.com/docs/cli/using-agent-skills/)
- [Gemini desktop platforms](https://gemini.google/desktop/)

A successful local tool call is not evidence of document-reading accuracy, every tool's behavior in every client, or web/mobile connectivity.
