"""Run the same regressions against public and development layouts."""
import os
import subprocess
import sys
from pathlib import Path

import pytest
from PIL import Image

ROOT = Path(__file__).resolve().parents[1]
SCRIPTS = ROOT / "skills" / "osmanlica-uzmani" / "scripts"
if not SCRIPTS.is_dir():
    SCRIPTS = ROOT / "osmanlica-uzmani" / "scripts"
sys.path[:0] = [str(ROOT), str(SCRIPTS)]
import osmanlica_mcp_server as server
import post_ocr_dogrula as post
import htr_engine
import satir_bol


@pytest.mark.parametrize("a,b", [
    ("100 akçe", "1000 akçe"), ("١٢٩٣", "١٢٩٤"), ("سنه ١٢٩٣", "سنه ١٢٩٤"),
    ("ك", "گ"), ("گ", "ڭ"), ("ى", "ی"), ("ه", "ة"), ("ا", "آ"),
    ("فرمان صادر", "دولت صادر"), ("bir akçe", "bir yüz akçe"), ("Ali", "Ali Bey"),
])
def test_disagreement(a, b):
    for left, right in ((a,b), (b,a)):
        for result in (post.align_dual_readings(left, right), post.align_multi_readings([left, right])):
            assert result["uyusmazlik_sayisi"] >= 1
            assert result["konsensus_yuzde"] < 100


def test_digits_keep_original():
    result = post.align_dual_readings("١٢٩٣", "1293")
    assert result["konsensus_yuzde"] == 100
    assert result["kelimeler"][0]["text"] == "١٢٩٣"


@pytest.mark.parametrize("reported", ["azra", "churro"])
def test_churro_dispatch(monkeypatch, reported):
    monkeypatch.setattr(server, "_validate_safe_image_path", lambda _: Path("sample.png"))
    monkeypatch.setattr(htr_engine, "resolve_htr_python", lambda **kw: Path(sys.executable))
    def worker(images, **kw):
        assert kw["backend"] == "churro"
        return {"durum": "ok", "backend": reported, "results": [{"ham_metin": "test"}]}
    monkeypatch.setattr(htr_engine, "run_htr_subprocess", worker)
    result = server.tool_satir_htr_oku({"dosya_yolu": "sample.png", "backend": "churro"})
    assert result["backend"] == "churro"
    assert (result["durum"] == "ok") == (reported == "churro")


@pytest.mark.parametrize("timeout", [True, False])
def test_worker_cleanup(tmp_path, monkeypatch, timeout):
    calls = []
    monkeypatch.setattr(satir_bol, "resolve_kraken_yolo_python", lambda: tmp_path / "python")
    def worker(cmd, **kwargs):
        path = Path(cmd[cmd.index("--worker-image") + 1])
        assert path.is_file()
        calls.append(path)
        assert kwargs["timeout"] == 5
        if timeout:
            raise subprocess.TimeoutExpired(cmd, 5)
        return subprocess.CompletedProcess(cmd, 9, "", "model missing")
    monkeypatch.setattr(subprocess, "run", worker)
    with pytest.raises(RuntimeError, match="timed out" if timeout else "exit=9.*model missing"):
        satir_bol._run_isolated_line_detector(Image.new("L", (30, 12)), "kraken", timeout=5)
    assert not calls[0].exists()


def test_bad_python(monkeypatch):
    monkeypatch.setenv("OSMANLICA_KRAKEN_YOLO_PYTHON", "missing-python")
    with pytest.raises(RuntimeError):
        satir_bol.resolve_kraken_yolo_python()
    with pytest.raises(RuntimeError):
        htr_engine.resolve_kraken_python()
