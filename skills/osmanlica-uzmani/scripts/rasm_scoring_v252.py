#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Osmanlıca Uzmanı v2.5.2 — Hat Türüne Duyarlı, İskelet (Metinsel Rasm) Öncelikli,
İndeksli Çoklu-Bağlam Aday Sıralama Motoru (rasm_scoring_v252.py)

Temel İlkeler:
1. Katı Katman Önceliği:
   Her aday birincil olarak metinsel rasm katmanına (rasm_tier: 1..5, taban = tier * 100.0)
   göre sıralanır. Tüm yardımcı bileşenlerin toplamı (paleo_uyum + sozluk + frekans +
   donem + baglam <= 62.0) 100.0 katman aralığından kesinlikle küçüktür.
2. Kesin Okuma Yasağı:
   Metinsel rasm motoru tek başına kesin okuma kararı VERMEZ.
   `kesin_okuma_olarak_sunulabilir` kuralı kaldırılmıştır. Her aday için yalnızca
   5 durumdan biri üretilir:
     - "Güçlü metinsel aday"
     - "Muhtemel aday"
     - "Zayıf aday"
     - "Görsel doğrulama gerekli"
     - "Okunamadı"
   Kalibre edilmemiş doğruluk yüzdesi üretilmez (`kalibre_olasilik_degil = True`,
   `gorsel_dogrulama_gerekli = True`).
3. Hat Türüne Özel Paleografik Karışıklık Matrisi & Ağırlıklı Düzenleme Mesafesi:
   `rika`, `divani`, `talik`, `nesih`, `siyakat`, `matbu` ve `genel` hat türlerine özel
   nokta belirsizliği, dendâne (diş) yutulması ve tarihî Osmanlıca imla farklılıkları.
4. İndeksli Sorgular (`LIKE '%...%'` YOK):
   - `kelime_bigram`: `onceki_osm`/`sonraki_osm` + `onceki_rasm`/`sonraki_rasm`
   - `osmanlica_ibareler_fts`: FTS5 indeksli bağlam eşleşmesi (tam tablo taraması yok)
   - `latin_bigram` ve `latin_trigram`: Latin bağlam puanlaması
   - `donem_kelime_frekans`: Yüzyıl-normalize (ppm) dönemsel destek
"""

from __future__ import annotations

import math
import re
import sqlite3
import unicodedata
from typing import Any, Dict, FrozenSet, List, Optional, Tuple

RASM_TIER_MAP: Dict[str, int] = {
    "Tam İskelet (Rasm)": 5,
    "Terkip & Kalıp İbare": 4,
    "Özel Harf Grubu Eşleşmesi": 3,
    "Tam / Jokerli Eşleşme": 3,
    "Kök + Türkçe Ek": 2,
    "Diş (Dendâne) & Paleografik İkiz": 1,
}

MAX_PALEO_PUAN = 15.0
MAX_SOZLUK_PUAN = 8.0
MAX_FREKANS_PUAN = 10.0
MAX_DONEM_PUAN = 4.0
MAX_BAGLAM_PUAN = 25.0
MAX_PRIOR_PUAN = 4.0
MAX_DOC_CACHE_BONUS = 3.5
MAX_TOTAL_AUX = (
    MAX_PALEO_PUAN
    + MAX_SOZLUK_PUAN
    + MAX_FREKANS_PUAN
    + MAX_DONEM_PUAN
    + MAX_BAGLAM_PUAN
    + MAX_PRIOR_PUAN
    + MAX_DOC_CACHE_BONUS
)  # 69.5 < 100.0


def compute_doc_cache_bonus(
    cand_latin: str,
    cand_arap: str,
    doc_entities: Optional[List[str]] = None,
) -> float:
    """
    Belge-içi varlık önbelleği (Document-Level Entity Cache Prior).
    Aynı belgede daha önce yüksek güvenle okunmuş kişi/yer/vakıf adlarıyla eşleşen
    adaylara sınırlı bir bonus (<= MAX_DOC_CACHE_BONUS = 3.5) verir.
    """
    if not doc_entities:
        return 0.0
    c_lat = _norm_latin_simple(cand_latin or "")
    c_ar = norm_arap_token(cand_arap or "") if cand_arap else ""
    best = 0.0
    for ent in doc_entities:
        raw = str(ent or "").strip()
        if len(raw) < 2:
            continue
        if re.search(r"[\u0600-\u06FF]", raw):
            e_ar = norm_arap_token(raw)
            if c_ar and e_ar:
                if c_ar == e_ar:
                    return MAX_DOC_CACHE_BONUS
                if len(e_ar) >= 3 and (c_ar.startswith(e_ar) or e_ar.startswith(c_ar)):
                    best = max(best, 2.0)
        else:
            e_lat = _norm_latin_simple(raw)
            if c_lat and e_lat:
                if c_lat == e_lat:
                    return MAX_DOC_CACHE_BONUS
                if len(e_lat) >= 4 and (c_lat.startswith(e_lat) or e_lat.startswith(c_lat)):
                    best = max(best, 2.0)
    return round(min(MAX_DOC_CACHE_BONUS, max(0.0, best)), 2)

BELGE_TURU_TERMS: Dict[str, FrozenSet[str]] = {
    "arzuhal": frozenset({"maruz", "bendeleri", "istida", "merhamet", "inayet", "lutf", "arz", "huzur", "emr", "ferman", "hazretleri", "devletlu", "atufetlu", "saadetlu"}),
    "ferman": frozenset({"nisan", "tugra", "hukum", "buyurdum", "emr", "serfsudur", "mucibince", "amel", "mukteza", "seref", "padisah", "sultan", "humayun", "alamet", "itimat"}),
    "berat": frozenset({"nisan", "tevcih", "berat", "mukarrer", "mutasarrif", "cihet", "vezife", "vazife", "ulufe", "yevmiye", "hazine", "padisah", "humayun", "tugra"}),
    "huccet": frozenset({"meclis", "ser", "kadi", "naib", "ikrar", "beyan", "suhud", "hal", "mahkemesi", "malik", "mulk", "bina", "hudud", "satan", "mubayaa", "ilam"}),
    "muhimme": frozenset({"hukum", "yazildi", "mucibince", "kadi", "beylerbeyi", "sancakbeyi", "emr", "serif", "buyurdum", "ihmal", "tenbih", "teftis", "tezkire"}),
    "irade": frozenset({"irade", "seniyye", "hazreti", "padisah", "sadaret", "mabeyn", "arz", "maruzat", "mucibince", "seref", "sudur", "mazbata", "sura", "tezkire"}),
    "buyruldu": frozenset({"mucibince", "amel", "oluna", "ikiza", "iktiza", "buyruldu", "havale", "defterdar", "kalem", "kayd", "derkenar", "sabik", "muceb"}),
    "defter": frozenset({"karye", "nahiye", "kaza", "sancak", "liva", "hane", "mucerred", "hasil", "yakin", "yekun", "ceman", "minha", "baki", "akce", "gurus", "kile", "donum", "osr"}),
    "kitabe": frozenset({"huve", "baki", "vefat", "merhum", "magfur", "ruhuna", "fatiha", "tarih", "sene", "insas", "tamir", "bina", "hayrat", "sahib", "muhacir"}),
}

_STOPWORDS_PRIOR = frozenset({"ile", "icin", "olan", "olarak", "dair", "veya", "gibi", "bu", "bir", "ve", "de", "da", "ise", "kadar", "uzere"})


_BOA_FOLD_MAP = str.maketrans("İiıŞşÇçĞğÖöÜü", "IIISSCCGGOOUU")


def _fold_boa_key(s: str) -> str:
    return (s or "").strip().translate(_BOA_FOLD_MAP).upper()


def resolve_fon_prior(fon_kodu: Optional[str]) -> Dict[str, Any]:
    """BOA fon kodunu `olcu_sikke_fon.BOA_FONLAR` üzerinden eşleştirir."""
    out: Dict[str, Any] = {"fon_key": None, "inferred_century": None, "domain_terms": set()}
    if not fon_kodu or not str(fon_kodu).strip():
        return out
    try:
        from olcu_sikke_fon import BOA_FONLAR
    except Exception:
        return out

    raw = _fold_boa_key(str(fon_kodu))
    upper_map = {_fold_boa_key(k): k for k in BOA_FONLAR.keys()}
    matched_key = upper_map.get(raw)
    if not matched_key:
        for k_up in sorted(upper_map.keys(), key=len, reverse=True):
            if raw == k_up or raw.startswith(k_up + ".") or raw.startswith(k_up + " "):
                matched_key = upper_map[k_up]
                break
    if not matched_key:
        return out

    meta = BOA_FONLAR[matched_key]
    out["fon_key"] = matched_key
    donem_str = str(meta.get("donem") or "")
    years = [int(y) for y in re.findall(r"(1[4-9]\d{2}|20\d{2})", donem_str)]
    if years:
        y_min, y_max = min(years), max(years)
        if (y_max - y_min) <= 120:
            out["inferred_century"] = int(((y_min + y_max) / 2.0) // 100) + 1
    else:
        cents = [int(c) for c in re.findall(r"\b(1[4-9]|20)\s*\.", donem_str)]
        if cents and (max(cents) - min(cents)) <= 2:
            out["inferred_century"] = int(round((min(cents) + max(cents)) / 2.0))

    blob = " ".join([str(meta.get("ad") or ""), str(meta.get("kurum") or ""), str(meta.get("aciklama") or "")])
    norm_blob = _norm_latin_simple(blob)
    out["domain_terms"] = {t for t in re.findall(r"[a-zçğıöşü]{4,}", norm_blob) if t not in _STOPWORDS_PRIOR}
    return out

# Aynı rasm (noktasız harf gövdesi) grupları
_RASM_GROUPS: Tuple[FrozenSet[str], ...] = (
    frozenset("بتثنپيیئى"),
    frozenset("جحخچ"),
    frozenset("دذ"),
    frozenset("رزژ"),
    frozenset("سش"),
    frozenset("صض"),
    frozenset("طظ"),
    frozenset("عغ"),
    frozenset("فق"),
    frozenset("کكگڭ"),
    frozenset("هة"),
    frozenset("اأإآ"),
    frozenset("وؤ"),
)

# Tarihî Osmanlıca imla denkliği (kalın/ince ve Arapça/Türkçe imla değişkenliği)
_HISTORICAL_ORTHO_PAIRS: FrozenSet[FrozenSet[str]] = frozenset({
    frozenset("تط"), frozenset("سص"), frozenset("سث"), frozenset("صث"),
    frozenset("ذز"), frozenset("زض"), frozenset("زظ"), frozenset("ذظ"),
    frozenset("هح"), frozenset("حخ"), frozenset("هخ"),
    frozenset("قغ"), frozenset("قک"), frozenset("غگ"), frozenset("کگ"),
    frozenset("دط"), frozenset("دض"), frozenset("تة"), frozenset("هة"),
})

# Dendâne (dişli harfler) — Rik'a ve hızlı arşiv el yazısında diş sayısı kayabilir
_DENDANE_CHARS: FrozenSet[str] = frozenset("بتثنپيیئسش")

# Hat türlerine özel ek paleografik karışıklık çiftleri ve maliyetleri
SCRIPT_CONFUSION_COSTS: Dict[str, Dict[FrozenSet[str], float]] = {
    "genel": {
        frozenset("در"): 0.35,
        frozenset("فو"): 0.35,
        frozenset("قو"): 0.35,
        frozenset("کل"): 0.35,
        frozenset("هم"): 0.40,
    },
    "rika": {
        frozenset("سش"): 0.10,
        frozenset("تن"): 0.12,
        frozenset("بن"): 0.12,
        frozenset("در"): 0.18,
        frozenset("ذز"): 0.18,
        frozenset("پچ"): 0.16,
        frozenset("چج"): 0.16,
        frozenset("ژز"): 0.16,
        frozenset("صس"): 0.22,
        frozenset("فو"): 0.22,
        frozenset("قو"): 0.22,
        frozenset("عف"): 0.24,
        frozenset("عق"): 0.24,
        frozenset("غف"): 0.24,
        frozenset("غق"): 0.24,
        frozenset("کل"): 0.22,
        frozenset("لم"): 0.22,
        frozenset("کم"): 0.22,
        frozenset("هت"): 0.20,
        frozenset("هة"): 0.12,
        frozenset("هم"): 0.26,
        frozenset("هو"): 0.28,
        frozenset("مح"): 0.26,
        frozenset("مج"): 0.26,
        frozenset("نر"): 0.28,
    },
    "divani": {
        frozenset("ال"): 0.18,
        frozenset("در"): 0.20,
        frozenset("دذ"): 0.16,
        frozenset("دو"): 0.22,
        frozenset("رو"): 0.20,
        frozenset("رز"): 0.16,
        frozenset("بن"): 0.15,
        frozenset("نی"): 0.15,
        frozenset("سص"): 0.22,
        frozenset("جح"): 0.18,
        frozenset("فق"): 0.18,
        frozenset("عغ"): 0.18,
        frozenset("کل"): 0.20,
        frozenset("لم"): 0.22,
        frozenset("گک"): 0.12,
        frozenset("هت"): 0.22,
        frozenset("هم"): 0.26,
    },
    "talik": {
        frozenset("سش"): 0.12,
        frozenset("بپ"): 0.14,
        frozenset("تن"): 0.14,
        frozenset("دذ"): 0.16,
        frozenset("رز"): 0.16,
        frozenset("فق"): 0.18,
        frozenset("عغ"): 0.18,
        frozenset("عف"): 0.22,
        frozenset("غف"): 0.22,
        frozenset("کگ"): 0.14,
        frozenset("لا"): 0.20,
        frozenset("لم"): 0.22,
        frozenset("مه"): 0.22,
        frozenset("هو"): 0.24,
        frozenset("مح"): 0.24,
        frozenset("در"): 0.24,
        frozenset("یى"): 0.08,
    },
    "siyakat": {
        frozenset("ال"): 0.20,
        frozenset("در"): 0.18,
        frozenset("دذ"): 0.12,
        frozenset("رز"): 0.12,
        frozenset("سش"): 0.12,
        frozenset("سص"): 0.20,
        frozenset("صض"): 0.14,
        frozenset("عغ"): 0.14,
        frozenset("فق"): 0.14,
        frozenset("حج"): 0.14,
        frozenset("کل"): 0.22,
        frozenset("کم"): 0.24,
        frozenset("مو"): 0.24,
        frozenset("هو"): 0.24,
        frozenset("نر"): 0.22,
        frozenset("بن"): 0.10,
        frozenset("تن"): 0.10,
    },
    "nesih": {
        frozenset("رز"): 0.18,
        frozenset("دذ"): 0.18,
        frozenset("فق"): 0.20,
        frozenset("عغ"): 0.18,
        frozenset("صض"): 0.18,
        frozenset("طظ"): 0.18,
        frozenset("بپ"): 0.18,
        frozenset("تث"): 0.18,
        frozenset("کگ"): 0.16,
        frozenset("سش"): 0.18,
        frozenset("جح"): 0.18,
    },
    "matbu": {
        frozenset("رز"): 0.16,
        frozenset("دذ"): 0.16,
        frozenset("فق"): 0.18,
        frozenset("عغ"): 0.18,
        frozenset("سش"): 0.16,
        frozenset("صض"): 0.18,
        frozenset("طظ"): 0.18,
        frozenset("جچ"): 0.18,
        frozenset("حخ"): 0.18,
        frozenset("کگ"): 0.14,
        frozenset("بپ"): 0.16,
        frozenset("بت"): 0.16,
        frozenset("تث"): 0.16,
    },
}

_RASM_CHAR_MAP: Dict[str, str] = {
    "ب": "ٮ", "پ": "ٮ", "ت": "ٮ", "ث": "ٮ", "ن": "ٮ", "ي": "ٮ", "ی": "ٮ", "ئ": "ٮ", "ى": "ٮ",
    "ج": "ح", "چ": "ح", "ح": "ح", "خ": "ح",
    "د": "د", "ذ": "د",
    "ر": "ر", "ز": "ر", "ژ": "ر",
    "س": "س", "ش": "س",
    "ص": "ص", "ض": "ص",
    "ط": "ط", "ظ": "ط",
    "ع": "ع", "غ": "ع",
    "ف": "ٯ", "ق": "ٯ",
    "ک": "ک", "ك": "ک", "گ": "ک", "ڭ": "ک",
    "ل": "ل", "م": "م", "و": "و", "ؤ": "و",
    "ه": "ه", "ة": "ه", "ا": "ا", "أ": "ا", "إ": "ا", "آ": "ا", "ء": "",
}

_RASM_ASCII_MAP: Dict[str, str] = {
    "ا": "A", "آ": "A", "أ": "A", "إ": "A", "ء": "A", "ٱ": "A",
    "ب": "B", "پ": "B", "ت": "B", "ث": "B", "ن": "B", "ں": "B",
    "ی": "B", "ي": "B", "ئ": "B", "ى": "B", "ے": "B", "ۍ": "B",
    "ج": "H", "چ": "H", "ح": "H", "خ": "H",
    "د": "D", "ذ": "D",
    "ر": "R", "ز": "R", "ژ": "R",
    "س": "S", "ش": "S",
    "ص": "P", "ض": "P",
    "ط": "T", "ظ": "T",
    "ع": "G", "غ": "G",
    "ف": "F", "ق": "F",
    "ك": "K", "ک": "K", "گ": "K", "ڭ": "K", "ݣ": "K",
    "ل": "L",
    "م": "M",
    "و": "V", "ؤ": "V",
    "ه": "E", "ة": "E", "ۀ": "E", "ھ": "E", "ە": "E", "ہ": "E", "ۂ": "E", "ۃ": "E",
}

_LATIN_NORM_TRANS = str.maketrans({
    "â": "a", "î": "i", "û": "u", "ā": "a", "ī": "i", "ū": "u", "ê": "e", "ô": "o",
    "ḳ": "k", "ṣ": "s", "ṭ": "t", "ḥ": "h", "ḫ": "h", "ġ": "g",
    "ż": "z", "ẓ": "z", "ẕ": "z", "ś": "s", "ñ": "n", "ḍ": "d",
    "‘": "", "’": "", "'": "", "ʻ": "", "ʼ": "", "`": "", "ʿ": "", "ʾ": "",
    "\u0307": "", "\u0323": "", "\u0331": "", "\u0332": "", "\u0304": "", "\u0306": "",
})


def norm_arap_token(w: str) -> str:
    if not w:
        return ""
    w = unicodedata.normalize("NFC", w.strip())
    w = re.sub(r"[\u064B-\u065F\u0670\u0640\u200C\u200D\uFEFF\u200E\u200F\u202F]", "", w)
    return (
        w.replace("ي", "ی")
        .replace("ى", "ی")
        .replace("ے", "ی")
        .replace("ۍ", "ی")
        .replace("ك", "ک")
        .replace("ݣ", "ڭ")
        .replace("أ", "ا")
        .replace("إ", "ا")
        .replace("آ", "ا")
        .replace("ٱ", "ا")
        .replace("ە", "ه")
        .replace("ہ", "ه")
        .replace("ھ", "ه")
        .replace("ۀ", "ه")
        .replace("ۂ", "ه")
        .replace("ۃ", "ه")
        .replace("ں", "ن")
    )


def to_rasm_ascii(w: str) -> str:
    """osmanlica_kb.db (rasm_ara.to_rasm) ile birebir uyumlu ASCII rasm iskeleti."""
    if not w:
        return ""
    cleaned = re.sub(r"[\u064B-\u065F\u0670\u0640\u200C\u200D\uFEFF\u200E\u200F\u202F]", "", w.strip())
    return "".join(_RASM_ASCII_MAP.get(ch, "") for ch in cleaned)


def to_rasm_fast(w: str) -> str:
    return "".join(_RASM_CHAR_MAP.get(ch, "") for ch in norm_arap_token(w))


def _norm_latin_simple(w: str) -> str:
    if not w:
        return ""
    s = unicodedata.normalize("NFC", w.strip())
    s = s.replace("İ", "i").replace("I", "ı").lower().replace("s̱", "s")
    return s.translate(_LATIN_NORM_TRANS).strip("-")


def _same_rasm_group(a: str, b: str) -> bool:
    for grp in _RASM_GROUPS:
        if a in grp and b in grp:
            return True
    return False


def _sub_cost(a: str, b: str, script_type: str) -> float:
    if a == b:
        return 0.0
    pair = frozenset((a, b))
    script_map = SCRIPT_CONFUSION_COSTS.get(script_type, SCRIPT_CONFUSION_COSTS["genel"])
    if pair in script_map:
        return script_map[pair]
    if _same_rasm_group(a, b):
        return 0.10 if script_type == "siyakat" else 0.18
    if pair in _HISTORICAL_ORTHO_PAIRS:
        return 0.26
    gen_map = SCRIPT_CONFUSION_COSTS["genel"]
    if pair in gen_map:
        return gen_map[pair]
    return 1.0


def weighted_paleo_edit_distance(query_ar: str, cand_ar: str, script_type: str = "genel") -> float:
    """
    Hat türüne duyarlı ağırlıklı paleografik düzenleme mesafesi (0.0 = birebir,
    düşük değer = yüksek paleografik benzerlik).
    """
    s1 = norm_arap_token(query_ar)
    s2 = norm_arap_token(cand_ar)
    if not s1 or not s2:
        return 1.0
    if s1 == s2:
        return 0.0

    st = (script_type or "genel").strip().lower()
    if st not in SCRIPT_CONFUSION_COSTS:
        st = "genel"

    n, m = len(s1), len(s2)
    dp = [[0.0] * (m + 1) for _ in range(n + 1)]
    for i in range(1, n + 1):
        ins_del = 0.30 if (s1[i - 1] in _DENDANE_CHARS and st in ("rika", "divani", "talik", "siyakat")) else 0.65
        dp[i][0] = dp[i - 1][0] + ins_del
    for j in range(1, m + 1):
        ins_del = 0.30 if (s2[j - 1] in _DENDANE_CHARS and st in ("rika", "divani", "talik", "siyakat")) else 0.65
        dp[0][j] = dp[0][j - 1] + ins_del

    for i in range(1, n + 1):
        c1 = s1[i - 1]
        del_c = 0.28 if (c1 in _DENDANE_CHARS and st in ("rika", "divani", "talik", "siyakat")) else 0.65
        for j in range(1, m + 1):
            c2 = s2[j - 1]
            ins_c = 0.28 if (c2 in _DENDANE_CHARS and st in ("rika", "divani", "talik", "siyakat")) else 0.65
            sub_c = _sub_cost(c1, c2, st)
            dp[i][j] = min(
                dp[i - 1][j] + del_c,
                dp[i][j - 1] + ins_c,
                dp[i - 1][j - 1] + sub_c,
            )

    norm_dist = dp[n][m] / float(max(n, m))
    return round(min(1.0, norm_dist), 4)


def classify_textual_candidate_status(
    tier: int,
    paleo_dist: float,
    destek_seviyesi: str,
    baglam_puani: float,
) -> str:
    """
    Metinsel rasm adayı için kesin okuma iddiası TAŞIMAYAN 5-kademeli akademik durum:
      - "Güçlü metinsel aday"
      - "Muhtemel aday"
      - "Zayıf aday"
      - "Görsel doğrulama gerekli"
      - "Okunamadı"
    """
    if tier <= 0:
        return "Okunamadı"
    if tier == 1:
        return "Görsel doğrulama gerekli"
    if tier == 2:
        return "Zayıf aday" if paleo_dist <= 0.45 else "Görsel doğrulama gerekli"
    if tier >= 4 and paleo_dist <= 0.22 and (destek_seviyesi == "anlamli_sozluk" or baglam_puani >= 4.0):
        return "Güçlü metinsel aday"
    if tier >= 3 and paleo_dist <= 0.38:
        return "Muhtemel aday"
    return "Görsel doğrulama gerekli"


def _fts_phrase_hit(c: sqlite3.Cursor, phrase: str) -> bool:
    """LIKE '%...%' tam tablo taraması yerine FTS5 indeksli ifade sorgusu."""
    clean = re.sub(r'["\'()*]', " ", phrase).strip()
    if not clean or len(clean) < 3:
        return False
    try:
        row = c.execute(
            "SELECT 1 FROM osmanlica_ibareler_fts WHERE osmanlica_ibareler_fts MATCH ? LIMIT 1",
            (f'"{clean}"',),
        ).fetchone()
        return row is not None
    except sqlite3.OperationalError:
        return False


def score_candidates_v252(
    conn: sqlite3.Connection,
    results: List[Dict[str, Any]],
    query_word: Optional[str] = None,
    prev_word: Optional[str] = None,
    prev2_word: Optional[str] = None,
    next_word: Optional[str] = None,
    next2_word: Optional[str] = None,
    prev_latin: Optional[str] = None,
    prev2_latin: Optional[str] = None,
    next_latin: Optional[str] = None,
    next2_latin: Optional[str] = None,
    script_type: str = "genel",
    century: Optional[int] = None,
    belge_turu: Optional[str] = None,
    fon_kodu: Optional[str] = None,
    belge_varliklari: Optional[List[str]] = None,
) -> List[Dict[str, Any]]:
    """
    v2.5.2 Hat türüne duyarlı, katı rasm katmanı öncelikli ve indeksli çoklu-bağlam sıralayıcısı.
    """
    if not results:
        return []

    c = conn.cursor()
    existing_tables = {
        r[0] for r in c.execute("SELECT name FROM sqlite_master WHERE type='table'").fetchall()
    }
    has_kf = "kelime_frekans" in existing_tables
    has_bg = "kelime_bigram" in existing_tables
    has_kt = "kelime_trigram" in existing_tables
    has_lb = "latin_bigram" in existing_tables
    has_lt = "latin_trigram" in existing_tables
    has_donem = "donem_kelime_frekans" in existing_tables
    has_ib_fts = "osmanlica_ibareler_fts" in existing_tables

    bg_cols = set()
    if has_bg:
        bg_cols = {r[1] for r in c.execute("PRAGMA table_info(kelime_bigram)").fetchall()}
    has_rasm_bg = ("onceki_rasm" in bg_cols and "sonraki_rasm" in bg_cols)

    prev_clean = norm_arap_token(prev_word) if prev_word else None
    prev2_clean = norm_arap_token(prev2_word) if prev2_word else None
    next_clean = norm_arap_token(next_word) if next_word else None
    next2_clean = norm_arap_token(next2_word) if next2_word else None
    prev_rasm = to_rasm_ascii(prev_clean) if prev_clean else None
    next_rasm = to_rasm_ascii(next_clean) if next_clean else None

    p_lat = _norm_latin_simple(prev_latin) if prev_latin else None
    p2_lat = _norm_latin_simple(prev2_latin) if prev2_latin else None
    n_lat = _norm_latin_simple(next_latin) if next_latin else None
    n2_lat = _norm_latin_simple(next2_latin) if next2_latin else None
    if not p_lat and prev_word and not re.search(r"[\u0600-\u06FF]", prev_word):
        p_lat = _norm_latin_simple(prev_word)
    if not p2_lat and prev2_word and not re.search(r"[\u0600-\u06FF]", prev2_word):
        p2_lat = _norm_latin_simple(prev2_word)
    if not n_lat and next_word and not re.search(r"[\u0600-\u06FF]", next_word):
        n_lat = _norm_latin_simple(next_word)
    if not n2_lat and next2_word and not re.search(r"[\u0600-\u06FF]", next2_word):
        n2_lat = _norm_latin_simple(next2_word)
    # Cross-script bridge: fall back to clean disambiguated `kelime_frekans.norm_kelime` when Latin neighbors absent
    if has_kf:
        def _kf_norm_latin(tok_clean: Optional[str]) -> Optional[str]:
            if not tok_clean:
                return None
            r = c.execute(
                "SELECT norm_kelime FROM kelime_frekans WHERE osmanlica_yazilis = ? LIMIT 1",
                (tok_clean,),
            ).fetchone()
            return _norm_latin_simple(r[0]) if (r and r[0]) else None
        if not p_lat and prev_clean:
            p_lat = _kf_norm_latin(prev_clean)
        if not p2_lat and prev2_clean:
            p2_lat = _kf_norm_latin(prev2_clean)
        if not n_lat and next_clean:
            n_lat = _kf_norm_latin(next_clean)
        if not n2_lat and next2_clean:
            n2_lat = _kf_norm_latin(next2_clean)

    st = (script_type or "genel").strip().lower()
    if st not in SCRIPT_CONFUSION_COSTS:
        st = "genel"

    fon_prior = resolve_fon_prior(fon_kodu)
    eff_century = century if century else fon_prior.get("inferred_century")
    bt_key = _norm_latin_simple(belge_turu or "")
    bt_terms = BELGE_TURU_TERMS.get(bt_key, frozenset())
    fon_terms = fon_prior.get("domain_terms") or set()

    scored: List[Dict[str, Any]] = []
    for raw_item in results:
        item = dict(raw_item)
        kat = item.get("kategori", "")
        tier = RASM_TIER_MAP.get(kat, 2)
        rasm_base = float(tier * 100.0)

        cand_arap = (item.get("kelime_arap") or "").strip()
        cand_norm = norm_arap_token(cand_arap)
        raw_cand_rasm = (item.get("rasm_iskelet") or "").strip()
        if raw_cand_rasm and raw_cand_rasm.isascii():
            cand_rasm = raw_cand_rasm
        else:
            cand_rasm = to_rasm_ascii(cand_norm) if cand_norm else ""
        cand_lat = _norm_latin_simple(item.get("kelime_latin") or item.get("kelime") or "")

        # 1. Hat türüne özel ağırlıklı paleografik mesafe (<= 15.0)
        if query_word and cand_norm and re.search(r"[\u0600-\u06FF]", query_word):
            p_dist = weighted_paleo_edit_distance(query_word, cand_norm, script_type=st)
        else:
            p_dist = 0.0 if tier >= 5 else (0.18 if tier >= 3 else 0.40)
        paleo_puan = round(MAX_PALEO_PUAN * (1.0 - p_dist), 2)

        # 2. Sözlük / kaynak destek puanı (<= 8.0)
        kaynak = str(item.get("kaynak") or "")
        anlam = str(item.get("anlam") or "").strip()
        low_support = "Low-Support" in kaynak or "low_support" in kaynak.lower()
        if anlam and not low_support:
            sozluk_puan = 8.0
            destek_seviyesi = "anlamli_sozluk"
        elif low_support:
            sozluk_puan = 2.0
            destek_seviyesi = "dusuk_destekli_nadir"
        elif "Open Historical Corpora" in kaynak:
            sozluk_puan = 4.0
            destek_seviyesi = "derlemde_taniklanmis"
        else:
            sozluk_puan = 3.0 if kaynak else 0.0
            destek_seviyesi = "sozluk_veya_referans"
        sozluk_puan = min(MAX_SOZLUK_PUAN, sozluk_puan)

        # 3. Kelime frekansı puanı (<= 10.0)
        frekans_ham = 0
        kf_norm_hit = 0
        if has_kf and cand_arap:
            row = c.execute(
                "SELECT frekans, norm_kelime FROM kelime_frekans WHERE osmanlica_yazilis = ? OR osmanlica_yazilis = ? LIMIT 1",
                (cand_arap, cand_norm),
            ).fetchone()
            if row and row[0]:
                frekans_ham = int(row[0])
                if row[1] and cand_lat and _norm_latin_simple(row[1]) == cand_lat:
                    kf_norm_hit = 1
        frekans_puan = min(MAX_FREKANS_PUAN, round(2.2 * math.log1p(frekans_ham), 2))

        # 4. Dönemsel kelime frekansı (yüzyıl-normalize ppm, <= 4.0)
        donem_puan = 0.0
        if has_donem and cand_lat and eff_century:
            drow = c.execute(
                "SELECT ppm_frekans FROM donem_kelime_frekans WHERE norm_kelime = ? AND yuzyil = ? LIMIT 1",
                (cand_lat, int(eff_century)),
            ).fetchone()
            if drow and drow[0]:
                donem_puan = min(MAX_DONEM_PUAN, round(0.8 * math.log1p(float(drow[0])), 2))

        # 5. İndeksli Çoklu-Bağlam Puanı (<= 25.0 SERT ÜST TAVAN; LIKE '%...%' YOK!)
        ar_bg_puan = 0.0
        ar_tg_puan = 0.0
        rasm_bg_puan = 0.0
        lat_bg_puan = 0.0
        lat_tg_puan = 0.0
        ib_fts_puan = 0.0
        ctx_matched = False

        if has_bg and cand_norm:
            if prev_clean:
                bg = c.execute(
                    "SELECT SUM(frekans) FROM kelime_bigram WHERE onceki_osm IN (?, ?) AND sonraki_osm IN (?, ?)",
                    (prev_word.strip(), prev_clean, cand_arap, cand_norm),
                ).fetchone()
                if bg and bg[0]:
                    ar_bg_puan += min(10.0, 3.5 * math.log1p(int(bg[0])))
                    ctx_matched = True
                elif has_rasm_bg and prev_rasm and cand_rasm:
                    rbg = c.execute(
                        "SELECT SUM(frekans) FROM kelime_bigram WHERE onceki_rasm = ? AND sonraki_rasm = ?",
                        (prev_rasm, cand_rasm),
                    ).fetchone()
                    if rbg and rbg[0]:
                        rasm_bg_puan += min(6.0, 2.0 * math.log1p(int(rbg[0])))
                        ctx_matched = True

            if next_clean:
                bg = c.execute(
                    "SELECT SUM(frekans) FROM kelime_bigram WHERE onceki_osm IN (?, ?) AND sonraki_osm IN (?, ?)",
                    (cand_arap, cand_norm, next_word.strip(), next_clean),
                ).fetchone()
                if bg and bg[0]:
                    ar_bg_puan += min(10.0, 3.5 * math.log1p(int(bg[0])))
                    ctx_matched = True
                elif has_rasm_bg and next_rasm and cand_rasm:
                    rbg = c.execute(
                        "SELECT SUM(frekans) FROM kelime_bigram WHERE onceki_rasm = ? AND sonraki_rasm = ?",
                        (cand_rasm, next_rasm),
                    ).fetchone()
                    if rbg and rbg[0]:
                        rasm_bg_puan += min(6.0, 2.0 * math.log1p(int(rbg[0])))
                        ctx_matched = True

        # Arap harfli trigram bağlamı (indeksli PRIMARY KEY sorguları, <= 8.0)
        if has_kt and cand_norm:
            if prev2_clean and prev_clean:
                ktr = c.execute(
                    "SELECT frekans FROM kelime_trigram WHERE w1_osm = ? AND w2_osm = ? AND w3_osm = ? LIMIT 1",
                    (prev2_clean, prev_clean, cand_norm),
                ).fetchone()
                if ktr and ktr[0]:
                    ar_tg_puan += min(6.0, 2.2 * math.log1p(int(ktr[0])))
                    ctx_matched = True
            if prev_clean and next_clean:
                ktr = c.execute(
                    "SELECT frekans FROM kelime_trigram WHERE w1_osm = ? AND w2_osm = ? AND w3_osm = ? LIMIT 1",
                    (prev_clean, cand_norm, next_clean),
                ).fetchone()
                if ktr and ktr[0]:
                    ar_tg_puan += min(6.0, 2.2 * math.log1p(int(ktr[0])))
                    ctx_matched = True
            if next_clean and next2_clean:
                ktr = c.execute(
                    "SELECT frekans FROM kelime_trigram WHERE w1_osm = ? AND w2_osm = ? AND w3_osm = ? LIMIT 1",
                    (cand_norm, next_clean, next2_clean),
                ).fetchone()
                if ktr and ktr[0]:
                    ar_tg_puan += min(6.0, 2.2 * math.log1p(int(ktr[0])))
                    ctx_matched = True
            ar_tg_puan = min(8.0, ar_tg_puan)

        # Latin bigram & trigram bağlamı (indeksli PRIMARY KEY sorguları)
        if has_lb and cand_lat:
            if p_lat:
                lbr = c.execute(
                    "SELECT frekans FROM latin_bigram WHERE onceki = ? AND sonraki = ? LIMIT 1",
                    (p_lat, cand_lat),
                ).fetchone()
                if lbr and lbr[0]:
                    lat_bg_puan += min(6.0, 1.8 * math.log1p(int(lbr[0])))
                    ctx_matched = True
            if n_lat:
                lbr = c.execute(
                    "SELECT frekans FROM latin_bigram WHERE onceki = ? AND sonraki = ? LIMIT 1",
                    (cand_lat, n_lat),
                ).fetchone()
                if lbr and lbr[0]:
                    lat_bg_puan += min(6.0, 1.8 * math.log1p(int(lbr[0])))
                    ctx_matched = True

        if has_lt and cand_lat:
            if p2_lat and p_lat:
                ltr = c.execute(
                    "SELECT frekans FROM latin_trigram WHERE w1 = ? AND w2 = ? AND w3 = ? LIMIT 1",
                    (p2_lat, p_lat, cand_lat),
                ).fetchone()
                if ltr and ltr[0]:
                    lat_tg_puan += min(5.0, 2.0 * math.log1p(int(ltr[0])))
                    ctx_matched = True
            if p_lat and n_lat:
                ltr = c.execute(
                    "SELECT frekans FROM latin_trigram WHERE w1 = ? AND w2 = ? AND w3 = ? LIMIT 1",
                    (p_lat, cand_lat, n_lat),
                ).fetchone()
                if ltr and ltr[0]:
                    lat_tg_puan += min(5.0, 2.0 * math.log1p(int(ltr[0])))
                    ctx_matched = True
            if n_lat and n2_lat:
                ltr = c.execute(
                    "SELECT frekans FROM latin_trigram WHERE w1 = ? AND w2 = ? AND w3 = ? LIMIT 1",
                    (cand_lat, n_lat, n2_lat),
                ).fetchone()
                if ltr and ltr[0]:
                    lat_tg_puan += min(5.0, 2.0 * math.log1p(int(ltr[0])))
                    ctx_matched = True

        # İbare bağlamı (FTS5 indeksli — LIKE '%...%' TAMAMEN KALDIRILDI!)
        if has_ib_fts and cand_arap and (prev_word or next_word):
            if prev_word and _fts_phrase_hit(c, f"{prev_word.strip()} {cand_arap}"):
                ib_fts_puan += 5.0
                ctx_matched = True
            if next_word and _fts_phrase_hit(c, f"{cand_arap} {next_word.strip()}"):
                ib_fts_puan += 5.0
                ctx_matched = True

        # 6. Belge Türü ve Fon Kodu Önseli (<= 4.0; toplam aux < 100.0 korunur)
        prior_puan = 0.0
        if bt_terms or fon_terms:
            meaning_norm = _norm_latin_simple(anlam)
            cand_matched_bt = any(
                (t in cand_lat or cand_lat == t) for t in bt_terms if len(t) >= 4
            ) if cand_lat and bt_terms else False
            if not cand_matched_bt and meaning_norm and bt_terms:
                cand_matched_bt = any(f" {t} " in f" {meaning_norm} " for t in bt_terms if len(t) >= 4)
            cand_matched_fon = any(
                (t in cand_lat or (meaning_norm and f" {t} " in f" {meaning_norm} "))
                for t in fon_terms
                if len(t) >= 5
            ) if fon_terms else False
            if cand_matched_bt:
                prior_puan += 2.5
            if cand_matched_fon:
                prior_puan += 1.5
            prior_puan = min(MAX_PRIOR_PUAN, round(prior_puan, 2))

        doc_cache_puan = compute_doc_cache_bonus(cand_lat, cand_arap, belge_varliklari)
        baglam_puan = min(
            MAX_BAGLAM_PUAN,
            round(ar_bg_puan + ar_tg_puan + rasm_bg_puan + lat_bg_puan + lat_tg_puan + ib_fts_puan, 2),
        )
        aux_total = round(
            paleo_puan + sozluk_puan + frekans_puan + donem_puan + baglam_puan + prior_puan + doc_cache_puan,
            2,
        )
        total_score = round(rasm_base + aux_total, 2)

        if ctx_matched and "[Bağlam Destekli]" not in str(item.get("eslesme_tipi", "")):
            item["eslesme_tipi"] = f"{item.get('eslesme_tipi', '')} [Bağlam Destekli]".strip()

        aday_durumu = classify_textual_candidate_status(tier, p_dist, destek_seviyesi, baglam_puan)

        item["rasm_katmani"] = tier
        item["skor"] = total_score
        item["hat_turu"] = st
        item["paleografik_mesafe"] = p_dist
        item["skor_kirilimi"] = {
            "metinsel_rasm_katmani": tier,
            "metinsel_rasm_tabani": rasm_base,
            "paleografik_uyum_puani": paleo_puan,
            "sozluk_puani": round(sozluk_puan, 2),
            "frekans_puani": frekans_puan,
            "donem_puani": donem_puan,
            "baglam_puani": baglam_puan,
            "prior_puani": prior_puan,
            "belge_onbellek_puani": doc_cache_puan,
            "baglam_alt_bilesenler": {
                "arapca_bigram": round(ar_bg_puan, 2),
                "arapca_trigram": round(ar_tg_puan, 2),
                "rasm_bigram": round(rasm_bg_puan, 2),
                "latin_bigram": round(lat_bg_puan, 2),
                "latin_trigram": round(lat_tg_puan, 2),
                "ibare_fts5": round(ib_fts_puan, 2),
            },
            "yardimci_toplam": aux_total,
            "yardimci_ust_sinir": MAX_TOTAL_AUX,
        }
        item["destek_seviyesi"] = destek_seviyesi
        item["metinsel_aday_durumu"] = aday_durumu
        item["degerlendirme_turu"] = "metinsel_rasm_uyumu"
        item["gorsel_dogrulama_gerekli"] = True
        item["kalibre_olasilik_degil"] = True
        item["puanlayici_surumu"] = "v2.5.2"
        # NOT: `kesin_okuma_olarak_sunulabilir` kuralı v2.5.2'de KALDIRILMIŞTIR!
        item.pop("kesin_okuma_olarak_sunulabilir", None)
        # 0-point deterministic tie-breaker (does NOT alter `skor` or cap invariants)
        raw_kl = str(item.get("kelime_latin") or "").strip()
        item["_tie_kf_norm"] = kf_norm_hit
        item["_tie_not_allcaps"] = 0 if (raw_kl.isupper() and len(raw_kl) >= 3) else 1
        scored.append(item)

    scored.sort(key=lambda x: (x["rasm_katmani"], x["skor"], x["_tie_kf_norm"], x["_tie_not_allcaps"]), reverse=True)
    for x in scored:
        x.pop("_tie_kf_norm", None)
        x.pop("_tie_not_allcaps", None)
    return scored
