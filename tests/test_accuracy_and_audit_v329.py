#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Comprehensive regression tests for v3.2.9 core accuracy and audit fixes."""

from __future__ import annotations

import json
import math
import os
import sqlite3
import subprocess
import sys
import types
from pathlib import Path
from unittest.mock import MagicMock, patch

import numpy as np
import pytest
from PIL import Image, ImageDraw

ROOT = Path(__file__).resolve().parents[1]
SCRIPTS = ROOT / "skills" / "osmanlica-uzmani" / "scripts"
if not SCRIPTS.is_dir():
    SCRIPTS = ROOT / "osmanlica-uzmani" / "scripts"
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))
if str(SCRIPTS) not in sys.path:
    sys.path.insert(0, str(SCRIPTS))

import belge_hazirla  # noqa: E402
import feedback_memory  # noqa: E402
import htr_engine  # noqa: E402
import muhur_eslestir  # noqa: E402
import neural_lm  # noqa: E402
import osmanlica_mcp_server as mcp_server  # noqa: E402
import pagexml_iiif  # noqa: E402
import post_ocr_dogrula  # noqa: E402
import satir_bol  # noqa: E402
import siyakat  # noqa: E402
import takvim_cevir  # noqa: E402


# --- 1. HTR confidence = None (no fabricated 0.70) & MCP flag forwarding ---

def test_missing_token_probs_return_none_and_gate_rejects_anchor():
    entries = htr_engine.align_token_probs_to_words(["دو", "لت", " ", "عل", "يه"], [None, None, math.nan])
    assert [e["text"] for e in entries] == ["دولت", "عليه"]
    assert all(e["confidence"] is None for e in entries)

    tagged = htr_engine.align_qwen_tagged_token_probs(
        ["<arab>", "فر", "مان", "</arab>", "<latn>", "ferman", "</latn>"],
        [0.9, None, None, 0.9, 0.9, math.nan, 0.9],
    )
    assert tagged["arabic"][0]["confidence"] is None
    assert tagged["latin"][0]["confidence"] is None

    gate = post_ocr_dogrula.gate_ocr_prior(
        [
            {"text": "مكتوب", "confidence": None},
            {"text": "قلم", "confidence": math.nan},
            {"text": "دفتر", "confidence": True},
            {"text": "كتاب", "confidence": 0.92},
        ],
        threshold=0.65,
    )
    assert gate["anchor_count"] == 1
    assert gate["unmeasured_confidence_count"] == 3
    for idx in (0, 1, 2):
        tok = gate["tokens"][idx]
        assert tok["status"] == "uncertain_gated"
        assert tok["locked_text"] is None
        assert tok["confidence"] is None
        assert tok["guven_olculmedi"] is True
        assert tok["needs_zoom"] is True
    assert gate["tokens"][3]["status"] == "anchor"


def test_azra_line_trims_excess_horizontal_margins_and_keeps_uniform_image(tmp_path: Path):
    wide_blank = Image.new("RGB", (2000, 128), (245, 245, 245))
    dr = ImageDraw.Draw(wide_blank)
    dr.rectangle([800, 40, 1200, 90], fill=(20, 20, 20))
    p_text = tmp_path / "line_text.png"
    wide_blank.save(p_text)
    canvas, content_h = htr_engine._azra_line_with_meta(p_text)
    assert content_h == 128
    assert canvas.width < 1000
    assert canvas.width % 64 == 0 and canvas.height % 64 == 0

    uniform = Image.new("RGB", (781, 113), (240, 240, 240))
    p_uni = tmp_path / "uni.png"
    uniform.save(p_uni)
    u_canvas = htr_engine._azra_line(p_uni)
    assert u_canvas.width % 64 == 0 and u_canvas.height % 64 == 0
    assert u_canvas.getpixel((0, 0)) == (240, 240, 240)


def test_mcp_forwards_htr_loop_and_squash_diagnostics(monkeypatch):
    monkeypatch.setattr(mcp_server, "_validate_safe_image_path", lambda _: Path("sample.png"))
    monkeypatch.setattr(htr_engine, "resolve_htr_python", lambda **kw: Path(sys.executable))
    monkeypatch.setattr(
        htr_engine,
        "run_htr_subprocess",
        lambda images, **kw: {
            "durum": "ok",
            "backend": "azra",
            "model": "test",
            "results": [
                {
                    "ham_metin": "مكتوب",
                    "token_entries": [{"text": "مكتوب", "confidence": None}],
                    "loop_detected": True,
                    "loop_recovered": False,
                    "loop_unresolved": True,
                    "hit_token_limit": True,
                    "aspect_squashed": True,
                    "scaled_image_size": [4096, 128],
                }
            ],
        },
    )
    out = mcp_server.tool_satir_htr_oku({"dosya_yolu": "sample.png", "backend": "azra", "rasm_coz": False})
    assert out["loop_detected"] is True
    assert out["loop_recovered"] is False
    assert out["loop_unresolved"] is True
    assert out["hit_token_limit"] is True
    assert out["aspect_squashed"] is True
    assert out["scaled_image_size"] == [4096, 128]
    assert out["guven_kapisi"]["unmeasured_confidence_count"] == 1


# --- 2. satir_bol: fallback_grid, vertical dot preservation, YOLO RTL sorting ---

def test_satir_bol_no_cv2_labels_fallback_grid_and_handles_tiny_height(monkeypatch):
    monkeypatch.setattr(satir_bol, "HAS_CV2", False)
    tiny = Image.new("RGB", (100, 8), (255, 255, 255))
    lines = satir_bol.detect_curved_text_lines(tiny, backend="auto")
    assert all(ln["backend"] == "fallback_grid" for ln in lines)
    assert all("uyari" in ln for ln in lines)
    assert satir_bol.detect_curved_text_lines(Image.new("RGB", (20, 2), (255, 255, 255))) == []
    assert satir_bol.detect_text_lines(Image.new("RGB", (20, 2), (255, 255, 255))) == []


def test_polygon_mask_preserves_dots_above_and_below_boundary():
    img = Image.new("RGB", (200, 120), (248, 244, 236))
    dr = ImageDraw.Draw(img)
    # Main line band y=45..75
    dr.rectangle([40, 52, 160, 68], fill=(25, 20, 18))
    # Dot (i'câm) 6 px above boundary (y=37..40) and 6 px below (y=80..83)
    dr.rectangle([95, 37, 99, 40], fill=(20, 15, 12))
    dr.rectangle([110, 80, 114, 83], fill=(20, 15, 12))
    meta = {
        "y_top": 45,
        "y_bot": 75,
        "y_merkez": 60,
        "boundary": [(35, 45), (165, 45), (165, 75), (35, 75)],
        "curve_points": [(35, 60), (165, 60)],
    }
    masked = satir_bol._apply_polygon_mask(img, meta, pad=8, feather_px=0)
    assert masked.getpixel((97, 38))[0] < 80
    assert masked.getpixel((112, 81))[0] < 80


def test_yolo_sort_lines_rtl_two_columns():
    fake_img = Image.new("RGB", (1000, 600), (255, 255, 255))
    # 2 columns: left (x=80..420), right (x=580..920)
    boxes = np.array([
        [80, 100, 420, 140],   # left col, row 1
        [580, 120, 920, 160],  # right col, row 1 (must be first overall!)
        [80, 200, 420, 240],   # left col, row 2
        [580, 220, 920, 260],  # right col, row 2
    ], dtype=np.float32)
    fake_r0 = types.SimpleNamespace(
        boxes=types.SimpleNamespace(xyxy=boxes),
        masks=None,
    )
    fake_yolo = MagicMock()
    fake_yolo.return_value.predict.return_value = [fake_r0]
    fake_mod = types.ModuleType("ultralytics")
    fake_mod.YOLO = fake_yolo
    fake_pt = Path("fake.pt")
    with patch.object(satir_bol, "resolve_yolo_line_model", return_value=fake_pt), patch.dict(
        sys.modules, {"ultralytics": fake_mod}
    ):
        lines = satir_bol._detect_lines_yolo_inproc(fake_img, model_path=str(fake_pt))
    assert [(ln["sutun_no"], ln["y_top"]) for ln in lines] == [
        (1, 120),
        (1, 220),
        (2, 100),
        (2, 200),
    ]
    assert [ln["satir_no"] for ln in lines] == [1, 2, 3, 4]


# --- 3. post_ocr_dogrula: align_multi_readings 4 fixes + mixed script guard ---

def test_align_multi_readings_weights_single_source_majority_delete_and_mixed_script():
    # Zero weight must exclude the reading, not coerce it to 1.0
    res_zero = post_ocr_dogrula.align_multi_readings([
        {"kaynak": "m1", "metin": "Devlet Aliyye", "agirlik": 1.0},
        {"kaynak": "m2", "metin": "Devlet Aliyye", "agirlik": 1.0},
        {"kaynak": "ignored", "metin": "Tamamen Yanlış", "agirlik": 0.0},
    ])
    assert res_zero["model_sayisi"] == 2
    assert res_zero["konsensus_orani"] == 1.0

    with pytest.raises(ValueError):
        post_ocr_dogrula.align_multi_readings([
            {"kaynak": "m1", "metin": "Devlet", "agirlik": -1.0},
        ])

    # Single source must NOT claim 100% consensus
    single = post_ocr_dogrula.align_multi_readings([{"kaynak": "solo", "metin": "Devlet Aliyye"}])
    assert single["tek_kaynak"] is True
    assert single["konsensus_orani"] is None
    assert single["konsensus_yuzde"] is None
    assert all(k["needs_zoom"] is True for k in single["kelimeler"])

    # 2/3 majority must pass the default 2/3 threshold
    maj = post_ocr_dogrula.align_multi_readings([
        "Devlet Aliyye",
        "Devlet Aliyye",
        "Devlet Aliye",
    ])
    assert maj["konsensus_orani"] == 1.0
    assert maj["ortak_metin"] == "Devlet Aliyye"

    # Deletion (<bos>) vote winning must NOT re-insert the deleted pivot word
    deleted = post_ocr_dogrula.align_multi_readings([
        {"kaynak": "p", "metin": "bir fazla kelime", "agirlik": 1.0},
        {"kaynak": "a", "metin": "bir kelime", "agirlik": 1.0},
        {"kaynak": "b", "metin": "bir kelime", "agirlik": 1.0},
    ])
    assert "fazla" not in deleted["ortak_metin"].split()
    assert any(k.get("silme_oyu_kazandi") is True and k.get("silinen_aday") == "fazla" for k in deleted["kelimeler"])

    # Mixed Arabic + Latin letters must be rejected
    mixed = post_ocr_dogrula.align_multi_readings(["دولت عليه", "Devlet Aliyye"])
    assert mixed["alfabe_uyusmazligi"] is True
    assert mixed["ortak_metin"] == ""
    assert mixed["kelimeler"] == []


# --- 4. belge_hazirla: PDF bounds, +/- skew, bright red sürh ---

def test_belge_hazirla_pdf_page_bounds_and_skew_and_surh(tmp_path: Path):
    fitz = pytest.importorskip("fitz")
    pdf_p = tmp_path / "two_page.pdf"
    doc = fitz.open()
    doc.new_page(width=200, height=200)
    doc.new_page(width=200, height=200)
    doc.save(str(pdf_p))
    doc.close()

    with pytest.raises(ValueError, match="Geçersiz PDF sayfa numarası"):
        belge_hazirla.load_image(str(pdf_p), page_num=5)
    with pytest.raises(ValueError, match="Geçersiz PDF sayfa numarası"):
        belge_hazirla.load_image(str(pdf_p), page_num=-1)

    # Both +6 and -6 degree skew should be reduced after deskew
    base = Image.new("RGB", (600, 400), (245, 240, 230))
    dr = ImageDraw.Draw(base)
    for y in range(60, 340, 40):
        dr.rectangle([80, y, 520, y + 10], fill=(20, 20, 20))
    for rot_deg in (6, -6):
        tilted = base.rotate(rot_deg, expand=True, fillcolor=(245, 240, 230))
        _, corr_angle = belge_hazirla.detect_and_deskew(tilted)
        assert abs(corr_angle) >= 3.0, f"rot={rot_deg} corr={corr_angle}"
        # Image.rotate(+rot_deg) rotates CCW, so correcting back needs opposite sign (~ -rot_deg)
        assert (corr_angle * rot_deg) < 0, f"wrong sign for rot={rot_deg}: corr={corr_angle}"

    # Bright red sürh ink (V > 235) and small 2 px red dots must be preserved
    surh_img = Image.new("RGB", (200, 120), (242, 232, 210))
    sdr = ImageDraw.Draw(surh_img)
    sdr.rectangle([20, 20, 100, 30], fill=(250, 25, 25))
    sdr.rectangle([120, 50, 121, 50], fill=(250, 25, 25))  # 2 px dot
    s_layer, _, meta = belge_hazirla.extract_red_ink_surh(surh_img)
    assert meta["surh_tespit"] is True
    assert s_layer is not None
    assert s_layer.getpixel((50, 25))[0] > 200
    assert s_layer.getpixel((120, 50))[0] > 200


# --- 5. neural_lm: word-boundary legal routing ---

def test_neural_lm_word_boundary_routing(monkeypatch):
    monkeypatch.delenv("OSMANLICA_LM_MODEL", raising=False)
    assert neural_lm.select_mlm_model("Eser") == neural_lm.DEFAULT_MLM_GENERAL
    assert neural_lm.select_mlm_model("Serasker") == neural_lm.DEFAULT_MLM_GENERAL
    assert neural_lm.select_mlm_model("Askeri") == neural_lm.DEFAULT_MLM_GENERAL
    assert neural_lm.select_mlm_model("Kadı Sicili") == neural_lm.DEFAULT_MLM_KADI
    assert neural_lm.select_mlm_model("Şer'iyye İlamı") == neural_lm.DEFAULT_MLM_KADI
    assert neural_lm.select_mlm_model("Ser'iyye") == neural_lm.DEFAULT_MLM_KADI


# --- 6. feedback_memory: fail-closed legacy schema & empty-rasm starvation ---

def test_feedback_memory_fail_closed_and_no_empty_rasm_starvation(tmp_path: Path):
    old_db = tmp_path / "legacy_fb.db"
    conn = sqlite3.connect(str(old_db))
    conn.execute(
        "CREATE TABLE corrections (id INTEGER PRIMARY KEY, dogru_latin TEXT, rasm_iskelet TEXT, hat_turu TEXT, prev_latin TEXT, next_latin TEXT, frekans INTEGER)"
    )
    conn.execute("INSERT INTO corrections VALUES (1, 'eski', 'اسکی', 'rika', '', '', 5)")
    conn.commit()
    conn.close()
    assert feedback_memory.lookup_feedback_boosts(rasm_iskelet="اسکی", db_path=old_db) == {}

    new_db = tmp_path / "new_fb.db"
    for i in range(105):
        feedback_memory.record_correction(
            dogru_latin=f"genel_{i}",
            rasm_iskelet="",
            hat_turu="rika",
            uzman_onayi=True,
            uzman_kimligi="exp1",
            db_path=new_db,
        )
    feedback_memory.record_correction(
        dogru_latin="hedef_kelime",
        rasm_iskelet="هدف",
        hat_turu="rika",
        uzman_onayi=True,
        uzman_kimligi="exp1",
        db_path=new_db,
    )
    boosts = feedback_memory.lookup_feedback_boosts(rasm_iskelet="هدف", hat_turu="rika", db_path=new_db)
    assert "hedef_kelime" in boosts


# --- 7. muhur_eslestir: no self-match when appending ---

def test_muhur_eslestir_does_not_return_self_on_add(tmp_path: Path):
    img = tmp_path / "seal.png"
    im = Image.new("RGB", (64, 64), (245, 240, 230))
    ImageDraw.Draw(im).ellipse([12, 12, 52, 52], fill=(30, 30, 30))
    im.save(img)
    cat = tmp_path / "catalog.json"
    p = subprocess.run(
        [sys.executable, str(SCRIPTS / "muhur_eslestir.py"), "--gorsel", str(img), "--katalog", str(cat), "--ekle-etiket", "yeni_muhur", "--backend", "lite"],
        capture_output=True,
        text=True,
        check=True,
    )
    out = json.loads(p.stdout)
    assert out["eklendi"] == "yeni_muhur"
    assert out["en_yakin_muhurler"] == []


# --- 8. pagexml_iiif: no fabricated baseline ---

def test_pagexml_omits_fabricated_baseline(tmp_path: Path):
    out_xml = pagexml_iiif.export_pagexml(
        (400, 200),
        [
            {"id": "no_base", "y_top": 10, "y_merkez": 25, "y_bot": 40, "x_left": 5, "x_right": 395},
            {"id": "with_base", "y_top": 50, "y_merkez": 65, "y_bot": 80, "baseline": [(10, 68), (390, 66)]},
        ],
        "p.png",
        tmp_path / "page.xml",
    )
    parsed = pagexml_iiif.import_pagexml(out_xml)
    l0, l1 = parsed["lines"]
    assert l0["baseline"] == [] and l0["has_baseline"] is False
    assert len(l1["baseline"]) == 2 and l1["has_baseline"] is True


# --- 9. v3.2.8 edge-case fixes: takvim_cevir, osmanlica_sorgula, siyakat ---

def test_takvim_zero_padded_year_and_invalid_bounds():
    assert takvim_cevir.parse_date_string("0287-03-12", "hicri") == (287, 3, 12)
    assert takvim_cevir.parse_date_string("287-03-12", "hicri") == (1287, 3, 12)
    assert takvim_cevir.parse_date_string("12-03-0287", "rumi") == (287, 3, 12)
    for bad in ("1327-13-01", "1327-02-31", "1327-00-05"):
        with pytest.raises(ValueError):
            takvim_cevir.parse_date_string(bad, "hicri")
    with pytest.raises(ValueError):
        takvim_cevir.parse_date_string("1909-02-29", "miladi")
    assert takvim_cevir.parse_date_string("1908-02-29", "miladi") == (1908, 2, 29)
    with pytest.raises(ValueError):
        takvim_cevir.convert_all(1335, 12, 30, "rumi")


def test_sorgula_archive_only_without_main_kb_and_order(tmp_path: Path):
    archive = tmp_path / "archive.db"
    with sqlite3.connect(archive) as c:
        c.execute(
            "CREATE TABLE dogrulanmis_okumalar (id INTEGER PRIMARY KEY, baslik TEXT, belge_turu TEXT, hat_turu TEXT, tarih_hicri_rumi TEXT, osmanlica_metin TEXT, transkripsiyon TEXT, gunumuz_turkcesi TEXT, notlar TEXT, rasm_iskelet TEXT)"
        )
    src = tmp_path / "r.json"
    src.write_text(json.dumps({"baslik": "yeni_kayit"}), encoding="utf-8")
    env = dict(os.environ, OSMANLICA_DB_PATH=str(tmp_path / "does_not_exist_kb.db"))
    proc = subprocess.run(
        [
            sys.executable,
            str(ROOT / "osmanlica_sorgula.py"),
            "--arsiv-db", str(archive),
            "--okuma-ekle", str(src),
            "--okumalar", "*",
        ],
        env=env,
        capture_output=True,
        text=True,
    )
    assert proc.returncode == 0, proc.stderr
    assert "yeni_kayit" in proc.stdout


def test_siyakat_partial_assets_preserve_index_alignment(tmp_path: Path, monkeypatch):
    monkeypatch.setattr(siyakat, "GORSEL_KLASORU", tmp_path)
    dizi = siyakat.siyakat_parcala(125)
    assert len(dizi) >= 2
    first_png = siyakat.gorsel_yolu(dizi[0])
    last_png = siyakat.gorsel_yolu(dizi[-1])
    last_png.write_bytes(b"png")
    res = siyakat.yaz(125)
    assert len(res["gorseller"]) == len(dizi)
    assert res["gorseller"][0] is None
    assert res["gorseller"][-1] == str(last_png)
    assert res["gorsel_haritasi"][0]["isaret"] == dizi[0]
    assert res["gorsel_haritasi"][0]["dosya"] is None
    assert res["eksik_gorseller"][0] == dizi[0]
    assert not first_png.exists()
