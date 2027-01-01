#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Windows compatibility regression tests (no private data or PyTorch install required)."""
import os
import sys
import types
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parent.parent
SCRIPTS_DIR = ROOT / "skills" / "osmanlica-uzmani" / "scripts"

if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))
if str(SCRIPTS_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPTS_DIR))

import htr_engine  # noqa: E402
import kurulum  # noqa: E402


def test_resolve_htr_python_detects_windows_scripts_layout(tmp_path: Path, monkeypatch) -> None:
    monkeypatch.delenv("OSMANLICA_HTR_PYTHON", raising=False)
    monkeypatch.delenv("OSMANLICA_HOME", raising=False)
    win_py = tmp_path / ".venv_htr" / "Scripts" / "python.exe"
    win_py.parent.mkdir(parents=True, exist_ok=True)
    win_py.write_bytes(b"")

    found = htr_engine.resolve_htr_python(script_dir=tmp_path)
    assert found is not None
    assert found == Path(os.path.abspath(str(win_py)))


def test_select_torch_device_cuda_bf16_and_fp16_fallback() -> None:
    def _make_fake_torch(bf16_supported: bool):
        fake = types.ModuleType("torch")
        fake.bfloat16 = "bf16"
        fake.float16 = "fp16"
        fake.float32 = "fp32"
        fake.cuda = types.SimpleNamespace(
            is_available=lambda: True,
            is_bf16_supported=lambda: bf16_supported,
        )
        fake.backends = types.SimpleNamespace(
            mps=types.SimpleNamespace(is_available=lambda: False)
        )
        return fake

    with mock.patch.dict(sys.modules, {"torch": _make_fake_torch(True)}):
        assert htr_engine._select_torch_device_and_dtype("auto") == ("cuda", "bf16")
        assert htr_engine._select_torch_device_and_dtype("cuda") == ("cuda", "bf16")

    with mock.patch.dict(sys.modules, {"torch": _make_fake_torch(False)}):
        assert htr_engine._select_torch_device_and_dtype("auto") == ("cuda", "fp16")
        assert htr_engine._select_torch_device_and_dtype("cuda") == ("cuda", "fp16")


def test_build_clean_env_sets_utf8_and_preserves_windows_vars(monkeypatch) -> None:
    monkeypatch.setenv("USERPROFILE", r"C:\Users\Tester")
    monkeypatch.setenv("SYSTEMROOT", r"C:\Windows")
    monkeypatch.setenv("TEMP", r"C:\Temp")

    env = kurulum._build_clean_env({"OSMANLICA_PROFILE": "public_local"})
    assert env["PYTHONUTF8"] == "1"
    assert env["PYTHONIOENCODING"] == "utf-8"
    assert env["USERPROFILE"] == r"C:\Users\Tester"
    assert env["SYSTEMROOT"] == r"C:\Windows"
    assert env["TEMP"] == r"C:\Temp"
    assert env["OSMANLICA_PROFILE"] == "public_local"


def test_verify_source_manifest_passes() -> None:
    result = kurulum._verify_source_manifest()
    assert result["verified"] is True
    assert result["checked_files"] >= 40


def test_validate_htr_index_url() -> None:
    import pytest

    ok = kurulum._validate_htr_index_url("  https://download.pytorch.org/whl/cu124  ")
    assert ok == "https://download.pytorch.org/whl/cu124"

    for bad in ("", "http://example.com/simple", "--trusted-host foo", "https://example.com/a b", "file:///tmp/x"):
        with pytest.raises(ValueError):
            kurulum._validate_htr_index_url(bad)


def test_f4_verify_sqlite_db_handles_hash_in_path(tmp_path: Path) -> None:
    import sqlite3

    db_path = tmp_path / "dir#1" / "kb.db"
    db_path.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(str(db_path))
    try:
        conn.execute("CREATE TABLE sozluk (kelime TEXT)")
        conn.execute("INSERT INTO sozluk (kelime) VALUES ('devlet')")
        conn.execute("CREATE TABLE db_meta (key TEXT PRIMARY KEY, value TEXT)")
        conn.execute("INSERT INTO db_meta (key, value) VALUES ('profile', 'public_local')")
        conn.commit()
    finally:
        conn.close()

    try:
        kurulum._verify_sqlite_db(db_path, ROOT)
    except sqlite3.OperationalError as exc:
        raise AssertionError(f"SQLite URI failed to open path containing '#': {exc}") from exc
    except Exception:
        # Policy checks after SQLite open are acceptable for this minimal fixture.
        pass


def test_f5_update_codex_toml_config_escapes_quotes(tmp_path: Path, monkeypatch) -> None:
    # '"' is illegal in Windows directory names. Exercise the serialization
    # of a synthetic quoted path without resolving that impossible path on NTFS.
    home = tmp_path.resolve() / 'dir"quote' / "home"
    toml_path = tmp_path / "config.toml"
    if os.name == "nt":
        real_resolve = type(home).resolve

        def resolve_test_path(path, *args, **kwargs):
            if path == home:
                return home
            return real_resolve(path, *args, **kwargs)

        monkeypatch.setattr(type(home), "resolve", resolve_test_path)
    monkeypatch.setattr(kurulum, "_default_allowed_image_roots", lambda _h: str(home / "work"))
    kurulum._update_codex_toml_config(
        toml_path,
        home / "python.exe",
        home / "osmanlica_mcp_server.py",
        home,
    )
    parser = kurulum._load_toml_parser(allow_bootstrap=False)
    parsed = parser.loads(toml_path.read_text(encoding="utf-8"))
    srv = parsed["mcp_servers"]["osmanlica-uzmani"]
    assert srv["command"] == str(home / "python.exe")
    assert srv["args"] == [str(home / "osmanlica_mcp_server.py")]
    assert srv["env"]["OSMANLICA_HOME"] == str(home.resolve())
    assert srv["env"]["OSMANLICA_ALLOWED_IMAGE_ROOTS"] == str(home / "work")
    assert kurulum._toml_escape_basic(r'a\b"c') == r'a\\b\"c'


def test_f6_allowed_image_roots_rejects_windows_drive_root(monkeypatch) -> None:
    from pathlib import PureWindowsPath

    import osmanlica_mcp_server as srv

    class _FakeWinPath(PureWindowsPath):
        def expanduser(self):
            return self

        def resolve(self):
            return self

    monkeypatch.setenv("OSMANLICA_ALLOWED_IMAGE_ROOTS", "C:\\")
    monkeypatch.setattr(os, "pathsep", ";")
    monkeypatch.setattr(srv, "Path", _FakeWinPath)
    assert srv._get_allowed_image_roots() == []


def test_detect_nvidia_cuda_index_url(monkeypatch) -> None:
    import subprocess

    monkeypatch.delenv("OSMANLICA_HTR_NO_CUDA_AUTO", raising=False)
    monkeypatch.setattr(kurulum.platform, "system", lambda: "Windows")
    monkeypatch.setattr(kurulum.shutil, "which", lambda name: "nvidia-smi.exe" if name == "nvidia-smi" else None)

    cases = [
        ("CUDA Version: 12.8", "https://download.pytorch.org/whl/cu128"),
        ("CUDA Version: 12.6", "https://download.pytorch.org/whl/cu126"),
        ("CUDA Version: 12.4", "https://download.pytorch.org/whl/cu124"),
        ("CUDA Version: 12.1", "https://download.pytorch.org/whl/cu121"),
        ("CUDA Version: 11.8", "https://download.pytorch.org/whl/cu118"),
        ("CUDA Version: 11.2", None),
    ]
    for stdout_line, expected in cases:
        fake_cp = subprocess.CompletedProcess(["nvidia-smi"], 0, stdout=f"| NVIDIA-SMI 560  {stdout_line} |", stderr="")
        monkeypatch.setattr(kurulum.subprocess, "run", lambda *a, _cp=fake_cp, **kw: _cp)
        assert kurulum._detect_nvidia_cuda_index_url() == expected

    # Disable via env var
    monkeypatch.setenv("OSMANLICA_HTR_NO_CUDA_AUTO", "1")
    assert kurulum._detect_nvidia_cuda_index_url() is None
    monkeypatch.delenv("OSMANLICA_HTR_NO_CUDA_AUTO", raising=False)

    # Missing nvidia-smi returns None
    monkeypatch.setattr(kurulum.shutil, "which", lambda _name: None)
    assert kurulum._detect_nvidia_cuda_index_url() is None

    # macOS returns None
    monkeypatch.setattr(kurulum.platform, "system", lambda: "Darwin")
    monkeypatch.setattr(kurulum.shutil, "which", lambda _name: "/usr/bin/nvidia-smi")
    assert kurulum._detect_nvidia_cuda_index_url() is None


def test_extract_torch_requirements() -> None:
    reqs = kurulum._extract_torch_requirements(ROOT / "requirements-htr.txt")
    assert reqs == ["torch==2.16.0", "torchvision==0.29.2"]


def test_f7_open_kb_readonly_handles_hash_in_path(tmp_path: Path) -> None:
    import sqlite3
    import osmanlica_core as core

    db_dir = tmp_path / "dir#1"
    db_dir.mkdir()
    db_path = db_dir / "test.db"
    con = sqlite3.connect(str(db_path))
    con.execute("CREATE TABLE sozluk (id INTEGER PRIMARY KEY, kelime TEXT)")
    con.execute("INSERT INTO sozluk (kelime) VALUES ('ferman')")
    con.commit()
    con.close()

    ro_con = core.open_kb_readonly(profile="private_local", env_db_path=str(db_path))
    try:
        assert ro_con.execute("SELECT kelime FROM sozluk").fetchone() == ("ferman",)
    finally:
        ro_con.close()


def test_f12_all_readonly_sqlite_uris_handle_hash_in_path(tmp_path: Path) -> None:
    import importlib.util
    import sqlite3

    scripts = ROOT / "skills" / "osmanlica-uzmani" / "scripts"
    targets = [
        scripts / "rasm_ara.py",
        scripts / "post_ocr_dogrula.py",
        scripts / "feedback_memory.py",
        ROOT / "scripts" / "eval_ottoarch_gold.py",
    ]
    for p in targets:
        assert 'f"file:{' not in p.read_text(encoding="utf-8"), f"unescaped SQLite URI in {p.name}"

    db_dir = tmp_path / "dir#1"
    db_dir.mkdir()
    db_path = db_dir / "fb.db"
    con = sqlite3.connect(str(db_path))
    con.execute("CREATE TABLE sozluk (id INTEGER PRIMARY KEY, kelime TEXT)")
    con.execute("INSERT INTO sozluk (kelime) VALUES ('ferman')")
    con.commit()
    con.close()

    spec = importlib.util.spec_from_file_location("fm_f12_reg", str(scripts / "feedback_memory.py"))
    fm = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(fm)
    ro_con = fm._connect(db_path, readonly=True)
    try:
        assert ro_con.execute("SELECT kelime FROM sozluk").fetchone()[0] == "ferman"
    finally:
        ro_con.close()


def test_kurulum_has_no_host_pil_import() -> None:
    import re

    src = (ROOT / "kurulum.py").read_text(encoding="utf-8")
    assert "from PIL import Image as _PILImage" not in src
    assert not re.search(r"^\s*(?:from\s+PIL|import\s+PIL)\b", src, re.MULTILINE)


def test_chatgpt_cli_uses_shared_codex_install_and_uninstall(monkeypatch, capsys):
    """The desktop alias must reuse ownership, paths and removal semantics."""
    calls = []

    def install(**kwargs):
        calls.append(kwargs)
        return {"client": kwargs["client"], "status": "OK"}

    def uninstall(home, skill, config, **kwargs):
        calls.append({"install_home": home, "skill_dir": skill,
                      "mcp_config_path": config, **kwargs})
        return {"client": kwargs["client"], "status": "OK"}

    monkeypatch.setattr(kurulum, "install_or_update", install)
    monkeypatch.setattr(kurulum, "uninstall", uninstall)
    for flag in (None, "--update", "--uninstall"):
        argv = ["kurulum.py", "--client", "chatgpt"]
        if flag:
            argv.append(flag)
        monkeypatch.setattr(sys, "argv", argv)
        assert kurulum.main() == 0
        capsys.readouterr()
        assert calls[-1]["client"] == "codex"
        assert calls[-1]["skill_dir"] == kurulum._default_skills_dir("codex")
        assert calls[-1]["mcp_config_path"] == kurulum._default_mcp_config("codex")
