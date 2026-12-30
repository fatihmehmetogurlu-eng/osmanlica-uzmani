"""Gemini CLI installer tests; no credentials, private knowledge base, or CLI needed."""
import json
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import kurulum as k


def test_gemini_paths_and_venv_layout(tmp_path, monkeypatch):
    monkeypatch.setattr(Path, "home", lambda: tmp_path)
    assert k._default_mcp_config("gemini") == tmp_path / ".gemini/settings.json"
    assert k._default_skills_dir("gemini") == tmp_path / ".gemini/skills/osmanlica-uzmani"
    assert k._default_mcp_config("antigravity") == tmp_path / ".gemini/config/mcp_config.json"
    assert k._default_skills_dir("antigravity") == tmp_path / ".gemini/config/skills/osmanlica-uzmani"
    venv = tmp_path / "İzole ortam" / ".venv"
    for system, suffix in [("Windows", "Scripts/python.exe"), ("Linux", "bin/python"), ("Darwin", "bin/python")]:
        monkeypatch.setattr(k.platform, "system", lambda s=system: s)
        assert k._venv_python(venv) == venv / suffix


def test_gemini_preserves_settings_other_servers_and_policies(tmp_path):
    home = tmp_path / "test home Ç"
    cfg = tmp_path / ".gemini" / "settings.json"
    cfg.parent.mkdir()
    other = {"command": "other", "args": ["--test"], "trust": True}
    prior = {
        "general": {"defaultApprovalMode": "default"},
        "mcp": {"allowed": ["other"], "excluded": ["blocked"]},
        "mcpServers": {"other": other},
        "unknown": {"mixed": [1, True, "Türkçe"]},
    }
    cfg.write_text(json.dumps(prior), encoding="utf-8")
    python = k._venv_python(home / ".venv")
    server = home / "osmanlica_mcp_server.py"
    k._guard_existing_private_installation(home, tmp_path / "skill", cfg, client="gemini")
    k._update_gemini_mcp_config(cfg, python, server, home)
    data = json.loads(cfg.read_text(encoding="utf-8"))
    entry = data["mcpServers"].pop(k.MCP_SERVER_NAME)
    assert data == prior
    assert entry["command"] == str(python.absolute())
    assert entry["args"] == [str(server.absolute())]
    assert entry["trust"] is False
    assert entry["env"]["OSMANLICA_PUBLIC_ONLY"] == "1"
    assert entry["env"]["OSMANLICA_PROFILE"] == "public_local"
    assert entry["env"][k.GEMINI_MANAGED_ENV] == k.MANAGED_BY_ID
    assert k._is_managed_gemini_entry(entry, home)

    # Managed update retains user-specific timeout, policy and extra HTR settings.
    entry.update({"timeout": 100000, "excludeTools": ["duzeltme_kaydet"]})
    entry["env"]["OSMANLICA_KRAKEN_MODEL"] = str(home / "karaken.mlmodel")
    entry["env"]["OSMANLICA_ALLOWED_IMAGE_ROOTS"] = str(home / "restricted")
    data["mcpServers"][k.MCP_SERVER_NAME] = entry
    cfg.write_text(json.dumps(data), encoding="utf-8")
    k._update_gemini_mcp_config(cfg, python, server, home)
    updated = json.loads(cfg.read_text(encoding="utf-8"))["mcpServers"][k.MCP_SERVER_NAME]
    assert updated["timeout"] == 100000
    assert updated["excludeTools"] == ["duzeltme_kaydet"]
    assert updated["env"]["OSMANLICA_KRAKEN_MODEL"] == str(home / "karaken.mlmodel")
    assert updated["env"]["OSMANLICA_ALLOWED_IMAGE_ROOTS"] == str(home / "restricted")
    assert k._remove_from_mcp_config(cfg, "gemini", home)
    assert json.loads(cfg.read_text(encoding="utf-8")) == prior


@pytest.mark.parametrize("raw", [
    "{bad json",
    '{"mcpServers":[]}',
    '[]',
    '{"mcpServers":{},"mcpServers":{}}',
    '{"general":{"a":NaN}}',
    '',
])
def test_gemini_rejects_invalid_or_ambiguous_settings_without_writing(tmp_path, raw):
    cfg = tmp_path / "settings.json"
    cfg.write_text(raw, encoding="utf-8")
    home = tmp_path / "home"
    with pytest.raises(ValueError):
        k._guard_existing_private_installation(home, tmp_path / "skill", cfg, client="gemini", force=True)
    with pytest.raises(ValueError):
        k._update_gemini_mcp_config(cfg, home / "python", home / "osmanlica_mcp_server.py", home, force=True)
    assert cfg.read_text(encoding="utf-8") == raw


@pytest.mark.parametrize("entry", [
    {"command": "custom-private-server"},
    {"command": "manual-public", "env": {"OSMANLICA_PUBLIC_ONLY": "1"}},
    None,
    {"url": "https://example.invalid/mcp"},
])
def test_gemini_preserves_unmanaged_same_name(tmp_path, entry):
    cfg = tmp_path / "settings.json"
    initial = json.dumps({"mcpServers": {k.MCP_SERVER_NAME: entry}})
    cfg.write_text(initial, encoding="utf-8")
    home = tmp_path / "home"
    skill = tmp_path / "skill"
    with pytest.raises(PermissionError):
        k._guard_existing_private_installation(home, skill, cfg, client="gemini")
    with pytest.raises(PermissionError):
        k._update_gemini_mcp_config(cfg, home / "python", home / "osmanlica_mcp_server.py", home)
    assert k._remove_from_mcp_config(cfg, "gemini", home) is False
    with pytest.raises(PermissionError):
        k.uninstall(home, skill, cfg, client="gemini")
    assert cfg.read_text(encoding="utf-8") == initial


def test_gemini_uninstall_preserves_shared_runtime(tmp_path):
    home = tmp_path / "home"
    skill = tmp_path / "skill"
    cfg = tmp_path / ".gemini/settings.json"
    home.mkdir()
    skill.mkdir()
    db = home / "data" / "osmanlica_public_kb.db"
    db.parent.mkdir()
    db.write_bytes(b"sentinel")
    k._write_managed_marker(home, home, db, "test", "codex")
    k._write_managed_marker(home, home, db, "test", "gemini")
    k._write_managed_marker(skill, home, db, "test", "gemini")
    k._update_gemini_mcp_config(cfg, home / "python", home / "osmanlica_mcp_server.py", home)
    res = k.uninstall(home, skill, cfg, client="gemini")
    assert res["remaining_clients"] == ["codex"]
    assert res["removed_install_home"] is False
    assert db.read_bytes() == b"sentinel"
    assert not skill.exists()
    assert k.MCP_SERVER_NAME not in json.loads(cfg.read_text(encoding="utf-8"))["mcpServers"]


def test_gemini_uninstall_does_not_remove_other_clients_runtime(tmp_path):
    home = tmp_path / "home"
    home.mkdir()
    k._write_managed_marker(home, home, home / "db", "test", "codex")
    with pytest.raises(PermissionError):
        k.uninstall(home, tmp_path / "skill", tmp_path / "settings.json", client="gemini", force=True)
    assert home.is_dir()


def test_gemini_cli_dispatch(tmp_path, monkeypatch):
    monkeypatch.setattr(Path, "home", lambda: tmp_path)
    calls = []
    def install(**kwargs):
        calls.append(kwargs)
        return {"status": "OK"}
    def uninstall(home, skill, cfg, **kwargs):
        calls.append(dict(install_home=home, skill_dir=skill, mcp_config_path=cfg, **kwargs))
        return {"status": "UNINSTALLED"}
    monkeypatch.setattr(k, "install_or_update", install)
    monkeypatch.setattr(k, "uninstall", uninstall)
    for flag in (None, "--update", "--uninstall"):
        monkeypatch.setattr(sys, "argv", ["kurulum.py", "--client", "gemini"] + ([flag] if flag else []))
        assert k.main() == 0
        assert calls[-1]["client"] == "gemini"
        assert calls[-1]["mcp_config_path"] == k._default_mcp_config("gemini")
        assert calls[-1]["skill_dir"] == k._default_skills_dir("gemini")
    calls.clear()
    monkeypatch.setattr(sys, "argv", ["kurulum.py", "--client", "all"])
    assert k.main() == 0
    assert [c["client"] for c in calls] == ["antigravity", "codex", "claude", "gemini"]


def test_all_preflights_gemini_before_other_clients(tmp_path, monkeypatch):
    monkeypatch.setattr(Path, "home", lambda: tmp_path)
    cfg = k._default_mcp_config("gemini")
    cfg.parent.mkdir()
    cfg.write_text('{"mcpServers":{"osmanlica-uzmani":{"command":"manual"}}}', encoding="utf-8")
    calls = []
    monkeypatch.setattr(k, "install_or_update", lambda **kwargs: calls.append(kwargs))
    monkeypatch.setattr(sys, "argv", ["kurulum.py", "--client", "all"])
    with pytest.raises(PermissionError):
        k.main()
    assert not calls


def test_all_uninstall_preflight_preserves_other_clients(tmp_path, monkeypatch):
    monkeypatch.setattr(Path, "home", lambda: tmp_path)
    home = k._default_install_home()
    home.mkdir()
    k._write_managed_marker(home, home, home / "db", "test", "codex")
    k._write_managed_marker(home, home, home / "db", "test", "gemini")
    cfg = k._default_mcp_config("gemini")
    cfg.parent.mkdir()
    cfg.write_text('{"mcpServers":{"osmanlica-uzmani":{"command":"manual"}}}', encoding="utf-8")
    calls = []
    monkeypatch.setattr(k, "uninstall", lambda *a, **kw: calls.append(kw))
    monkeypatch.setattr(sys, "argv", ["kurulum.py", "--client", "all", "--uninstall"])
    with pytest.raises(PermissionError):
        k.main()
    assert not calls
    assert home.is_dir()
