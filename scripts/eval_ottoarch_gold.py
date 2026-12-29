#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
OttoArch-Gold — Sızıntısız Çok Hatlı Gerçek Arşiv Benchmark Çalıştırıcısı (eval_ottoarch_gold.py)

Özellikler:
1. Hat türüne göre katmanlı (stratified) değerlendirme:
   rika, divani, siyakat, talik, nesih, matbu
2. Ortak çekirdek motor (`eval_metrics.py`) ile Strict ve Relaxed CER/WER,
   S/D/I ayrımı, 1:2 / 2:1 satır hizalaması ve belirsizlik kapsamı.
3. Sıfır veri sızıntısı (zero-leakage) denetimi:
   Referans satırlarının `osmanlica_public_kb.db` (`sozluk`, `osmanlica_ibareler`, `kitap_sayfalari`)
   içinde birebir geçip geçmediğini kontrol eder ve `leakage_free` raporlar.
4. `OttomanNLP/benchmark-leaderboard` uyumlu JSON çıktı özeti üretir.

Kullanım:
  python3 scripts/eval_ottoarch_gold.py --refs refs.jsonl --preds preds.jsonl --out report.json
  python3 scripts/eval_ottoarch_gold.py --fixture osmanlica-uzmani-repo/tests/golden/ottoarch_stratified_cases.json
"""

from __future__ import annotations

import argparse
import json
import re
import sqlite3
import sys
from collections import Counter, defaultdict
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

ROOT_DIR = Path(__file__).resolve().parent.parent
for _cand in (
    ROOT_DIR / "osmanlica-uzmani" / "scripts",
    ROOT_DIR / "skills" / "osmanlica-uzmani" / "scripts",
):
    if _cand.is_dir():
        if str(_cand) not in sys.path:
            sys.path.insert(0, str(_cand))
        break

import eval_metrics  # noqa: E402

CANONICAL_SCRIPTS = ("rika", "divani", "siyakat", "talik", "nesih", "matbu")


def normalize_script_name(raw: str) -> str:
    s = eval_metrics.turkish_lower(raw or "genel")
    s = s.replace("'", "").replace("’", "").replace("‘", "")
    s = s.replace("â", "a").replace("î", "i").replace("û", "u")
    if s in ("rik'a", "rika", "ruqah"):
        return "rika"
    if "divan" in s:
        return "divani"
    if "siyak" in s:
        return "siyakat"
    if "talik" in s or "taliq" in s or "nestalik" in s:
        return "talik"
    if "nesih" in s or "naskh" in s or "sulus" in s:
        return "nesih"
    if "matbu" in s or "print" in s:
        return "matbu"
    return s or "genel"


def load_records(path: Path) -> List[Dict[str, Any]]:
    text = path.read_text(encoding="utf-8").strip()
    if not text:
        return []
    if path.suffix.lower() == ".jsonl":
        return [json.loads(line) for line in text.splitlines() if line.strip()]
    data = json.loads(text)
    if isinstance(data, list):
        return data
    if isinstance(data, dict):
        for key in ("items", "records", "cases", "samples"):
            if isinstance(data.get(key), list):
                return data[key]
    raise ValueError(f"Desteklenmeyen veri formatı: {path}")


def _extract_ref_text(rec: Dict[str, Any]) -> str:
    for k in ("reference_latin", "reference", "ref", "transkripsiyon", "draft_transcription", "text", "gold"):
        if rec.get(k) is not None and str(rec.get(k)).strip():
            return str(rec[k]).strip()
    return ""


def _extract_pred_text(rec: Dict[str, Any]) -> str:
    for k in ("prediction", "pred", "hypothesis", "hyp", "tahmin", "text"):
        if rec.get(k) is not None:
            return str(rec[k]).strip()
    return ""


def check_kb_leakage(
    refs: List[Dict[str, Any]],
    db_path: Optional[Path],
    min_ngram_chars: int = 20,
) -> Dict[str, Any]:
    """
    Referans metinlerinin `osmanlica_public_kb.db` içinde birebir sızıntı yapıp yapmadığını denetler.
    """
    if db_path is None or not db_path.is_file():
        return {
            "checked": False,
            "reason": "db_not_found",
            "leakage_free": None,
            "matched_count": 0,
            "total_refs": len(refs),
            "matches": [],
        }

    conn = sqlite3.connect(f"{Path(db_path).resolve().as_uri()}?mode=ro", uri=True)
    cur = conn.cursor()
    existing_tables = {
        r[0] for r in cur.execute("SELECT name FROM sqlite_master WHERE type='table'").fetchall()
    }

    matches: List[Dict[str, Any]] = []
    for rec in refs:
        rid = str(rec.get("id", ""))
        ref_txt = _extract_ref_text(rec)
        norm_ref = eval_metrics.normalize_relaxed(ref_txt)
        if len(norm_ref) < min_ngram_chars:
            continue

        found_in: List[str] = []
        if "osmanlica_ibareler" in existing_tables:
            row = cur.execute(
                "SELECT 1 FROM osmanlica_ibareler WHERE lower(ibare_latin) = ? OR lower(ibare_osmanlica) = ? LIMIT 1",
                (ref_txt.lower(), ref_txt.lower()),
            ).fetchone()
            if row:
                found_in.append("osmanlica_ibareler")

        if "kitap_sayfalari_fts" in existing_tables and not found_in:
            # Sadece güvenli alfanümerik snippet ile FTS5 exact phrase kontrolü
            snippet_words = [w for w in norm_ref.split() if w.isalnum()][:6]
            if len(snippet_words) >= 5:
                phrase = '"' + " ".join(snippet_words) + '"'
                try:
                    row = cur.execute(
                        "SELECT 1 FROM kitap_sayfalari_fts WHERE kitap_sayfalari_fts MATCH ? LIMIT 1",
                        (phrase,),
                    ).fetchone()
                    if row:
                        found_in.append("kitap_sayfalari_fts")
                except sqlite3.OperationalError:
                    pass

        if found_in:
            matches.append({"id": rid, "tables": found_in, "snippet": ref_txt[:80]})

    conn.close()
    return {
        "checked": True,
        "scope": "limited_lexical_overlap_only",
        "note": "Bu kontrol yalnızca yerel KB içinde tam/kısa ifade örtüşmesini tarar; model ön-eğitimi veya kaynak belge çakışması olmadığını kanıtlamaz.",
        "db_path": str(db_path),
        "leakage_free": len(matches) == 0,
        "matched_count": len(matches),
        "total_refs": len(refs),
        "matches": matches[:25],
    }


_NUM_RE = re.compile(r"\b\d{2,4}\b")


def _compute_numeric_f1_pct(ref_text: str, pred_text: str) -> Optional[float]:
    ref_nums = _NUM_RE.findall(ref_text or "")
    if not ref_nums:
        return None
    pred_nums = _NUM_RE.findall(pred_text or "")
    rc = Counter(ref_nums)
    pc = Counter(pred_nums)
    overlap = sum((rc & pc).values())
    if overlap == 0:
        return 0.0
    return round(100.0 * (2.0 * overlap) / (len(ref_nums) + len(pred_nums)), 2)


def _compute_line_coverage(ref_text: str, pred_text: str) -> Tuple[int, int, float, int, float]:
    ref_lines = [ln for ln in (ref_text or "").splitlines() if ln.strip()]
    pred_lines = [ln for ln in (pred_text or "").splitlines() if ln.strip()]
    r_cnt = len(ref_lines)
    p_cnt = len(pred_lines)
    if r_cnt == 0:
        return 0, p_cnt, 100.0, 0, 100.0
    if p_cnt == 0:
        return r_cnt, 0, 0.0, r_cnt, 0.0
    if ref_lines == pred_lines:
        return r_cnt, p_cnt, 100.0, 0, 100.0
    al = eval_metrics.align_lines(ref_lines, pred_lines, mode="relaxed")
    cov_pct = float(al.get("line_coverage_pct", 0.0))
    acc_pct = float(al.get("aligned_accurate_line_ratio_pct", 0.0))
    missing = int((al.get("alignment_counts") or {}).get("1:0", 0))
    return r_cnt, p_cnt, round(cov_pct, 2), missing, round(acc_pct, 2)


def check_split_leakage(
    test_refs: List[Dict[str, Any]],
    train_refs: Optional[List[Dict[str, Any]]],
    phash_max_hamming: int = 6,
) -> Dict[str, Any]:
    if not train_refs:
        return {
            "checked": False,
            "reason": "no_train_refs_provided",
            "leakage_free": None,
            "collisions": [],
        }

    train_archive = {str(r.get("archive_ref", "")).strip().lower() for r in train_refs if str(r.get("archive_ref", "")).strip()}
    train_scribe = {str(r.get("scribe_id", "")).strip().lower() for r in train_refs if str(r.get("scribe_id", "")).strip()}
    train_src_page = {
        (str(r.get("source_filename", "")).strip().lower(), str(r.get("image_page", "")).strip())
        for r in train_refs
        if str(r.get("source_filename", "")).strip() and r.get("image_page") is not None
    }
    train_sha = {str(r.get("image_sha256", "")).strip().lower() for r in train_refs if str(r.get("image_sha256", "")).strip()}
    train_phash = [
        (str(r.get("id", "")), str(r.get("image_phash", "")).strip().lower())
        for r in train_refs
        if str(r.get("image_phash", "")).strip()
    ]

    collisions: List[Dict[str, Any]] = []
    for rec in test_refs:
        rid = str(rec.get("id", ""))
        reasons: List[str] = []
        arch = str(rec.get("archive_ref", "")).strip().lower()
        if arch and arch in train_archive:
            reasons.append(f"archive_ref:{arch}")
        scribe = str(rec.get("scribe_id", "")).strip().lower()
        if scribe and scribe in train_scribe:
            reasons.append(f"scribe_id:{scribe}")
        sf = str(rec.get("source_filename", "")).strip().lower()
        sp = str(rec.get("image_page", "")).strip()
        if sf and rec.get("image_page") is not None and (sf, sp) in train_src_page:
            reasons.append(f"source_page:{sf}#p{sp}")
        sha = str(rec.get("image_sha256", "")).strip().lower()
        if sha and sha in train_sha:
            reasons.append(f"image_sha256:{sha[:12]}")
        ph = str(rec.get("image_phash", "")).strip().lower()
        if ph and train_phash:
            for tid, tph in train_phash:
                if len(ph) == len(tph):
                    try:
                        dist = eval_metrics.phash_hamming_distance(ph, tph)
                        if dist <= phash_max_hamming:
                            reasons.append(f"image_phash:{tid}(d={dist})")
                            break
                    except Exception:
                        pass
        if reasons:
            collisions.append({"id": rid, "reasons": reasons})

    return {
        "checked": True,
        "train_count": len(train_refs),
        "test_count": len(test_refs),
        "leakage_free": len(collisions) == 0,
        "collision_count": len(collisions),
        "collisions": collisions[:50],
    }


def _compute_pair_metrics(
    ref_text: str,
    pred_text: str,
    ref_arabic: str = "",
    pred_arabic: str = "",
    ref_entities: Optional[Dict[str, Any]] = None,
    latinized_from_ref_arabic: str = "",
) -> Dict[str, Any]:
    res = eval_metrics.compute_pair_metrics(ref_text, pred_text, resolve_guesses=False)
    rel = res["relaxed"]
    st = res["strict"]
    ref_line_cnt, pred_line_cnt, line_cov_pct, missing_lines, acc_line_pct = _compute_line_coverage(ref_text, pred_text)
    num_f1 = _compute_numeric_f1_pct(ref_text, pred_text)
    word_ins = int(rel["word_ops"]["insertions"])
    word_ref_len = max(1, int(rel["word_ops"]["ref_len"]))
    entity_metrics = eval_metrics.compute_entity_category_metrics(ref_text, pred_text, ref_entities=ref_entities)
    two_stage = eval_metrics.compute_two_stage_metrics(
        ref_text,
        pred_text,
        ref_arabic=ref_arabic or None,
        pred_arabic=pred_arabic or None,
        latinized_from_ref_arabic=latinized_from_ref_arabic or None,
    )
    return {
        "relaxed_char_errors": rel["char_ops"]["distance"],
        "relaxed_char_ref_len": rel["char_ops"]["ref_len"],
        "relaxed_cer_pct": rel["cer_pct"],
        "relaxed_word_errors": rel["word_ops"]["distance"],
        "relaxed_word_ref_len": rel["word_ops"]["ref_len"],
        "relaxed_wer_pct": rel["wer_pct"],
        "strict_char_errors": st["char_ops"]["distance"],
        "strict_char_ref_len": st["char_ops"]["ref_len"],
        "strict_cer_pct": st["cer_pct"],
        "strict_word_errors": st["word_ops"]["distance"],
        "strict_word_ref_len": st["word_ops"]["ref_len"],
        "strict_wer_pct": st["wer_pct"],
        "line_coverage_pct": line_cov_pct,
        "aligned_accurate_line_ratio_pct": acc_line_pct,
        "ref_lines_count": ref_line_cnt,
        "pred_lines_count": pred_line_cnt,
        "missing_lines_count": missing_lines,
        "latin_numeric_f1_pct": num_f1,
        "insertion_rate_pct": round(100.0 * word_ins / word_ref_len, 2),
        "char_sdi": {
            "S": rel["char_ops"]["substitutions"],
            "D": rel["char_ops"]["deletions"],
            "I": rel["char_ops"]["insertions"],
        },
        "word_sdi": {
            "S": rel["word_ops"]["substitutions"],
            "D": rel["word_ops"]["deletions"],
            "I": word_ins,
        },
        "uncertainty": res.get("uncertainty", {}),
        "entity_metrics": entity_metrics,
        "two_stage": two_stage,
    }


def evaluate_stratified(
    refs: List[Dict[str, Any]],
    preds: List[Dict[str, Any]],
    db_path: Optional[Path] = None,
    real_document: bool = True,
    require_verified: bool = True,
    train_refs: Optional[List[Dict[str, Any]]] = None,
    run_metadata: Optional[Dict[str, Any]] = None,
) -> Dict[str, Any]:
    verified_count = sum(1 for r in refs if r.get("verified_by_expert") is True)
    unverified_count = len(refs) - verified_count
    if require_verified and unverified_count > 0:
        raise ValueError(
            f"Altın standart değerlendirmesi reddedildi: {unverified_count}/{len(refs)} referans kaydı "
            "uzman onaylı değil (verified_by_expert != true). Taslak deneme için --allow-unverified kullanın."
        )
    gold_status = "GOLD_EXPERT_VERIFIED" if (len(refs) > 0 and unverified_count == 0) else "DRAFT_UNVERIFIED"

    # Fail-closed unique ID validation for refs and preds
    seen_ref_ids = set()
    dup_ref_ids = []
    for r in refs:
        rid = str(r.get("id", "")).strip()
        if not rid:
            raise ValueError("Referans kaydında boş 'id' alanı kabul edilmez.")
        if rid in seen_ref_ids:
            dup_ref_ids.append(rid)
        seen_ref_ids.add(rid)
    if dup_ref_ids:
        raise ValueError(f"Referanslarda tekrarlı id tespit edildi (fail-closed): {dup_ref_ids[:10]}")

    pred_by_id: Dict[str, Dict[str, Any]] = {}
    dup_pred_ids = []
    for p in preds:
        pid = str(p.get("id", "")).strip()
        if not pid:
            raise ValueError("Tahmin kaydında boş 'id' alanı kabul edilmez.")
        if pid in pred_by_id:
            dup_pred_ids.append(pid)
        pred_by_id[pid] = p
    if dup_pred_ids:
        raise ValueError(f"Tahminlerde tekrarlı id tespit edildi (fail-closed): {dup_pred_ids[:10]}")

    by_script: Dict[str, List[Dict[str, Any]]] = defaultdict(list)
    missing_ids: List[str] = []
    all_items: List[Dict[str, Any]] = []
    calibration_records: List[Dict[str, Any]] = []

    for rec in refs:
        rid = str(rec.get("id", ""))
        script = normalize_script_name(str(rec.get("hat_turu") or rec.get("script") or "genel"))
        ref_txt = _extract_ref_text(rec)
        ref_arabic = str(rec.get("reference_arabic") or "").strip()
        ref_entities = rec.get("entities") if isinstance(rec.get("entities"), dict) else None
        if rid not in pred_by_id:
            missing_ids.append(rid)
            pred_txt = ""
            pred_arabic = ""
            lat_from_ref_ar = ""
            word_confs: List[Dict[str, Any]] = []
        else:
            pred_rec = pred_by_id[rid]
            pred_txt = _extract_pred_text(pred_rec)
            pred_arabic = str(pred_rec.get("prediction_arabic") or pred_rec.get("arabic_prediction") or "").strip()
            lat_from_ref_ar = str(pred_rec.get("latinized_from_ref_arabic") or "").strip()
            word_confs = pred_rec.get("word_confidences") if isinstance(pred_rec.get("word_confidences"), list) else []

        if word_confs:
            import difflib

            ref_norm_words = eval_metrics.normalize_relaxed(ref_txt).split()
            hyp_norm_words: List[str] = []
            hyp_conf_vals: List[float] = []
            for wc in word_confs:
                if not isinstance(wc, dict) or wc.get("confidence") is None:
                    continue
                w_raw = str(wc.get("word") if wc.get("word") is not None else wc.get("text") or "")
                w_norm = eval_metrics.normalize_relaxed(w_raw).strip()
                if not w_norm:
                    continue
                try:
                    c_val = float(wc["confidence"])
                except (TypeError, ValueError):
                    continue
                hyp_norm_words.append(w_norm)
                hyp_conf_vals.append(c_val)
            if hyp_norm_words:
                sm = difflib.SequenceMatcher(a=hyp_norm_words, b=ref_norm_words)
                matched_idx = set()
                for tag, i1, i2, j1, j2 in sm.get_opcodes():
                    if tag == "equal":
                        for k in range(i1, i2):
                            matched_idx.add(k)
                for idx_h, c_val in enumerate(hyp_conf_vals):
                    calibration_records.append({"confidence": c_val, "correct": idx_h in matched_idx})

        m = _compute_pair_metrics(
            ref_txt,
            pred_txt,
            ref_arabic=ref_arabic,
            pred_arabic=pred_arabic,
            ref_entities=ref_entities,
            latinized_from_ref_arabic=lat_from_ref_ar,
        )
        entry = {"id": rid, "hat_turu": script, "missing": rid in missing_ids, **m}
        by_script[script].append(entry)
        all_items.append(entry)

    def _agg(items: List[Dict[str, Any]]) -> Dict[str, Any]:
        if not items:
            return {"count": 0, "micro_relaxed_cer_pct": 0.0, "micro_relaxed_wer_pct": 0.0}
        rc_err = sum(x["relaxed_char_errors"] for x in items)
        rc_len = max(1, sum(x["relaxed_char_ref_len"] for x in items))
        rw_err = sum(x["relaxed_word_errors"] for x in items)
        rw_len = max(1, sum(x["relaxed_word_ref_len"] for x in items))
        sc_err = sum(x["strict_char_errors"] for x in items)
        sc_len = max(1, sum(x["strict_char_ref_len"] for x in items))
        sw_err = sum(x["strict_word_errors"] for x in items)
        sw_len = max(1, sum(x["strict_word_ref_len"] for x in items))
        w_ins_total = sum(x["word_sdi"]["I"] for x in items)
        tot_ref_lines = sum(x["ref_lines_count"] for x in items)
        tot_miss_lines = sum(x["missing_lines_count"] for x in items)
        tot_cov_lines = max(0, tot_ref_lines - tot_miss_lines)
        acc_vals = [x["aligned_accurate_line_ratio_pct"] for x in items]
        num_vals = [x["latin_numeric_f1_pct"] for x in items if x["latin_numeric_f1_pct"] is not None]

        entity_summary: Dict[str, Dict[str, Any]] = {}
        for cat in ("dates", "numbers", "proper_names"):
            cat_entries = [(x.get("entity_metrics") or {}).get(cat, {}) for x in items]
            rc = sum(e.get("ref_count", 0) for e in cat_entries)
            mt = sum(e.get("matched", 0) for e in cat_entries)
            has_unlabeled_hyp = any(e.get("ref_count", 0) > 0 and e.get("hyp_count") is None for e in cat_entries)
            hc_vals = [e.get("hyp_count") for e in cat_entries if e.get("hyp_count") is not None]
            hc_sum = sum(hc_vals) if (not has_unlabeled_hyp and hc_vals) else None
            if rc > 0:
                rec_v = round(100.0 * mt / rc, 2)
                if has_unlabeled_hyp or hc_sum is None:
                    entity_summary[cat] = {
                        "ref_count": rc,
                        "hyp_count": None,
                        "matched": mt,
                        "precision_pct": None,
                        "recall_pct": rec_v,
                        "f1_pct": None,
                        "error_rate_pct": None,
                        "metric_limitation": (
                            "Tahmin varlıkları ayrı etiketlenmediği için yalnızca referans yakalama oranı (recall) "
                            "ölçülebilir; precision/F1 hesaplanmaz."
                        ),
                    }
                else:
                    prec = (100.0 * mt / hc_sum) if hc_sum > 0 else 0.0
                    f1 = round((2.0 * prec * rec_v / (prec + rec_v)) if (prec + rec_v) > 0 else 0.0, 2)
                    entity_summary[cat] = {
                        "ref_count": rc,
                        "hyp_count": hc_sum,
                        "matched": mt,
                        "precision_pct": round(prec, 2),
                        "recall_pct": rec_v,
                        "f1_pct": f1,
                        "error_rate_pct": round(100.0 - f1, 2),
                    }
            else:
                entity_summary[cat] = {
                    "ref_count": 0,
                    "hyp_count": hc_sum,
                    "matched": 0,
                    "precision_pct": None,
                    "recall_pct": None,
                    "f1_pct": None,
                    "error_rate_pct": None,
                }

        abstained_total = 0
        ref_cov_vals: List[float] = []
        hyp_ans_vals: List[float] = []
        for x in items:
            u = x.get("uncertainty") or {}
            abstained_total += int(u.get("unreadable_count", 0)) + int(u.get("uncertain_count", 0))
            if u.get("reference_word_coverage_pct") is not None:
                ref_cov_vals.append(float(u["reference_word_coverage_pct"]))
            if u.get("hypothesis_answered_ratio_pct") is not None:
                hyp_ans_vals.append(float(u["hypothesis_answered_ratio_pct"]))

        ts_items = [x.get("two_stage") or {} for x in items if (x.get("two_stage") or {}).get("two_stage_available")]
        lat_stage_items = [
            (x.get("two_stage") or {}).get("latinization_stage") or {}
            for x in items
            if ((x.get("two_stage") or {}).get("latinization_stage") or {}).get("available")
        ]
        two_stage_summary = {
            "count_with_arabic": len(ts_items),
            "macro_arabic_relaxed_cer_pct": (
                round(sum(t["arabic_relaxed_cer_pct"] for t in ts_items) / len(ts_items), 2) if ts_items else None
            ),
            "macro_latin_relaxed_cer_pct": (
                round(sum(t["latin_relaxed_cer_pct"] for t in ts_items) / len(ts_items), 2) if ts_items else None
            ),
            "count_with_latinization_stage": len(lat_stage_items),
            "latinization_stage_cer_relaxed_pct": (
                round(
                    sum(t["latinization_stage_relaxed_cer_pct"] for t in lat_stage_items) / len(lat_stage_items),
                    2,
                )
                if lat_stage_items
                else None
            ),
            "stage_comparison_note": (
                "Arap harfli ve Latin CER/WER farklı alfabe uzunluklarına sahip olduğundan "
                "aritmetik farkları hata kaynağı olarak kullanılmaz."
            ),
        }

        return {
            "count": len(items),
            "micro_relaxed_cer_pct": round(100.0 * rc_err / rc_len, 2),
            "micro_relaxed_wer_pct": round(100.0 * rw_err / rw_len, 2),
            "macro_relaxed_cer_pct": round(sum(x["relaxed_cer_pct"] for x in items) / len(items), 2),
            "macro_relaxed_wer_pct": round(sum(x["relaxed_wer_pct"] for x in items) / len(items), 2),
            "micro_strict_cer_pct": round(100.0 * sc_err / sc_len, 2),
            "micro_strict_wer_pct": round(100.0 * sw_err / sw_len, 2),
            "line_coverage_pct": round(100.0 * tot_cov_lines / max(1, tot_ref_lines), 2),
            "aligned_accurate_line_ratio_pct": round(sum(acc_vals) / len(acc_vals), 2) if acc_vals else 0.0,
            "missing_lines_count": tot_miss_lines,
            "latin_numeric_f1_pct": round(sum(num_vals) / len(num_vals), 2) if num_vals else None,
            "insertion_rate_pct": round(100.0 * w_ins_total / rw_len, 2),
            "entity_metrics_summary": entity_summary,
            "abstention_summary": {
                "total_abstained_words": abstained_total,
                "avg_reference_word_coverage_pct": (
                    round(sum(ref_cov_vals) / len(ref_cov_vals), 2) if ref_cov_vals else None
                ),
                "avg_hypothesis_answered_ratio_pct": (
                    round(sum(hyp_ans_vals) / len(hyp_ans_vals), 2) if hyp_ans_vals else None
                ),
            },
            "two_stage_summary": two_stage_summary,
            "char_sdi_total": {
                "S": sum(x["char_sdi"]["S"] for x in items),
                "D": sum(x["char_sdi"]["D"] for x in items),
                "I": sum(x["char_sdi"]["I"] for x in items),
            },
            "word_sdi_total": {
                "S": sum(x["word_sdi"]["S"] for x in items),
                "D": sum(x["word_sdi"]["D"] for x in items),
                "I": w_ins_total,
            },
        }

    overall = _agg(all_items)
    script_summary = {s: _agg(by_script[s]) for s in sorted(by_script.keys())}
    kb_overlap = check_kb_leakage(refs, db_path)
    split_leakage = check_split_leakage(refs, train_refs)
    confidence_calibration = (
        eval_metrics.compute_confidence_calibration(calibration_records)
        if calibration_records
        else {"checked": False, "count": 0, "reason": "no_word_confidences", "bins": [], "recommended_threshold": None}
    )
    leaderboard_ready = bool(
        gold_status == "GOLD_EXPERT_VERIFIED"
        and split_leakage.get("checked")
        and split_leakage.get("leakage_free") is True
    )

    meta = dict(run_metadata or {})
    if meta.get("total_seconds") is not None and len(refs) > 0:
        meta["sec_per_doc"] = round(float(meta["total_seconds"]) / len(refs), 3)

    return {
        "benchmark": "OttoArch-Gold",
        "benchmark_schema_version": "3.0.0",
        "eval_engine_version": getattr(eval_metrics, "EVAL_ENGINE_VERSION", "unknown"),
        "real_document_cer_wer_measured": bool(real_document),
        "verification_audit": {
            "expert_verified_only": unverified_count == 0 and len(refs) > 0,
            "verified_count": verified_count,
            "unverified_count": unverified_count,
            "gold_status": gold_status,
        },
        "run_metadata": meta,
        "total_references": len(refs),
        "missing_predictions": len(missing_ids),
        "missing_ids": missing_ids,
        "coverage_pct": round(100.0 * (len(refs) - len(missing_ids)) / max(1, len(refs)), 2),
        "overall": overall,
        "by_script": script_summary,
        "confidence_calibration": confidence_calibration,
        "kb_lexical_overlap_check": kb_overlap,
        "split_leakage_check": split_leakage,
        "leaderboard_ready": leaderboard_ready,
        "leaderboard_export": {
            "leaderboard_ready": leaderboard_ready,
            "gold_status": gold_status,
            "overall_cer_relaxed": overall["micro_relaxed_cer_pct"],
            "overall_wer_relaxed": overall["micro_relaxed_wer_pct"],
            "overall_cer_strict": overall["micro_strict_cer_pct"],
            "overall_wer_strict": overall["micro_strict_wer_pct"],
            "line_coverage_pct": overall["line_coverage_pct"],
            "aligned_accurate_line_ratio_pct": overall["aligned_accurate_line_ratio_pct"],
            "latin_numeric_f1_pct": overall["latin_numeric_f1_pct"],
            "insertion_rate_pct": overall["insertion_rate_pct"],
            "scripts_cer_relaxed": {k: v["micro_relaxed_cer_pct"] for k, v in script_summary.items()},
        },
    }


def main() -> int:
    parser = argparse.ArgumentParser(description="OttoArch-Gold sızıntısız çok hatlı benchmark değerlendirici (v2.7.2)")
    parser.add_argument("--refs", type=Path, help="Referans JSON/JSONL dosyası")
    parser.add_argument("--preds", type=Path, help="Tahmin JSON/JSONL dosyası")
    parser.add_argument("--fixture", type=Path, help="Hem ref hem prediction içeren tek JSON/JSONL fixture")
    parser.add_argument("--train-refs", type=Path, help="Belge/defter/pHash bölünme sızıntı kontrolü için eğitim JSONL")
    parser.add_argument("--db", type=Path, default=ROOT_DIR / "osmanlica_public_kb.db", help="Sızıntı kontrolü için SQLite DB")
    parser.add_argument("--out", type=Path, help="Çıktı JSON rapor yolu")
    parser.add_argument("--synthetic", action="store_true", help="Sentetik fixture ise real_document_cer_wer_measured=false işaretler")
    parser.add_argument("--allow-unverified", action="store_true", help="Uzman onayı olmayan taslak referanslarla çalışmaya izin ver (DRAFT_UNVERIFIED)")
    parser.add_argument("--system-name", default="", help="Sistem adı (ör. osmanlica-uzmani+azra)")
    parser.add_argument("--model-name", default="", help="Model adı (ör. gpt-5, gemini-2.5-pro, azra-1-mini)")
    parser.add_argument("--version", default="", help="Sistem sürümü (ör. 2.7.2)")
    parser.add_argument("--preprocessing", default="", help="Ön-işleme profili (ör. original, clahe, sauvola, polygon)")
    parser.add_argument("--total-seconds", type=float, default=None, help="Toplam koşu süresi (saniye)")
    args = parser.parse_args()

    if args.fixture:
        items = load_records(args.fixture)
        refs = items
        preds = items
    elif args.refs and args.preds:
        refs = load_records(args.refs)
        preds = load_records(args.preds)
    else:
        parser.error("--fixture veya (--refs ve --preds) birlikte verilmelidir.")

    train_refs = load_records(args.train_refs) if (args.train_refs and args.train_refs.is_file()) else None
    run_meta = {
        "system_name": args.system_name,
        "model_name": args.model_name,
        "version": args.version,
        "preprocessing": args.preprocessing,
        "total_seconds": args.total_seconds,
    }
    run_meta = {k: v for k, v in run_meta.items() if v not in ("", None)}

    try:
        report = evaluate_stratified(
            refs=refs,
            preds=preds,
            db_path=args.db if args.db and args.db.is_file() else None,
            real_document=not args.synthetic,
            require_verified=not args.allow_unverified,
            train_refs=train_refs,
            run_metadata=run_meta,
        )
    except ValueError as exc:
        print(f"HATA: {exc}", file=sys.stderr)
        return 2

    rendered = json.dumps(report, ensure_ascii=False, indent=2)
    if args.out:
        args.out.parent.mkdir(parents=True, exist_ok=True)
        args.out.write_text(rendered, encoding="utf-8")
    print(rendered)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
