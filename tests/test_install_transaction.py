import json
from pathlib import Path
import sys
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import kurulum as k


@pytest.fixture
def targets(tmp_path):
    home, skill, config = [tmp_path / n for n in ("home", "skill", "client.json")]
    for p in (home, skill):
        p.mkdir()
        (p / "example").write_bytes(b"old")
    config.write_bytes(b"{}")
    return home, skill, config


@pytest.mark.parametrize("damage", ["copy", "hash", "swap", "concurrent", "restore"])
def test_rollback(targets, damage, monkeypatch):
    home, skill, cfg = targets
    txn = k._StagedInstall(*targets)
    copy = k.shutil.copytree
    move = Path.replace
    def broken_copy(src, dst, *args, **kw):
        if src == skill and damage == "copy":
            raise OSError("copy failed")
        result = copy(src, dst, *args, **kw)
        if src == skill and damage == "hash":
            (dst / "example").write_bytes(b"bad")
        return result
    def broken_move(src, dst):
        if src == txn.staged[skill] and damage in ("swap", "restore"):
            raise OSError("swap failed")
        if dst == home and src.name == "old-home" and damage == "restore":
            raise OSError("restore failed")
        return move(src, dst)
    monkeypatch.setattr(k.shutil, "copytree", broken_copy)
    monkeypatch.setattr(Path, "replace", broken_move)
    try:
        with pytest.raises((RuntimeError, OSError)):
            pending = txn.prepare()
            (pending[0] / "example").write_bytes(b"new")
            if damage == "concurrent":
                cfg.write_bytes(b"changed")
            txn.publish()
    finally:
        txn.cleanup()
    original = txn.roots[0] / "old-home" if damage == "restore" else home
    assert (original / "example").read_bytes() == b"old"
    assert (skill / "example").read_bytes() == b"old"
    assert cfg.read_bytes() == (b"changed" if damage == "concurrent" else b"{}")


@pytest.mark.parametrize("client", ["codex", "claude"])
def test_keep_env(targets, client):
    home, _, cfg = targets
    extra = {"OSMANLICA_KRAKEN_YOLO_PYTHON": "python", "OSMANLICA_YOLO_LINE_MODEL": "model.pt"}
    args = (cfg, Path(sys.executable), home / "mcp.py", home)
    if client == "codex":
        cfg.write_text(k.CODEX_BEGIN_MARKER + '\n[mcp_servers.osmanlica-uzmani]\n'
                       'env = { OSMANLICA_PUBLIC_ONLY="1", OSMANLICA_KRAKEN_YOLO_PYTHON="python", '
                       'OSMANLICA_YOLO_LINE_MODEL="model.pt" }\n' + k.CODEX_END_MARKER + '\n')
        k._update_codex_toml_config(*args)
        data = k._parse_and_validate_toml(cfg.read_text(encoding="utf-8"))["mcp_servers"]
    else:
        cfg.write_text(json.dumps({"mcpServers": {k.MCP_SERVER_NAME: {"env": {
            "OSMANLICA_PUBLIC_ONLY": "1", **extra}}}}))
        k._update_json_mcp_config(*args)
        data = json.loads(cfg.read_text(encoding="utf-8"))["mcpServers"]
    assert extra.items() <= data[k.MCP_SERVER_NAME]["env"].items()


def test_deterministic_manifest():
    import subprocess
    subprocess.run([sys.executable, str(k.REPO_ROOT / "scripts/refresh_manifest.py"), "--check"], check=True)


def test_gemini_uninstall_with_alternate_home_spelling(tmp_path, monkeypatch):
    # Simulate aliases such as RUNNER~1 on Windows and /tmp on macOS.
    (tmp_path / "alias").mkdir()
    base = tmp_path / "alias" / ".."
    home, skill, cfg = (base / n for n in ("home", "skill", "settings.json"))
    monkeypatch.setattr(k, "_install_database", lambda p, **kw: (p / "data" / "example.db", "stub"))
    monkeypatch.setattr(k, "_run_smoke_test", lambda *a, **kw: {"ok": True, "tools_count": 17})
    k.install_or_update(home, skill, cfg, client="gemini", create_venv=False, install_pip_deps=False)
    assert k._read_managed_marker(skill)["install_home"] == str(home.resolve())
    result = k.uninstall(home, skill, cfg, client="gemini")
    assert result["removed_install_home"] and result["removed_skill_dir"]
