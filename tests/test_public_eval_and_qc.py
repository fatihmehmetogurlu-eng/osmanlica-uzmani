#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Public package synthetic regression tests (no private data or paths)."""

from __future__ import annotations

import importlib.util
import json
import math
import subprocess
import sys
from pathlib import Path

import pytest
from PIL import Image, ImageDraw

ROOT = Path(__file__).resolve().parent.parent
SCRIPTS = ROOT / "skills" / "osmanlica-uzmani" / "scripts"
EVAL_OTTO = ROOT / "scripts" / "eval_ottoarch_gold.py"


def _load(name: str, path: Path):
    spec = importlib.util.spec_from_file_location(name, str(path))
    assert spec and spec.loader
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def test_public_eval_ottoarch_gold_cli_runs_without_pythonpath(tmp_path: Path):
    p_help = subprocess.run(
        [sys.executable, str(EVAL_OTTO), "--help"],
        cwd=str(ROOT),
        capture_output=True,
        text=True,
        timeout=20,
    )
    assert p_help.returncode == 0, p_help.stderr

    refs = tmp_path / "refs.jsonl"
    preds = tmp_path / "preds.jsonl"
    refs.write_text(
        json.dumps(
            {
                "id": "SYN_1",
                "script": "rika",
                "reference_latin": "Devlet-i Aliyye sene 1327",
                "verified_by_expert": True,
            },
            ensure_ascii=False,
        )
        + "\n",
        encoding="utf-8",
    )
    preds.write_text(
        json.dumps(
            {"id": "SYN_1", "prediction": "Devlet-i Aliyye sene 1327"},
            ensure_ascii=False,
        )
        + "\n",
        encoding="utf-8",
    )
    p_run = subprocess.run(
        [
            sys.executable,
            str(EVAL_OTTO),
            "--refs",
            str(refs),
            "--preds",
            str(preds),
            "--db",
            str(tmp_path / "none.db"),
            "--synthetic",
        ],
        cwd=str(ROOT),
        capture_output=True,
        text=True,
        timeout=20,
    )
    assert p_run.returncode == 0, p_run.stderr
    report = json.loads(p_run.stdout)
    assert report["overall"]["micro_relaxed_cer_pct"] == 0.0


def test_public_feedback_permission_escalation_blocked_and_revocation(tmp_path: Path):
    fm = _load("fm_pub", SCRIPTS / "feedback_memory.py")
    fb_db = tmp_path / "feedback.db"
    crop = tmp_path / "c.png"
    Image.new("RGB", (64, 32), (242, 238, 228)).save(crop, "PNG")

    fm.record_correction(
        dogru_latin="devlet",
        dogru_arapca="دولت",
        rasm_iskelet="دولٮ",
        gorsel_yolu=str(crop),
        belge_id="PUB_1",
        uzman_onayi=True,
        uzman_kimligi="exp1",
        veri_kullanim_izni="local_only",
        db_path=fb_db,
    )
    refused = fm.record_correction(
        dogru_latin="devlet",
        dogru_arapca="دولت",
        rasm_iskelet="دولٮ",
        gorsel_yolu=str(crop),
        belge_id="PUB_1",
        uzman_onayi=True,
        uzman_kimligi="exp1",
        izin_onayi=False,
        veri_kullanim_izni="public_cc_by",
        db_path=fb_db,
    )
    assert refused["izin_yukseltme_reddedildi"] is True
    assert refused["veri_kullanim_izni"] == "local_only"
    assert fm.export_htr_dataset(tmp_path / "pub.jsonl", db_path=fb_db, export_target="public_release")["exported"] == 0

    ok_esc = fm.record_correction(
        dogru_latin="devlet",
        dogru_arapca="دولت",
        rasm_iskelet="دولٮ",
        gorsel_yolu=str(crop),
        belge_id="PUB_1",
        uzman_onayi=False,
        izin_onayi=True,
        izin_yetkilisi="board",
        veri_kullanim_izni="public_cc_by",
        db_path=fb_db,
    )
    assert ok_esc["veri_kullanim_izni"] == "public_cc_by"
    assert fm.export_htr_dataset(tmp_path / "pub2.jsonl", db_path=fb_db, export_target="public_release")["exported"] == 1

    rev = fm.record_correction(
        dogru_latin="devlet",
        dogru_arapca="دولت",
        rasm_iskelet="دولٮ",
        gorsel_yolu=str(crop),
        belge_id="PUB_1",
        uzman_onayi=False,
        veri_kullanim_izni="local_only",
        db_path=fb_db,
    )
    assert rev["veri_kullanim_izni"] == "local_only"
    assert fm.export_htr_dataset(tmp_path / "pub3.jsonl", db_path=fb_db, export_target="public_release")["exported"] == 0


def test_public_eval_metrics_and_partial_stamp_qc():
    em = _load("em_pub", SCRIPTS / "eval_metrics.py")
    sb = _load("sb_pub", SCRIPTS / "satir_bol.py")
    if str(SCRIPTS) not in sys.path:
        sys.path.insert(0, str(SCRIPTS))
    pod = _load("pod_pub", SCRIPTS / "post_ocr_dogrula.py")

    ent = em.compute_entity_category_metrics("Ali ile Ali", "Ali", ref_entities={"proper_names": ["Ali", "Ali"]})
    assert ent["proper_names"]["matched"] == 1
    assert ent["proper_names"]["recall_pct"] == 50.0
    assert ent["proper_names"]["precision_pct"] is None

    cal = em.compute_confidence_calibration([{"confidence": math.nan, "correct": "false"}])
    assert cal["checked"] is False and cal["rejected_invalid_count"] == 1

    gate = pod.gate_ocr_prior([{"text": "مكتوب", "confidence": 0.9}, {"text": "Ahmed", "confidence": 0.95}, {"text": "احمد", "confidence": 0.95}])
    assert gate["tokens"][0]["status"] == "anchor"
    assert gate["tokens"][1]["status"] == "sensitive_entity_review"
    assert gate["tokens"][2]["status"] == "sensitive_entity_review"

    partial_crop = Image.new("RGB", (800, 60), (242, 238, 228))
    pdr = ImageDraw.Draw(partial_crop)
    for x in range(180, 760, 20):
        pdr.rectangle([(x, 18), (x + 12, 42)], fill=(30, 25, 20))
    qc = sb.assess_line_crop_quality(
        partial_crop,
        {"satir_no": 1, "y_top": 900, "y_bot": 960, "y_merkez": 930, "orijinal_sayfa_bbox_px": [0, 900, 800, 960]},
        (800, 1200),
        stamp_regions=[{"bbox_px": [20, 890, 180, 980], "tur": "cerceveli_arsiv_damgasi"}],
    )
    assert qc["bolge_turu"] == "ana_metin"
    assert qc["qc_durum"] == "inceleme_gerekli"
    assert "damga_metin_cakismasi" in qc["qc_uyarilari"]

    # 1000px genişlik, x=200..800 damga (%60 yatay örtüşme), her iki dışında gerçek metin
    wide_crop = Image.new("RGB", (1000, 60), (242, 238, 228))
    wdr = ImageDraw.Draw(wide_crop)
    for x in range(20, 180, 24):
        wdr.rectangle([(x, 18), (x + 12, 42)], fill=(30, 25, 20))
    for x in range(820, 980, 24):
        wdr.rectangle([(x, 18), (x + 12, 42)], fill=(30, 25, 20))
    qc_w = sb.assess_line_crop_quality(
        wide_crop,
        {"satir_no": 2, "y_top": 900, "y_bot": 960, "y_merkez": 930, "orijinal_sayfa_bbox_px": [0, 900, 1000, 960]},
        (1000, 1200),
        stamp_regions=[{"bbox_px": [200, 890, 800, 970], "tur": "cerceveli_arsiv_damgasi"}],
    )
    assert qc_w["bolge_turu"] == "ana_metin"
    assert qc_w["qc_durum"] == "inceleme_gerekli"
    assert "damga_metin_cakismasi" in qc_w["qc_uyarilari"]


def test_f8_import_pagexml_rejects_doctype_beyond_4kb(tmp_path: Path):
    px = _load("px_f8", SCRIPTS / "pagexml_iiif.py")
    pad = b"<!-- " + (b"x" * 4200) + b" -->\n"
    late_xml = tmp_path / "late_doctype.xml"
    late_xml.write_bytes(
        b'<?xml version="1.0" encoding="utf-8"?>\n'
        + pad
        + b'<!DOCTYPE PcGts [<!ENTITY x "a">]>\n'
        + b'<PcGts><Page imageFilename="a.png" imageWidth="10" imageHeight="10"/></PcGts>'
    )
    with pytest.raises(ValueError, match="DOCTYPE|ENTITY"):
        px.import_pagexml(late_xml)


def test_f9_parse_iiif_handles_null_required_statement():
    px = _load("px_f9", SCRIPTS / "pagexml_iiif.py")
    manifest = {
        "@context": "http://iiif.io/api/presentation/3/context.json",
        "label": {"tr": ["Belge"]},
        "requiredStatement": None,
        "items": [],
    }
    res = px.parse_iiif_manifest(manifest)
    assert res["iiif_version"] == "3"
    assert res["attribution"] == ""


def test_f10_paleo_twin_maps_v324_unicode_variants():
    ra = _load("ra_f10", SCRIPTS / "rasm_ara.py")
    assert ra.to_rasm("سݣا", loose=True) == "SLL"
    for ch in ("ە", "ہ", "ۂ", "ۃ"):
        assert ra.to_rasm("مکتوب" + ch, loose=True) == "MLBRBE"


def test_f11_score_candidates_uses_latin_prev2_next2_trigram():
    import sqlite3

    rs = _load("rs_f11", SCRIPTS / "rasm_scoring_v252.py")
    con = sqlite3.connect(":memory:")
    con.execute("CREATE TABLE latin_trigram (w1 TEXT, w2 TEXT, w3 TEXT, frekans INTEGER)")
    con.execute("INSERT INTO latin_trigram VALUES ('devlet', 'i', 'aliyye', 50)")
    con.execute("INSERT INTO latin_trigram VALUES ('aliyye', 'i', 'osmaniyye', 50)")
    con.commit()
    try:
        cand = [{"kelime_latin": "aliyye", "kelime_arap": "عليه", "kategori": "Tam İskelet (Rasm)", "anlam": "yüce"}]
        res_prev = rs.score_candidates_v252(con, cand, prev2_word="devlet", prev_word="i")
        assert res_prev[0]["skor_kirilimi"]["baglam_alt_bilesenler"]["latin_trigram"] > 0.0
        res_next = rs.score_candidates_v252(con, cand, next_word="i", next2_word="osmaniyye")
        assert res_next[0]["skor_kirilimi"]["baglam_alt_bilesenler"]["latin_trigram"] > 0.0
    finally:
        con.close()
