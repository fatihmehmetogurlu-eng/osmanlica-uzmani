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
