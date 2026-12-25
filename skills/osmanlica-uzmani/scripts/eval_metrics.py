#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Osmanlıca Uzmanı v2.3.0.1 — Ortak CER/WER Değerlendirme, Satır Hizalama ve Altın Şema Motoru (eval_metrics.py)

Özellikler:
- Strict ve Relaxed normalizasyon (Türkçe I->ı, İ->i; ayın/hemze boş string'e indirgenir).
- Karakter ve kelime düzeyinde Substitution / Deletion / Insertion (S/D/I) ayrımı.
- Micro-average ve Macro-average (ortalama, medyan, standart sapma) birlikte raporlanır.
- Belirsizlik belirteçleri ([okunamadı], [?], [tahmin: ...]) asla sessizce silinmez;
  hem reference_word_coverage_pct (referans kelimelerinin cevaplanma oranı) hem de
  hypothesis_answered_ratio_pct (üretilen metnin belirsizlik içermeme oranı) ayrı raporlanır.
- Bantlı (banded) DP satır hizalama (1:1, 1:2, 2:1, 1:0, 0:1) — 200 satıra kadar ölçeklenebilir;
  hizalama kapsamı ile anlamlı doğru okuma oranı ayrı tutulur.
- Resmî uzman referans doğrulaması: görsel varlığı, PIL açılabilirlik, gerçek SHA-256 ve
  gerçek perceptual dHash yeniden hesaplama doğrulaması.
"""

from __future__ import annotations

import argparse
import difflib
import hashlib
import json
import re
import statistics
import unicodedata
from collections import defaultdict
from pathlib import Path
from typing import Any, Dict, List, Optional, Sequence, Tuple

EVAL_ENGINE_VERSION = "2.3.0.1"

# --- Belirsizlik Belirteçleri (küçük harf: turkish_lower I->ı dönüşümünden etkilenmez) ---
UNREADABLE_PLACEHOLDER = "⟪unreadable⟫"
UNCERTAIN_PLACEHOLDER = "⟪uncertain⟫"
_PLACEHOLDERS = {UNREADABLE_PLACEHOLDER, UNCERTAIN_PLACEHOLDER}

_RE_UNREADABLE = re.compile(r"\[\s*okunamad[ıi]\s*\]", flags=re.IGNORECASE)
_RE_UNCERTAIN = re.compile(r"\[\s*\?\s*\]")
_RE_GUESS = re.compile(r"\[\s*tahmin\s*:\s*([^\]]+)\]", flags=re.IGNORECASE)

# --- Diyakritik ve Ayın/Hemze Tabloları ---
_DIACRITIC_MAP = str.maketrans(
    {
        "â": "a",
        "î": "i",
        "û": "u",
        "ô": "o",
        "ê": "e",
        "é": "e",
        "ḳ": "k",
        "ḥ": "h",
        "ḫ": "h",
        "ẕ": "z",
        "ż": "z",
        "ẓ": "z",
        "ṣ": "s",
        "ṭ": "t",
        "ġ": "g",
        "ñ": "n",
        "ā": "a",
        "ī": "i",
        "ū": "u",
        "ḍ": "d",
        "ṯ": "s",
    }
)

_RE_AYN_HAMZA = re.compile(r"[‘’'`ʻʾʿ]")
_RE_PUNCT = re.compile(r'[“”".,;:!?()\[\]{}—–\-_/\\|]+')

_VALID_SCRIPTS = {
    "Matbu",
    "Rik'a",
    "Rika",
    "Nesih",
    "Divanî",
    "Divani",
    "Ta'lîk",
    "Talik",
    "Siyâkat",
    "Siyakat",
    "Sülüs",
    "Celî Divânî",
    "Karma",
    "genel",
}

_FORBIDDEN_MODEL_SOURCES = (
    "model",
    "gemini",
    "gpt",
    "openai",
    "claude",
    "anthropic",
    "llm",
    "ai_generated",
    "machine",
    "auto_ocr",
)


def turkish_lower(text: str) -> str:
    """Türkçe I->ı ve İ->i uyumlu küçük harfe dönüştürme."""
    s = unicodedata.normalize("NFC", text or "")
    s = s.replace("I", "ı").replace("İ", "i")
    return s.lower()


def _protect_markers(text: str, resolve_guesses: bool = False) -> str:
    """[okunamadı] ve [?] belirteçlerini silmeden benzersiz token'a çevirir."""
    s = unicodedata.normalize("NFC", text or "")
    s = _RE_UNREADABLE.sub(f" {UNREADABLE_PLACEHOLDER} ", s)
    s = _RE_UNCERTAIN.sub(f" {UNCERTAIN_PLACEHOLDER} ", s)
    if resolve_guesses:
        s = _RE_GUESS.sub(lambda m: f" {m.group(1).strip()} ", s)
    return s


def normalize_strict(text: str, resolve_guesses: bool = False) -> str:
    """Akademik diyakritikleri, büyük/küçük harfi ve ayın/hemzeyi koruyan sıkı normalizasyon."""
    s = _protect_markers(text, resolve_guesses=resolve_guesses)
    return re.sub(r"\s+", " ", s).strip()


def normalize_relaxed(text: str, resolve_guesses: bool = False) -> str:
    """
    Gevşek normalizasyon:
    - Türkçe I->ı, İ->i
    - Diyakritik sadeleştirme
    - Ayın/hemze -> "" (kelime bölünmez: şer‘iyye -> şeriyye)
    - Noktalama ve tire -> boşluk
    - [okunamadı] ve [?] yer tutucuları KORUNUR (asla sessizce silinmez).
    """
    s = _protect_markers(text, resolve_guesses=resolve_guesses)
    s = turkish_lower(s)
    s = s.translate(_DIACRITIC_MAP)
    s = _RE_AYN_HAMZA.sub("", s)
    s = _RE_PUNCT.sub(" ", s)
    return re.sub(r"\s+", " ", s).strip()


def _edit_ops_with_alignment(
    ref_seq: Sequence[Any], hyp_seq: Sequence[Any]
) -> Tuple[Dict[str, int], List[Tuple[str, Optional[Any], Optional[Any]]]]:
    """Levenshtein DP + geri izleme: S/D/I sayıları ve hizalanmış işlem listesi döndürür."""
    n = len(ref_seq)
    m = len(hyp_seq)
    dp = [[0] * (m + 1) for _ in range(n + 1)]
    for i in range(1, n + 1):
        dp[i][0] = i
    for j in range(1, m + 1):
        dp[0][j] = j

    for i in range(1, n + 1):
        ri = ref_seq[i - 1]
        row_i = dp[i]
        row_prev = dp[i - 1]
        for j in range(1, m + 1):
            cost = 0 if ri == hyp_seq[j - 1] else 1
            best = row_prev[j - 1] + cost
            del_c = row_prev[j] + 1
            if del_c < best:
                best = del_c
            ins_c = row_i[j - 1] + 1
            if ins_c < best:
                best = ins_c
            row_i[j] = best

    i, j = n, m
    subs = dels = ins = 0
    ops_trace: List[Tuple[str, Optional[Any], Optional[Any]]] = []
    while i > 0 or j > 0:
        cur = dp[i][j]
        if i > 0 and j > 0:
            cost = 0 if ref_seq[i - 1] == hyp_seq[j - 1] else 1
            if cur == dp[i - 1][j - 1] + cost:
                if cost == 1:
                    subs += 1
                    ops_trace.append(("SUB", ref_seq[i - 1], hyp_seq[j - 1]))
                else:
                    ops_trace.append(("EQ", ref_seq[i - 1], hyp_seq[j - 1]))
                i -= 1
                j -= 1
                continue
        if i > 0 and cur == dp[i - 1][j] + 1:
            dels += 1
            ops_trace.append(("DEL", ref_seq[i - 1], None))
            i -= 1
            continue
        ins += 1
        ops_trace.append(("INS", None, hyp_seq[j - 1]))
        j -= 1

    ops_trace.reverse()
    summary = {
        "distance": dp[n][m],
        "substitutions": subs,
        "deletions": dels,
        "insertions": ins,
        "ref_len": n,
        "hyp_len": m,
    }
    return summary, ops_trace


def edit_ops(ref_seq: Sequence[Any], hyp_seq: Sequence[Any]) -> Dict[str, int]:
    """Levenshtein dinamik programlama + geri izleme ile tam S/D/I ayrımı döndürür."""
    summary, _ = _edit_ops_with_alignment(ref_seq, hyp_seq)
    return summary


def _fast_char_distance(a: str, b: str) -> int:
    """Satır hizalama maliyeti için tek-satır bellekli hızlı Levenshtein uzaklığı."""
    if a == b:
        return 0
    if len(a) < len(b):
        a, b = b, a
    if not b:
        return len(a)
    prev = list(range(len(b) + 1))
    for i, ca in enumerate(a, 1):
        curr = [i]
        for j, cb in enumerate(b, 1):
            cost = 0 if ca == cb else 1
            v = prev[j - 1] + cost
            if prev[j] + 1 < v:
                v = prev[j] + 1
            if curr[j - 1] + 1 < v:
                v = curr[j - 1] + 1
            curr.append(v)
        prev = curr
    return prev[-1]


def _is_uncertainty_token(tok: Optional[str]) -> bool:
    if not tok:
        return True
    low = tok.lower()
    return (
        UNREADABLE_PLACEHOLDER.lower() in low
        or UNCERTAIN_PLACEHOLDER.lower() in low
    )


def extract_uncertainty_stats(
    hyp_text: str,
    ref_words: Optional[Sequence[str]] = None,
    word_alignment: Optional[Sequence[Tuple[str, Optional[str], Optional[str]]]] = None,
) -> Dict[str, Any]:
    """
    Belirsizlik belirteçlerini sayar ve iki ayrı kapsam metriği hesaplar:
    - reference_word_coverage_pct: Referanstaki kelimelerin kaçının silinmeden ve
      [okunamadı]/[?] belirteciyle eşleşmeden cevaplandığı (Levenshtein kelime hizalaması).
    - hypothesis_answered_ratio_pct: Modelin ürettiği kelimelerin kaçının belirsizlik içermediği.
    - answered_word_coverage_pct: Geriye uyumluluk alanı (hypothesis_answered_ratio_pct ile aynı).
    """
    raw = unicodedata.normalize("NFC", hyp_text or "")
    unreadable_n = len(_RE_UNREADABLE.findall(raw))
    uncertain_n = len(_RE_UNCERTAIN.findall(raw))
    guess_n = len(_RE_GUESS.findall(raw))

    marked = _RE_UNREADABLE.sub(f" {UNREADABLE_PLACEHOLDER} ", raw)
    marked = _RE_UNCERTAIN.sub(f" {UNCERTAIN_PLACEHOLDER} ", marked)
    marked = _RE_GUESS.sub(lambda m: f" {m.group(1).strip()} ", marked)
    tokens = [t for t in re.split(r"\s+", marked.strip()) if t]
    total_tokens = len(tokens)
    unanswered_hyp = sum(1 for t in tokens if _is_uncertainty_token(t))
    answered_hyp = max(0, total_tokens - unanswered_hyp)
    hyp_ratio = (answered_hyp / total_tokens * 100.0) if total_tokens > 0 else 0.0

    # Referans kelime kapsamı (Levenshtein kelime hizalaması üzerinden)
    ref_total = len(ref_words) if ref_words is not None else 0
    answered_ref = 0
    if word_alignment is not None and ref_total > 0:
        for op, _rw, hw in word_alignment:
            if op in ("EQ", "SUB") and not _is_uncertainty_token(hw):
                answered_ref += 1
        ref_cov = (answered_ref / ref_total) * 100.0
    else:
        ref_cov = 0.0

    return {
        "unreadable_count": unreadable_n,
        "uncertain_count": uncertain_n,
        "guess_count": guess_n,
        "total_ref_words": ref_total,
        "answered_ref_words": answered_ref,
        "reference_word_coverage_pct": round(ref_cov, 2),
        "total_hyp_tokens": total_tokens,
        "answered_hyp_tokens": answered_hyp,
        "hypothesis_answered_ratio_pct": round(hyp_ratio, 2),
        # Geriye uyumluluk (semantik: hypothesis_answered_ratio_pct)
        "answered_word_coverage_pct": round(hyp_ratio, 2),
    }


def compute_pair_metrics(ref_text: str, hyp_text: str, resolve_guesses: bool = False) -> Dict[str, Any]:
    """Tek bir referans-tahmin çifti için strict ve relaxed CER/WER + S/D/I + çift kapsam metrikleri."""
    if not (ref_text or "").strip():
        raise ValueError("Boş referans metni değerlendirilemez.")

    out: Dict[str, Any] = {}
    relaxed_ref_words: List[str] = []
    relaxed_word_trace: List[Tuple[str, Optional[str], Optional[str]]] = []

    for mode, norm_fn in (("strict", normalize_strict), ("relaxed", normalize_relaxed)):
        ref_n = norm_fn(ref_text, resolve_guesses=False)
        hyp_n = norm_fn(hyp_text, resolve_guesses=resolve_guesses)
        if not ref_n:
            raise ValueError(f"Normalizasyon sonrası boş referans ({mode}).")

        c_ops = edit_ops(ref_n, hyp_n)
        ref_w = ref_n.split()
        hyp_w = hyp_n.split()
        if not ref_w:
            raise ValueError(f"Normalizasyon sonrası boş referans kelimesi ({mode}).")
        w_ops, w_trace = _edit_ops_with_alignment(ref_w, hyp_w)
        if mode == "relaxed":
            relaxed_ref_words = ref_w
            relaxed_word_trace = w_trace

        cer = c_ops["distance"] / c_ops["ref_len"]
        wer = w_ops["distance"] / w_ops["ref_len"]
        out[mode] = {
            "cer": round(cer, 6),
            "cer_pct": round(cer * 100.0, 2),
            "wer": round(wer, 6),
            "wer_pct": round(wer * 100.0, 2),
            "char_ops": c_ops,
            "word_ops": w_ops,
            "insertion_word_rate_pct": round((w_ops["insertions"] / w_ops["ref_len"]) * 100.0, 2),
        }

    uncertainty = extract_uncertainty_stats(
        hyp_text,
        ref_words=relaxed_ref_words,
        word_alignment=relaxed_word_trace,
    )
    out["uncertainty"] = uncertainty

    rel = out["relaxed"]
    out["cer"] = round(rel["cer"], 4)
    out["cer_pct"] = rel["cer_pct"]
    out["wer"] = round(rel["wer"], 4)
    out["wer_pct"] = rel["wer_pct"]
    out["char_distance"] = rel["char_ops"]["distance"]
    out["ref_chars"] = rel["char_ops"]["ref_len"]
    out["word_distance"] = rel["word_ops"]["distance"]
    out["ref_words"] = rel["word_ops"]["ref_len"]
    out["reference_word_coverage_pct"] = uncertainty["reference_word_coverage_pct"]
    out["hypothesis_answered_ratio_pct"] = uncertainty["hypothesis_answered_ratio_pct"]
    return out


def align_lines(
    ref_lines: Sequence[str],
    hyp_lines: Sequence[str],
    mode: str = "relaxed",
    split_merge_penalty: float = 0.05,
    band_width: Optional[int] = None,
    accurate_cer_threshold_pct: float = 50.0,
) -> Dict[str, Any]:
    """
    1:1, 1:2 (bölünmüş satır), 2:1 (birleşmiş satır), 1:0 (eksik) ve 0:1 (fazla)
    destekleyen bantlı (banded) DP satır hizalama.
    Hizalama kapsamı (line_coverage_pct) ile anlamlı okuma oranı (aligned_accurate_line_ratio_pct)
    ayrı raporlanır.
    """
    norm_fn = normalize_strict if mode == "strict" else normalize_relaxed
    r_clean = [norm_fn(x) for x in ref_lines if (x or "").strip()]
    h_clean = [norm_fn(x) for x in hyp_lines if (x or "").strip()]

    if not r_clean:
        raise ValueError("Referans satır listesi boş olamaz.")

    n, m = len(r_clean), len(h_clean)
    # Uzun belgelerde (ör. 100-200 satır) O(N^2) patlamasını önlemek için otomatik bant genişliği
    eff_band = band_width if band_width is not None else (max(16, abs(n - m) + 12) if max(n, m) > 30 else max(n, m) + 2)

    def _align_cost(a: str, b: str) -> float:
        if a == b:
            return 0.0
        if not a:
            return float(len(b))
        if not b:
            return float(len(a))
        # Kısa belgelerde tam karakter Levenshtein; uzun belgelerde (n > 30) C-hızında SequenceMatcher yaklaşımı
        if max(n, m) <= 30:
            return float(_fast_char_distance(a, b))
        r = difflib.SequenceMatcher(None, a, b, autojunk=False).ratio()
        return (1.0 - r) * max(len(a), len(b))

    INF = 1e18
    dp = [[INF] * (m + 1) for _ in range(n + 1)]
    back: List[List[Optional[Tuple[int, int, str]]]] = [[None] * (m + 1) for _ in range(n + 1)]
    dp[0][0] = 0.0

    for i in range(n + 1):
        j_min = max(0, i - eff_band)
        j_max = min(m, i + eff_band)
        for j in range(j_min, j_max + 1):
            base = dp[i][j]
            if base >= INF:
                continue

            if i + 1 <= n and abs((i + 1) - j) <= eff_band:
                c = base + len(r_clean[i]) + 1.0
                if c < dp[i + 1][j]:
                    dp[i + 1][j] = c
                    back[i + 1][j] = (i, j, "1:0")

            if j + 1 <= m and abs(i - (j + 1)) <= eff_band:
                c = base + len(h_clean[j]) + 1.0
                if c < dp[i][j + 1]:
                    dp[i][j + 1] = c
                    back[i][j + 1] = (i, j, "0:1")

            if i + 1 <= n and j + 1 <= m and abs((i + 1) - (j + 1)) <= eff_band:
                c = base + _align_cost(r_clean[i], h_clean[j])
                if c < dp[i + 1][j + 1]:
                    dp[i + 1][j + 1] = c
                    back[i + 1][j + 1] = (i, j, "1:1")

            if i + 1 <= n and j + 2 <= m and abs((i + 1) - (j + 2)) <= eff_band:
                merged_h = f"{h_clean[j]} {h_clean[j + 1]}".strip()
                pen = split_merge_penalty * max(1, len(r_clean[i]))
                c = base + _align_cost(r_clean[i], merged_h) + pen
                if c < dp[i + 1][j + 2]:
                    dp[i + 1][j + 2] = c
                    back[i + 1][j + 2] = (i, j, "1:2")

            if i + 2 <= n and j + 1 <= m and abs((i + 2) - (j + 1)) <= eff_band:
                merged_r = f"{r_clean[i]} {r_clean[i + 1]}".strip()
                pen = split_merge_penalty * max(1, len(merged_r))
                c = base + _align_cost(merged_r, h_clean[j]) + pen
                if c < dp[i + 2][j + 1]:
                    dp[i + 2][j + 1] = c
                    back[i + 2][j + 1] = (i, j, "2:1")

    alignments: List[Dict[str, Any]] = []
    i, j = n, m
    while i > 0 or j > 0:
        step = back[i][j]
        assert step is not None
        pi, pj, kind = step
        r_slice = r_clean[pi:i]
        h_slice = h_clean[pj:j]
        r_join = " ".join(r_slice)
        h_join = " ".join(h_slice)
        dist = _fast_char_distance(r_join, h_join)
        r_len = len(r_join)
        cer_pct = round(((dist / r_len) if r_len > 0 else 1.0) * 100.0, 2)
        alignments.append(
            {
                "type": kind,
                "ref_indices": list(range(pi, i)),
                "hyp_indices": list(range(pj, j)),
                "ref_text": r_join,
                "hyp_text": h_join,
                "char_distance": dist,
                "ref_len": r_len,
                "cer_pct": cer_pct,
                "meaningful_match": kind in ("1:1", "1:2", "2:1") and cer_pct <= accurate_cer_threshold_pct,
            }
        )
        i, j = pi, pj

    alignments.reverse()
    counts = defaultdict(int)
    matched_ref_lines = 0
    accurate_ref_lines = 0
    for al in alignments:
        counts[al["type"]] += 1
        if al["type"] in ("1:1", "1:2", "2:1"):
            matched_ref_lines += len(al["ref_indices"])
            if al["meaningful_match"]:
                accurate_ref_lines += len(al["ref_indices"])

    return {
        "ref_line_count": n,
        "hyp_line_count": m,
        "band_width": eff_band,
        "line_coverage_pct": round((matched_ref_lines / n) * 100.0, 2),
        "aligned_accurate_line_ratio_pct": round((accurate_ref_lines / n) * 100.0, 2),
        "alignment_counts": dict(counts),
        "alignments": alignments,
    }


def _aggregate_mode(items: List[Dict[str, Any]], mode: str) -> Dict[str, Any]:
    total_c_dist = sum(x[mode]["char_ops"]["distance"] for x in items)
    total_c_sub = sum(x[mode]["char_ops"]["substitutions"] for x in items)
    total_c_del = sum(x[mode]["char_ops"]["deletions"] for x in items)
    total_c_ins = sum(x[mode]["char_ops"]["insertions"] for x in items)
    total_c_ref = sum(x[mode]["char_ops"]["ref_len"] for x in items)

    total_w_dist = sum(x[mode]["word_ops"]["distance"] for x in items)
    total_w_sub = sum(x[mode]["word_ops"]["substitutions"] for x in items)
    total_w_del = sum(x[mode]["word_ops"]["deletions"] for x in items)
    total_w_ins = sum(x[mode]["word_ops"]["insertions"] for x in items)
    total_w_ref = sum(x[mode]["word_ops"]["ref_len"] for x in items)

    cers = [x[mode]["cer"] for x in items]
    wers = [x[mode]["wer"] for x in items]

    micro_cer = total_c_dist / max(1, total_c_ref)
    micro_wer = total_w_dist / max(1, total_w_ref)
    macro_cer = sum(cers) / max(1, len(cers))
    macro_wer = sum(wers) / max(1, len(wers))

    return {
        "micro_cer_pct": round(micro_cer * 100.0, 2),
        "micro_wer_pct": round(micro_wer * 100.0, 2),
        "macro_cer_pct": round(macro_cer * 100.0, 2),
        "macro_wer_pct": round(macro_wer * 100.0, 2),
        "median_cer_pct": round(statistics.median(cers) * 100.0, 2) if cers else 0.0,
        "median_wer_pct": round(statistics.median(wers) * 100.0, 2) if wers else 0.0,
        "std_cer_pct": round(statistics.pstdev(cers) * 100.0, 2) if len(cers) > 1 else 0.0,
        "std_wer_pct": round(statistics.pstdev(wers) * 100.0, 2) if len(wers) > 1 else 0.0,
        "char_sdi": {"S": total_c_sub, "D": total_c_del, "I": total_c_ins, "ref_chars": total_c_ref},
        "word_sdi": {"S": total_w_sub, "D": total_w_del, "I": total_w_ins, "ref_words": total_w_ref},
        "insertion_word_rate_pct": round((total_w_ins / max(1, total_w_ref)) * 100.0, 2),
    }


def _read_jsonl_records(path: Path) -> Dict[str, Dict[str, Any]]:
    items: Dict[str, Dict[str, Any]] = {}
    for line_no, raw in enumerate(path.read_text(encoding="utf-8-sig").splitlines(), start=1):
        if not raw.strip():
            continue
        obj = json.loads(raw)
        if not isinstance(obj, dict):
            raise ValueError(f"Satır {line_no}: JSON nesnesi bekleniyordu.")
        key = next(
            (str(obj[f]).strip() for f in ("id", "image", "file") if obj.get(f) is not None and str(obj[f]).strip()),
            "",
        )
        if not key:
            raise ValueError(f"Satır {line_no}: Eksik kimlik (id/image/file).")
        if key in items:
            raise ValueError(f"Satır {line_no}: Tekrarlı kimlik: {key}")
        items[key] = obj
    return items


def evaluate_jsonl_corpus(
    gold_path: Path,
    pred_path: Path,
    resolve_guesses: bool = False,
    official_expert_mode: bool = False,
    base_dir: Optional[Path] = None,
) -> Dict[str, Any]:
    """
    Altın referans JSONL ile tahmin JSONL dosyalarını ölçer.
    official_expert_mode=True ise her altın kayıt gerçek görsel + SHA-256 + dHash + uzman onayı
    ile zorunlu olarak doğrulanır.
    """
    gold = _read_jsonl_records(gold_path)
    pred = _read_jsonl_records(pred_path)

    if not gold:
        raise ValueError("Altın referans dosyası boş.")
    extra_ids = sorted(set(pred.keys()) - set(gold.keys()))
    if extra_ids:
        raise ValueError(f"Referansta bulunmayan tahmin kimlikleri: {extra_ids[:10]}")

    eff_base = base_dir if base_dir is not None else gold_path.parent
    per_doc: List[Dict[str, Any]] = []
    by_script: Dict[str, List[Dict[str, Any]]] = defaultdict(list)
    missing_ids: List[str] = []

    for doc_id, g in gold.items():
        if official_expert_mode:
            validate_gold_record(g, base_dir=eff_base, verify_files=True)
            ref_t = str(g.get("transcription") or "").strip()
            if "text" in g and str(g.get("text") or "").strip():
                if normalize_strict(str(g["text"])) != normalize_strict(ref_t):
                    raise ValueError(
                        f"Resmî uzman kaydında 'text' ve 'transcription' alanları çelişiyor: {doc_id}"
                    )
        else:
            has_text = "text" in g and str(g.get("text") or "").strip()
            has_trans = "transcription" in g and str(g.get("transcription") or "").strip()
            if has_text and has_trans and normalize_strict(str(g["text"])) != normalize_strict(str(g["transcription"])):
                raise ValueError(
                    f"Kayıtta 'text' ve 'transcription' alanları çelişiyor: {doc_id}"
                )
            ref_t = (str(g.get("transcription") or "") or str(g.get("text") or "")).strip()

        if not ref_t:
            raise ValueError(f"Boş referans metni: {doc_id}")

        if isinstance(g.get("lines"), list) and g["lines"]:
            joined_lines = normalize_strict(" ".join(str(x) for x in g["lines"]))
            if joined_lines != normalize_strict(ref_t):
                raise ValueError(f"Satır listesi ('lines') ile tam metin çelişiyor: {doc_id}")

        p = pred.get(doc_id, {})
        hyp_t = (p.get("text") or p.get("prediction") or "").strip()
        if not hyp_t:
            missing_ids.append(doc_id)

        m = compute_pair_metrics(ref_t, hyp_t, resolve_guesses=resolve_guesses)
        if isinstance(g.get("lines"), list) and g["lines"]:
            hyp_lines = p.get("lines") if isinstance(p.get("lines"), list) else hyp_t.splitlines()
            m["line_alignment"] = align_lines(g["lines"], hyp_lines)

        script = (g.get("script") or "genel").strip() or "genel"
        m["id"] = doc_id
        m["script"] = script
        m["missing"] = not bool(hyp_t)
        per_doc.append(m)
        by_script[script].append(m)

    if len(missing_ids) == len(gold):
        raise ValueError("Geçerli eşleşen tahmin yok (tüm belgeler eksik).")

    strict_agg = _aggregate_mode(per_doc, "strict")
    relaxed_agg = _aggregate_mode(per_doc, "relaxed")

    total_ref_words = sum(d["uncertainty"]["total_ref_words"] for d in per_doc)
    answered_ref_words = sum(d["uncertainty"]["answered_ref_words"] for d in per_doc)
    ref_word_cov = round((answered_ref_words / total_ref_words) * 100.0, 2) if total_ref_words > 0 else 0.0

    total_hyp_tokens = sum(d["uncertainty"]["total_hyp_tokens"] for d in per_doc)
    answered_hyp_tokens = sum(d["uncertainty"]["answered_hyp_tokens"] for d in per_doc)
    hyp_ans_ratio = round((answered_hyp_tokens / total_hyp_tokens) * 100.0, 2) if total_hyp_tokens > 0 else 0.0

    hat_bazli = {}
    for scr, ms in sorted(by_script.items()):
        s_rel = _aggregate_mode(ms, "relaxed")
        s_str = _aggregate_mode(ms, "strict")
        hat_bazli[scr] = {
            "adet": len(ms),
            "eksik_adet": sum(1 for x in ms if x["missing"]),
            "cer_pct": s_rel["micro_cer_pct"],
            "wer_pct": s_rel["micro_wer_pct"],
            "strict": s_str,
            "relaxed": s_rel,
        }

    return {
        "eval_engine_version": EVAL_ENGINE_VERSION,
        "official_expert_mode": official_expert_mode,
        "toplam": len(gold),
        "eslesen_ornek": len(gold) - len(missing_ids),
        "eksik": missing_ids,
        "belge_kapsami_pct": round(((len(gold) - len(missing_ids)) / len(gold)) * 100.0, 2),
        "reference_word_coverage_pct": ref_word_cov,
        "hypothesis_answered_ratio_pct": hyp_ans_ratio,
        # Geriye uyumluluk alanı (hypothesis_answered_ratio_pct ile aynı semantik)
        "cevaplanan_kelime_kapsami_pct": hyp_ans_ratio,
        "belirsizlik_ozeti": {
            "okunamadi": sum(d["uncertainty"]["unreadable_count"] for d in per_doc),
            "supheli": sum(d["uncertainty"]["uncertain_count"] for d in per_doc),
            "tahmin": sum(d["uncertainty"]["guess_count"] for d in per_doc),
        },
        "ortalama_cer_pct": relaxed_agg["micro_cer_pct"],
        "ortalama_wer_pct": relaxed_agg["micro_wer_pct"],
        "strict": strict_agg,
        "relaxed": relaxed_agg,
        "hat_bazli": hat_bazli,
    }


# --- Uzman Onaylı Referans Şeması ve Sızıntı Koruması ---

REQUIRED_GOLD_FIELDS = (
    "id",
    "image_path",
    "transcription",
    "script",
    "doc_type",
    "century",
    "readability",
    "source_work",
    "source_page",
    "archive_ref",
    "image_sha256",
    "image_phash",
    "verified_by_expert",
    "verification_source",
)


def compute_image_sha256(image_path: Path) -> str:
    h = hashlib.sha256()
    with image_path.open("rb") as f:
        for chunk in iter(lambda: f.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


def compute_image_dhash(image_path: Path, hash_size: int = 8) -> str:
    """64-bit fark tabanlı perceptual hash (dHash)."""
    from PIL import Image

    with Image.open(image_path) as img:
        gray = img.convert("L").resize((hash_size + 1, hash_size), Image.Resampling.LANCZOS)
        pixels = list(gray.getdata())
    bits = 0
    for row in range(hash_size):
        offset = row * (hash_size + 1)
        for col in range(hash_size):
            bits = (bits << 1) | (1 if pixels[offset + col] > pixels[offset + col + 1] else 0)
    return f"{bits:0{hash_size * hash_size // 4}x}"


def phash_hamming_distance(h1: str, h2: str) -> int:
    if not h1 or not h2 or len(h1) != len(h2):
        return 64
    return bin(int(h1, 16) ^ int(h2, 16)).count("1")


def validate_gold_record(
    record: Dict[str, Any],
    base_dir: Optional[Path] = None,
    verify_files: bool = True,
) -> None:
    """
    Resmî uzman onaylı referans kaydını doğrular.
    verify_files=True (varsayılan) iken:
      - Görsel dosyasının gerçekten var olduğunu,
      - PIL ile açılabildiğini,
      - Gerçek SHA-256 ve dHash değerlerinin kayıtla eşleştiğini
    zorunlu olarak denetler.
    """
    missing = [f for f in REQUIRED_GOLD_FIELDS if f not in record]
    if missing:
        raise ValueError(f"Eksik referans alanları: {missing}")

    if record.get("verified_by_expert") is not True:
        raise ValueError(f"Uzman onayı olmayan kayıt altın referans olamaz: {record.get('id')}")

    vsrc = turkish_lower(str(record.get("verification_source", "")))
    if not vsrc.strip() or any(bad in vsrc for bad in _FORBIDDEN_MODEL_SOURCES):
        raise ValueError(
            f"Model/otomatik tahmin kaynaklı kayıt altın referans olamaz: {record.get('verification_source')}"
        )

    if not str(record.get("source_work", "")).strip() or not str(record.get("source_page", "")).strip():
        raise ValueError(f"Kaynak eser ve sayfa bilgisi zorunludur: {record.get('id')}")

    if not str(record.get("transcription", "")).strip():
        raise ValueError(f"Boş transkripsiyon: {record.get('id')}")

    if str(record.get("script", "")) not in _VALID_SCRIPTS:
        raise ValueError(f"Geçersiz hat türü: {record.get('script')}")

    sha = str(record.get("image_sha256", "")).strip().lower()
    if not re.fullmatch(r"[0-9a-f]{64}", sha):
        raise ValueError(f"Geçersiz SHA-256: {sha}")

    ph = str(record.get("image_phash", "")).strip().lower()
    if not re.fullmatch(r"[0-9a-f]{16}", ph):
        raise ValueError(f"Geçersiz 64-bit perceptual hash: {ph}")

    if verify_files:
        raw_img = str(record.get("image_path", "")).strip()
        if not raw_img:
            raise ValueError(f"Boş image_path: {record.get('id')}")
        img_p = Path(raw_img)
        if not img_p.is_absolute() and base_dir is not None:
            img_p = base_dir / img_p
        if not img_p.is_file():
            raise FileNotFoundError(f"Referans görsel dosyası bulunamadı: {img_p}")

        # PIL açılabilirlik doğrulaması
        from PIL import Image

        with Image.open(img_p) as im:
            im.verify()

        actual_sha = compute_image_sha256(img_p).lower()
        if actual_sha != sha:
            raise ValueError(
                f"Görsel SHA-256 uyuşmazlığı ({record.get('id')}): beklenen={sha[:12]} gercek={actual_sha[:12]}"
            )

        actual_ph = compute_image_dhash(img_p).lower()
        if actual_ph != ph:
            raise ValueError(
                f"Görsel dHash uyuşmazlığı ({record.get('id')}): beklenen={ph} gercek={actual_ph}"
            )


def validate_train_record(record: Dict[str, Any], index: int = 0) -> None:
    """Her eğitim/sızıntı kontrol kaydında geçerli kimlik ve en az bir karşılaştırılabilir veri olmalı."""
    if not isinstance(record, dict) or not record:
        raise ValueError(f"Eğitim kaydı #{index} boş JSON nesnesi olamaz.")
    rec_id = next(
        (str(record[k]).strip() for k in ("id", "image", "file", "uuid") if record.get(k) is not None and str(record[k]).strip()),
        "",
    )
    if not rec_id:
        raise ValueError(f"Eğitim kaydı #{index}: geçerli kimlik (id/image/file/uuid) zorunludur.")

    sha = str(record.get("image_sha256") or "").strip()
    if sha and not re.fullmatch(r"[0-9a-fA-F]{64}", sha):
        raise ValueError(f"Eğitim kaydı '{rec_id}': geçersiz image_sha256 biçimi (64 hex gerekli): {sha}")

    ph = str(record.get("image_phash") or "").strip()
    if ph and not re.fullmatch(r"[0-9a-fA-F]{16}", ph):
        raise ValueError(f"Eğitim kaydı '{rec_id}': geçersiz image_phash biçimi (16 hex gerekli): {ph}")

    has_comparable = any(
        [
            bool(sha),
            bool(ph),
            bool(str(record.get("archive_ref") or "").strip()),
            bool(str(record.get("source_work") or "").strip() and str(record.get("source_page") or "").strip()),
            bool(str(record.get("transcription") or record.get("text") or "").strip()),
        ]
    )
    if not has_comparable:
        raise ValueError(f"Eğitim kaydı '{rec_id}' hiçbir karşılaştırılabilir veri alanı içermiyor.")


def check_train_test_leakage_detailed(
    test_records: Sequence[Dict[str, Any]],
    train_records: Sequence[Dict[str, Any]],
    phash_max_dist: int = 6,
    text_sim_threshold: float = 0.85,
) -> Dict[str, Any]:
    """
    5 katmanlı eğitim/test sızıntı denetimi; her bir kontrol kanalının gerçekten
    uygulanıp uygulanmadığını (PASS / FAIL / NOT_CHECKED) ayrı ayrı raporlar.
    """
    for idx, tr in enumerate(train_records, start=1):
        validate_train_record(tr, index=idx)

    check_ran = {
        "image_sha256": False,
        "image_phash": False,
        "archive_ref": False,
        "source_work_page": False,
        "text_similarity": False,
    }
    check_failed = {k: False for k in check_ran}
    leaks: List[Dict[str, Any]] = []

    for t in test_records:
        t_id = str(t.get("id", ""))
        t_sha = str(t.get("image_sha256", "")).lower().strip()
        t_ph = str(t.get("image_phash", "")).lower().strip()
        t_ref = turkish_lower(str(t.get("archive_ref", "")).strip())
        t_src = (turkish_lower(str(t.get("source_work", "")).strip()), str(t.get("source_page", "")).strip())
        t_txt = normalize_relaxed(str(t.get("transcription") or t.get("text") or ""))

        for tr in train_records:
            tr_id = str(tr.get("id") or tr.get("image") or tr.get("file") or tr.get("uuid") or "")
            reasons: List[str] = []

            tr_sha = str(tr.get("image_sha256", "")).lower().strip()
            if t_sha and tr_sha:
                check_ran["image_sha256"] = True
                if t_sha == tr_sha:
                    check_failed["image_sha256"] = True
                    reasons.append("image_sha256")

            tr_ph = str(tr.get("image_phash", "")).lower().strip()
            if t_ph and tr_ph:
                check_ran["image_phash"] = True
                dist = phash_hamming_distance(t_ph, tr_ph)
                if dist <= phash_max_dist:
                    check_failed["image_phash"] = True
                    reasons.append(f"image_phash(d={dist})")

            tr_ref = turkish_lower(str(tr.get("archive_ref", "")).strip())
            if t_ref and tr_ref:
                check_ran["archive_ref"] = True
                if t_ref == tr_ref:
                    check_failed["archive_ref"] = True
                    reasons.append("archive_ref")

            tr_src = (turkish_lower(str(tr.get("source_work", "")).strip()), str(tr.get("source_page", "")).strip())
            if t_src[0] and t_src[1] and tr_src[0] and tr_src[1]:
                check_ran["source_work_page"] = True
                if t_src == tr_src:
                    check_failed["source_work_page"] = True
                    reasons.append("source_work+page")

            tr_txt = normalize_relaxed(str(tr.get("transcription") or tr.get("text") or ""))
            if t_txt and tr_txt:
                check_ran["text_similarity"] = True
                sim = difflib.SequenceMatcher(None, t_txt, tr_txt).ratio()
                if sim >= text_sim_threshold:
                    check_failed["text_similarity"] = True
                    reasons.append(f"text_similarity({sim:.2f})")

            if reasons:
                leaks.append({"test_id": t_id, "train_id": tr_id, "reasons": reasons})

    checks_status = {}
    for k in check_ran:
        if check_failed[k]:
            checks_status[k] = "FAIL"
        elif check_ran[k]:
            checks_status[k] = "PASS"
        else:
            checks_status[k] = "NOT_CHECKED"

    return {"leaks": leaks, "checks": checks_status}


def check_train_test_leakage(
    test_records: Sequence[Dict[str, Any]],
    train_records: Sequence[Dict[str, Any]],
    phash_max_dist: int = 6,
    text_sim_threshold: float = 0.85,
) -> List[Dict[str, Any]]:
    """Geriye uyumlu liste döndüren 5 katmanlı eğitim/test sızıntı denetimi."""
    return check_train_test_leakage_detailed(
        test_records,
        train_records,
        phash_max_dist=phash_max_dist,
        text_sim_threshold=text_sim_threshold,
    )["leaks"]


def main() -> int:
    parser = argparse.ArgumentParser(description="Osmanlıca Uzmanı Ortak CER/WER Değerlendirme Motoru")
    parser.add_argument("--gold", type=Path, help="Altın referans JSONL")
    parser.add_argument("--pred", type=Path, help="Tahmin JSONL")
    parser.add_argument("--resolve-guesses", action="store_true", help="[tahmin: X] ifadelerini X olarak açıp ölç")
    parser.add_argument("--official-expert", action="store_true", help="Resmî uzman referans doğrulamasını zorunlu kıl")
    args = parser.parse_args()

    if args.gold and args.pred:
        res = evaluate_jsonl_corpus(
            args.gold,
            args.pred,
            resolve_guesses=args.resolve_guesses,
            official_expert_mode=args.official_expert,
        )
        print(json.dumps(res, ensure_ascii=False, indent=2))
        return 0

    parser.print_help()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
