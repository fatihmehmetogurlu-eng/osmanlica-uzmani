#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Osmanlıca Paleografik "Rasm" (Noktasız Harf İskeleti), Paleografik İkiz & Diş (Dendâne) Çözücü,
Özel Harf Grubu Jokeri ([درو]), Morfolojik Kök ve Bağlamsal Bigram Sıralama Aracı (rasm_ara.py v3)

Özellikler:
1. Noktasız Harf İskeleti (Rasm): ب/پ/ت/ث/ن/ی, ج/چ/ح/خ, د/ذ, ر/ز/ژ, س/ش, ص/ض, ط/ظ, ع/غ, ف/ق
2. Paleografik İkiz & Diş (Dendâne) Esnek Modu (--paleografik-esnek)
3. Özel Harf Grubu Jokeri: '[درو]' veya 'م[بن]اشرت'
4. Türkçe Çekim/Yapım Eki Soyucu (--ek-coz)
5. Bağlamsal Bigram & Frekans Sıralayıcı (--onceki, --sonraki):
   Gerçek Osmanlıca arşiv külliyatından elde edilen kelime frekansı ve ikili bağlam (bigram)
   istatistiklerine göre en olası adayları üste sıralar.

Kullanım:
  python3 rasm_ara.py "مناشرتله"
  python3 rasm_ara.py "مسسطق" --paleografik-esnek
  python3 rasm_ara.py "فرمان" --sonraki "عاليسنده"
  python3 rasm_ara.py "طورعودلى" --yer --paleografik-esnek
"""

import argparse
import json
import math
import os
import re
import sqlite3

def _load_osmanlica_core():
    import json as _json
    import os as _os
    import sys as _sys
    from pathlib import Path as _Path
    _here = _Path(__file__).resolve().parent
    _search_roots = []
    _env_home = _os.environ.get("OSMANLICA_HOME", "").strip()
    if _env_home:
        _search_roots.append(_Path(_env_home).expanduser().resolve())
    _cur = _here
    for _ in range(5):
        _marker = _cur / ".osmanlica_public_managed.json"
        if _marker.is_file():
            try:
                _mdata = _json.loads(_marker.read_text(encoding="utf-8"))
                _ih = _mdata.get("install_home")
                if isinstance(_ih, str) and _ih.strip():
                    _search_roots.append(_Path(_ih).expanduser().resolve())
            except Exception:
                pass
        _search_roots.append(_cur)
        if _cur.parent == _cur:
            break
        _cur = _cur.parent
    _search_roots.append((_Path.home() / ".osmanlica-uzmani").resolve())
    for _r in _search_roots:
        if (_r / "osmanlica_core.py").is_file():
            _rs = str(_r)
            if _rs not in _sys.path:
                _sys.path.insert(0, _rs)
            break
    import osmanlica_core as _core
    return _core


def _public_resolve_db_path() -> str:
    from pathlib import Path as _Path
    if os.environ.get("OSMANLICA_PROFILE", "").strip() == "public_local" or os.environ.get("OSMANLICA_PUBLIC_ONLY", "").strip() in ("1", "true", "yes"):
        _core = _load_osmanlica_core()
        return str(_core.resolve_kb_path(profile="public_local", base_dir=_Path(__file__).resolve().parent))
    env_p = os.environ.get("OSMANLICA_DB_PATH", "").strip()
    if env_p and _Path(env_p).expanduser().is_file():
        return str(_Path(env_p).expanduser().resolve())
    root_kb = _Path(__file__).resolve().parent.parent.parent / "osmanlica_public_kb.db"
    if root_kb.is_file():
        return str(root_kb.resolve())
    _core = _load_osmanlica_core()
    return str(_core.resolve_kb_path(profile="public_local", base_dir=_Path(__file__).resolve().parent))


def _public_open_kb_readonly(db_path: str = None):
    from pathlib import Path as _Path
    if os.environ.get("OSMANLICA_PROFILE", "").strip() == "public_local" or os.environ.get("OSMANLICA_PUBLIC_ONLY", "").strip() in ("1", "true", "yes"):
        _core = _load_osmanlica_core()
        return _core.open_kb_readonly(
            profile="public_local",
            base_dir=_Path(__file__).resolve().parent,
            env_db_path=db_path or None,
        )
    target = db_path or _public_resolve_db_path()
    conn = sqlite3.connect(f"{_Path(target).resolve().as_uri()}?mode=ro", uri=True)
    conn.row_factory = sqlite3.Row
    return conn

import sys
import unicodedata

DEFAULT_DB_PATH = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "..", "data", "osmanlica_public_kb.db")

RASM_MAP = {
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
    "?": "?", "؟": "?", "*": "*", ".": "?"
}

PALEO_TWIN_MAP = {
    "ا": "L", "آ": "L", "أ": "L", "إ": "L", "ء": "L", "ٱ": "L",
    "ل": "L", "ك": "L", "ک": "L", "گ": "L", "ڭ": "L", "ݣ": "L",
    "ب": "B", "پ": "B", "ت": "B", "ث": "B", "ن": "B", "ں": "B",
    "ی": "B", "ي": "B", "ئ": "B", "ى": "B", "ے": "B", "ۍ": "B",
    "ج": "H", "چ": "H", "ح": "H", "خ": "H",
    "د": "R", "ذ": "R", "ر": "R", "ز": "R", "ژ": "R", "و": "R", "ؤ": "R",
    "س": "S", "ش": "S",
    "ص": "P", "ض": "P", "ط": "P", "ظ": "P",
    "ع": "F", "غ": "F", "ف": "F", "ق": "F",
    "م": "M",
    "ه": "E", "ة": "E", "ۀ": "E", "ھ": "E", "ە": "E", "ہ": "E", "ۂ": "E", "ۃ": "E",
    "?": "?", "؟": "?", "*": "*", ".": "?"
}

OSMANLICA_EKLER = [
    ("لرينك", "-lerinin/-larının (Çoğul + İyelik + Tamlayan)"),
    ("لرندن", "-lerinden/-larından (Çoğul + İyelik + Ayrılma)"),
    ("لرنده", "-lerinde/-larında (Çoğul + İyelik + Bulunma)"),
    ("لرينه", "-lerine/-larına (Çoğul + İyelik + Yönelme)"),
    ("لريله", "-leriyle/-larıyla (Çoğul + İyelik + Vasıta)"),
    ("سندن", "-sından/-sinden (3. Tekil İyelik + Ayrılma)"),
    ("سنده", "-sında/-sinde (3. Tekil İyelik + Bulunma)"),
    ("سنه", "-sına/-sine (3. Tekil İyelik + Yönelme)"),
    ("سيله", "-sıyla/-siyle (3. Tekil İyelik + Vasıta)"),
    ("لرى", "-leri/-ları (Çoğul / 3. Çoğul İyelik)"),
    ("لر", "-ler/-lar (Çoğul Eki)"),
    ("ندن", "-ından/-inden (İyelik + Ayrılma)"),
    ("نده", "-ında/-inde (İyelik + Bulunma)"),
    ("نك", "-nın/-nin (Tamlayan / İlgi Eki)"),
    ("ڭ", "-ın/-in/-nın/-nin (Sağır Kef Tamlayan Eki)"),
    ("دن", "-dan/-den (Ayrılma Hal Eki)"),
    ("ده", "-da/-de (Bulunma Hal Eki)"),
    ("يه", "-ya/-ye (Yönelme Hal Eki)"),
    ("يله", "-yla/-yle (Vasıta / İle Eki)"),
    ("له", "-la/-le (Vasıta / İle Eki)"),
    ("در", "-dır/-dir/-dur/-dür (Bildirme Eki)"),
    ("دى", "-dı/-di/-du/-dü (Görülen Geçmiş Zaman)"),
    ("مش", "-mış/-miş/-muş/-müş (Öğrenilen Geçmiş Zaman)"),
    ("يور", "-ıyor/-iyor (Şimdiki Zaman)"),
    ("يوب", "-yıp/-yip/-yup/-yüp (Zarf-Fiil / Ulaç)"),
    ("وب", "-ıp/-ip/-up/-üp (Zarf-Fiil / Ulaç)"),
    ("مق", "-mak (Kalın Mastar Eki)"),
    ("مك", "-mek (İnce Mastar Eki)"),
    ("سى", "-sı/-si/-su/-sü (3. Tekil İyelik)"),
    ("جى", "-cı/-ci/-cu/-cü (Meslek/Yapım Eki)"),
    ("لك", "-lik/-lük (İnce İsim Yapım Eki)"),
    ("لق", "-lık/-luk (Kalın İsim Yapım Eki)"),
    ("لى", "-lı/-li/-lu/-lü (Nispet/Sıfat Eki)"),
    ("لو", "-lu/-lü/-lı/-li (Klasik İmlâ Sıfat Eki)"),
    ("سز", "-sız/-siz/-suz/-süz (Yokluk Eki)"),
    ("جه", "-ca/-ce (Görelik/Zarf Eki)"),
]


def to_rasm(text: str, loose: bool = False) -> str:
    if not text:
        return ""
    cleaned = re.sub(r"[\u064B-\u065F\u0670\u0640\u200C\u200D\uFEFF\u200E\u200F\u202F]", "", text.strip())
    if loose:
        return to_paleo_twin(cleaned)
    return "".join(RASM_MAP.get(ch, "") for ch in cleaned)


def to_paleo_twin(text: str) -> str:
    if not text:
        return ""
    cleaned = re.sub(r"[\u064B-\u065F\u0670\u0640\u200C\u200D\uFEFF\u200E\u200F\u202F]", "", text.strip())
    raw = "".join(PALEO_TWIN_MAP.get(ch, "") for ch in cleaned)
    return raw.replace("BBB", "S")


def expand_dendane_rasm_variants(rasm_q: str):
    variants = []
    seen_v = {rasm_q}

    for m in re.finditer(r"S", rasm_q):
        idx = m.start()
        for repl, label in [("BBB", "3 Diş (ب/ت/ن/ی)"), ("BB", "2 Diş (ب/ت/ن/ی)")]:
            cand = rasm_q[:idx] + repl + rasm_q[idx + 1 :]
            if cand not in seen_v:
                seen_v.add(cand)
                variants.append((cand, f"Diş (Dendâne) Çözümlemesi: س/ش -> {label}"))

    for pat, label in [(r"BBB", "3 Diş -> س/ش"), (r"BB", "2 Diş -> س/ش")]:
        for m in re.finditer(pat, rasm_q):
            cand = rasm_q[: m.start()] + "S" + rasm_q[m.end() :]
            if cand not in seen_v:
                seen_v.add(cand)
                variants.append((cand, f"Diş (Dendâne) Kaynaşması: {label}"))

    return variants


def build_bracket_rasm_glob(query_str: str) -> str:
    cleaned = re.sub(r"[\u064B-\u065F\u0670\u0640]", "", query_str.strip())
    out = []
    in_bracket = False
    bracket_chars = []
    for ch in cleaned:
        if ch == "[":
            in_bracket = True
            bracket_chars = []
        elif ch == "]":
            in_bracket = False
            mapped = "".join(sorted(set(RASM_MAP.get(c, c) for c in bracket_chars if RASM_MAP.get(c, c))))
            if mapped:
                out.append(f"[{mapped}]")
        elif in_bracket:
            bracket_chars.append(ch)
        else:
            if ch in ("?", "؟", "."):
                out.append("?")
            elif ch == "*":
                out.append("*")
            elif ch in RASM_MAP:
                out.append(RASM_MAP[ch])
    return "".join(out)


def normalize_tr(text: str) -> str:
    if not text:
        return ""
    s = unicodedata.normalize("NFC", text.strip())
    s = s.replace("İ", "i").replace("I", "ı").lower().replace("s̱", "s")
    tr_map = str.maketrans({
        "â": "a", "î": "i", "û": "u", "ê": "e", "ô": "o",
        "ā": "a", "ī": "i", "ū": "u",
        "‘": "", "’": "", "'": "", "ʻ": "", "ʼ": "", "`": "", "ʿ": "", "ʾ": "",
        "ḥ": "h", "ḫ": "h", "ġ": "g", "ḳ": "k", "ṣ": "s", "ś": "s",
        "ḍ": "d", "ż": "z", "ṭ": "t", "ẓ": "z", "ẕ": "z", "ñ": "n",
        "\u0304": "", "\u0306": "", "\u0307": "", "\u0323": "", "\u0331": "", "\u0332": "",
    })
    return s.translate(tr_map).strip("-")


def find_db() -> str:
    return _public_resolve_db_path()


def strip_ottoman_suffixes(word: str):
    candidates = [(word, None)]
    cleaned = re.sub(r"[\u064B-\u065F\u0670\u0640]", "", word.strip())
    for ek_arap, ek_aciklama in OSMANLICA_EKLER:
        if cleaned.endswith(ek_arap) and len(cleaned) - len(ek_arap) >= 2:
            kok = cleaned[: -len(ek_arap)]
            candidates.append((kok, f"{ek_arap} -> {ek_aciklama}"))
    return candidates


_FST_LAYER_CASE = (
    ("نك", "-nın/-nin"), ("ڭ", "-ın/-in"), ("دن", "-dan/-den"), ("ده", "-da/-de"),
    ("يه", "-ya/-ye"), ("يله", "-yla/-yle"), ("له", "-la/-le"), ("در", "-dır/-dir"),
    ("جه", "-ca/-ce"), ("دى", "-dı/-di"), ("مش", "-mış/-miş"), ("دكجه", "-dıkça/-dikçe"),
)
_FST_LAYER_POSS = (
    ("يمز", "-ımız/-imiz"), ("مز", "-ımız/-imiz/-mız/-miz"),
    ("كز", "-ınız/-iniz/-nız/-niz"), ("ينز", "-ınız/-iniz"),
    ("سى", "-sı/-si/-su/-sü"), ("سن", "-sın/-sin"), ("ى", "-ı/-i/-u/-ü"),
    ("م", "-m/-ım/-im"),
)
_FST_LAYER_PLURAL = (("لر", "-ler/-lar"), ("لار", "-lar"))


def strip_ottoman_suffixes_chained(word: str, max_layers: int = 3):
    """Çok katmanlı Osmanlıca Arap harfli ek soyucu (Rasm-FST yaklaşımı)."""
    cleaned = re.sub(r"[\u064B-\u065F\u0670\u0640]", "", (word or "").strip())
    if not cleaned:
        return []
    out, seen = [], {cleaned}
    layers = [("hal", _FST_LAYER_CASE), ("iyelik", _FST_LAYER_POSS), ("cogul", _FST_LAYER_PLURAL)]

    def _peel(cur: str, layer_idx: int, chain: list, depth: int):
        if depth >= max_layers or layer_idx >= len(layers):
            return
        _peel(cur, layer_idx + 1, chain, depth)
        for suf_ar, suf_lat in layers[layer_idx][1]:
            if cur.endswith(suf_ar) and len(cur) - len(suf_ar) >= 2:
                stem = cur[: -len(suf_ar)]
                new_chain = [(suf_ar, suf_lat)] + chain
                if stem not in seen:
                    seen.add(stem)
                    out.append((stem, " + ".join(f"{a}({l})" for a, l in new_chain)))
                _peel(stem, layer_idx + 1, new_chain, depth + 1)

    _peel(cleaned, 0, [], 0)
    for stem, desc in strip_ottoman_suffixes(cleaned)[1:]:
        if stem not in seen:
            seen.add(stem)
            out.append((stem, desc or ""))
    return out


_DELETE1_INDEX_CACHE = {}


def _get_delete1_index(conn, cache_key: str):
    cached = _DELETE1_INDEX_CACHE.get(cache_key)
    if cached is not None:
        return cached
    from collections import defaultdict
    del_map, exact_map = defaultdict(list), defaultdict(list)
    rows = conn.execute(
        "SELECT DISTINCT rasm_iskelet FROM sozluk "
        "WHERE rasm_iskelet IS NOT NULL AND LENGTH(rasm_iskelet) BETWEEN 2 AND 14 LIMIT 120000"
    ).fetchall()
    for r in rows:
        rs = r[0]
        if not rs:
            continue
        exact_map[rs].append(rs)
        if len(rs) >= 3:
            for i in range(len(rs)):
                d1 = rs[:i] + rs[i + 1 :]
                if len(del_map[d1]) < 24:
                    del_map[d1].append(rs)
    idx = (exact_map, del_map)
    if len(_DELETE1_INDEX_CACHE) >= 3:
        _DELETE1_INDEX_CACHE.clear()
    _DELETE1_INDEX_CACHE[cache_key] = idx
    return idx


def _fast_delete1_fuzzy_recall(conn, query_ar: str, script_type: str = "genel", max_cands: int = 40):
    from rasm_scoring_v252 import weighted_paleo_edit_distance
    rq = to_rasm(query_ar)
    if not rq or len(rq) < 2:
        return []
    db_row = conn.execute("PRAGMA database_list").fetchone()
    cache_key = str(db_row[2]) if db_row and len(db_row) >= 3 else "memory"
    _exact_map, del_map = _get_delete1_index(conn, cache_key)
    cand_rasms = set(del_map.get(rq, ()))
    if len(rq) >= 3:
        for i in range(len(rq)):
            qd = rq[:i] + rq[i + 1 :]
            if qd in _exact_map:
                cand_rasms.add(qd)
            if len(cand_rasms) < 60:
                for rs in del_map.get(qd, ()):
                    cand_rasms.add(rs)
                    if len(cand_rasms) >= 60:
                        break
    if not cand_rasms:
        return []
    rasm_list = list(cand_rasms)[:50]
    rows = conn.execute(
        f"SELECT kelime, osmanlica_yazilis, anlam, kaynak, rasm_iskelet FROM sozluk "
        f"WHERE rasm_iskelet IN ({','.join('?' for _ in rasm_list)}) LIMIT 180",
        rasm_list,
    ).fetchall()
    scored_rows, seen = [], set()
    for r in rows:
        k = (r["kelime"] or "", r["osmanlica_yazilis"] or "")
        if k in seen or not r["osmanlica_yazilis"]:
            continue
        seen.add(k)
        dist = weighted_paleo_edit_distance(query_ar, r["osmanlica_yazilis"], script_type=script_type)
        if dist <= 0.45:
            scored_rows.append((dist, r))
    scored_rows.sort(key=lambda x: x[0])
    return [r for _d, r in scored_rows[:max_cands]]


def _norm_arap_token(w: str) -> str:
    if not w:
        return ""
    w = re.sub(r"[\u064B-\u065F\u0670\u0640]", "", w.strip())
    return w.replace("ي", "ی").replace("ك", "ک").replace("أ", "ا").replace("إ", "ا").replace("آ", "ا")


def fuzzy_rasm_recall(conn, query_ar: str, script_type: str = "genel", max_cands: int = 40):
    """
    v2.5.2.1 Eksik harf / dendâne yutulması / bozuk rasm aday geri kazanıcısı.
    Tam rasm eşleşmesi bulunamadığında (veya yetersiz olduğunda), 1-harf ekleme/silme
    varyantları + indeksli önek/kenar taraması + ağırlıklı paleografik mesafe ile
    doğru adayları bulur.
    """
    from rasm_scoring_v252 import weighted_paleo_edit_distance

    rq = to_rasm(query_ar)
    if not rq or len(rq) < 2:
        return []

    fast_hits = _fast_delete1_fuzzy_recall(conn, query_ar, script_type=script_type, max_cands=max_cands)
    if len(fast_hits) >= min(6, max_cands):
        return fast_hits

    c = conn.cursor()
    pool = {(r["kelime"] or "", r["osmanlica_yazilis"] or ""): r for r in fast_hits}

    def _collect(rows):
        for r in rows:
            k = (r["kelime"] or "", r["osmanlica_yazilis"] or "")
            if k not in pool and len(pool) < 180:
                pool[k] = r

    # 1. Tek-karakter silinmiş (fazla harf) ve 1-jokerli (eksik harf) rasm sorguları (indeksli!)
    if len(rq) >= 3:
        # 1a. Başta/ortada/sonda 1 karakter eksik (ör: rq='ٮرم' -> 'ٮ_رم', 'ٮر_م', 'ٮرم_', '_ٮرم')
        like_patterns = []
        for pos in range(1, len(rq)):
            like_patterns.append(rq[:pos] + "_" + rq[pos:])
        like_patterns.append(rq + "_")
        for pat in like_patterns[:8]:
            _collect(
                c.execute(
                    "SELECT kelime, osmanlica_yazilis, anlam, kaynak, rasm_iskelet "
                    "FROM sozluk WHERE rasm_iskelet LIKE ? LIMIT 25",
                    (pat,),
                ).fetchall()
            )
            if len(pool) >= 120:
                break

        # 1b. Baştaki 1 harf düşmüş olabilir -> son (len-1) veya ilk 2 harf + uzunluk bandı
        if len(pool) < 80:
            _collect(
                c.execute(
                    "SELECT kelime, osmanlica_yazilis, anlam, kaynak, rasm_iskelet "
                    "FROM sozluk WHERE rasm_iskelet LIKE ? AND LENGTH(rasm_iskelet) BETWEEN ? AND ? LIMIT 40",
                    (rq[:2] + "%", max(2, len(rq) - 1), len(rq) + 2),
                ).fetchall()
            )
        if len(pool) < 80:
            _collect(
                c.execute(
                    "SELECT kelime, osmanlica_yazilis, anlam, kaynak, rasm_iskelet "
                    "FROM sozluk WHERE rasm_iskelet LIKE ? AND LENGTH(rasm_iskelet) BETWEEN ? AND ? LIMIT 40",
                    ("_" + rq, len(rq) + 1, len(rq) + 1),
                ).fetchall()
            )
    else:
        _collect(
            c.execute(
                "SELECT kelime, osmanlica_yazilis, anlam, kaynak, rasm_iskelet "
                "FROM sozluk WHERE rasm_iskelet LIKE ? AND LENGTH(rasm_iskelet) <= 4 LIMIT 40",
                (rq[0] + "%",),
            ).fetchall()
        )

    # Ağırlıklı paleografik mesafeye göre en yakın adayları seç
    scored_rows = []
    for r in pool.values():
        ar = r["osmanlica_yazilis"] or ""
        if not ar:
            continue
        dist = weighted_paleo_edit_distance(query_ar, ar, script_type=script_type)
        if dist <= 0.45:
            scored_rows.append((dist, r))
    scored_rows.sort(key=lambda x: x[0])
    return [r for _d, r in scored_rows[:max_cands]]


def _apply_feedback_boosts(ranked, rasm_q="", script_type="genel", prev_latin=None, next_latin=None):
    if not ranked:
        return ranked
    try:
        import feedback_memory
        boosts = feedback_memory.lookup_feedback_boosts(
            rasm_iskelet=rasm_q or "",
            hat_turu=script_type or "genel",
            prev_latin=prev_latin or "",
            next_latin=next_latin or "",
        )
    except Exception:
        return ranked
    if not boosts:
        return ranked
    for item in ranked:
        b = boosts.get((item.get("kelime_latin") or "").strip().lower(), 0.0)
        if b > 0:
            cur_score = float(
                item.get("skor")
                if item.get("skor") is not None
                else (item.get("baglam_puani") or item.get("puan") or 0.0)
            )
            item["feedback_boost"] = b
            item["skor"] = round(cur_score + b, 3)
    ranked.sort(
        key=lambda x: (
            int(x.get("rasm_katmani", 0) or 0),
            float(
                x.get("skor")
                if x.get("skor") is not None
                else (x.get("baglam_puani") or x.get("puan") or 0.0)
            ),
        ),
        reverse=True,
    )
    return ranked


def _score_candidates(
    conn,
    results,
    prev_word=None,
    prev2_word=None,
    next_word=None,
    next2_word=None,
    query_word=None,
    prev_latin=None,
    prev2_latin=None,
    next_latin=None,
    next2_latin=None,
    script_type="genel",
    century=None,
    belge_turu=None,
    fon_kodu=None,
    belge_varliklari=None,
):
    """v2.5.2 hat türüne duyarlı, katı rasm katmanı öncelikli puanlama motoruna yönlendirir."""
    from rasm_scoring_v252 import score_candidates_v252

    ranked = score_candidates_v252(
        conn,
        results,
        query_word=query_word,
        prev_word=prev_word,
        prev2_word=prev2_word,
        next_word=next_word,
        next2_word=next2_word,
        prev_latin=prev_latin,
        prev2_latin=prev2_latin,
        next_latin=next_latin,
        next2_latin=next2_latin,
        script_type=script_type,
        century=century,
        belge_turu=belge_turu,
        fon_kodu=fon_kodu,
        belge_varliklari=belge_varliklari,
    )
    return _apply_feedback_boosts(
        ranked,
        rasm_q=to_rasm(query_word or ""),
        script_type=script_type,
        prev_latin=prev_latin,
        next_latin=next_latin,
    )


def search_rasm(
    query: str,
    search_places: bool = False,
    search_latin: bool = False,
    strip_suffix: bool = True,
    paleo_flexible: bool = False,
    limit: int = 20,
    prev_word: str = None,
    prev2_word: str = None,
    next_word: str = None,
    next2_word: str = None,
    script_type: str = "genel",
    century: int = None,
    prev_latin: str = None,
    prev2_latin: str = None,
    next_latin: str = None,
    next2_latin: str = None,
    belge_turu: str = None,
    fon_kodu: str = None,
    belge_varliklari=None,
):
    db_path = find_db()
    if not os.path.exists(db_path):
        return {"error": f"Veritabanı bulunamadı: {db_path}", "sonuclar": [], "kategoriler": {}}

    conn = _public_open_kb_readonly(db_path)
    conn.row_factory = sqlite3.Row
    c = conn.cursor()

    cols = [r[1] for r in c.execute("PRAGMA table_info(sozluk)").fetchall()]
    has_rasm_col = "rasm_iskelet" in cols
    has_paleo_col = "paleo_iskelet" in cols

    fetch_cap = max(limit * 4, 80)
    results = []
    seen = set()

    # Load Arabic/Persian noun-tagged spellings lazily only when verbal-only suffixes are checked
    _VERBAL_ONLY_PREFIXES = ("وب ", "يوب ", "یوب ", "يور ", "یور ", "مق ", "مك ", "مک ")
    _AR_NOUN_TAG_RE = re.compile(r"^\s*\((?:a|f)\.(?:i|s|c|ha|zf|e)\.\)", flags=re.IGNORECASE)
    _noun_ar_cache = None

    def _is_blocked_verbal_noun(kel_arap, anlam, ek, kok_adayi):
        nonlocal _noun_ar_cache
        if not ek or not str(ek).startswith(_VERBAL_ONLY_PREFIXES):
            return False
        if anlam and _AR_NOUN_TAG_RE.match(str(anlam)):
            return True
        norm_ka = _norm_arap_token(kel_arap or "")
        norm_stem = _norm_arap_token(kok_adayi or "")
        if norm_ka and norm_stem and norm_ka != norm_stem:
            if _noun_ar_cache is None:
                _noun_ar_cache = {
                    _norm_arap_token(row[0])
                    for row in c.execute(
                        "SELECT DISTINCT osmanlica_yazilis FROM sozluk "
                        "WHERE osmanlica_yazilis != '' AND ("
                        "anlam LIKE '(a.i.)%' OR anlam LIKE '(f.i.)%' OR anlam LIKE '(a.s.)%' "
                        "OR anlam LIKE '(f.s.)%' OR anlam LIKE '(a.ha.)%' OR anlam LIKE '(a.c.)%' "
                        "OR anlam LIKE '(a.zf.)%' OR anlam LIKE '(a.e.)%' OR anlam LIKE '(f.e.)%')"
                    ).fetchall()
                    if row[0]
                }
            if norm_ka in _noun_ar_cache:
                return True
        return False

    def _add_hit(kel_lat, kel_arap, iskelet, anlam, kaynak, tip, kategori, ek=None, kok_adayi=None):
        if ek and _is_blocked_verbal_noun(kel_arap, anlam, ek, kok_adayi):
            return
        key = (kel_lat or "", kel_arap or "")
        if key not in seen and len(results) < fetch_cap:
            seen.add(key)
            results.append({
                "kelime_latin": kel_lat,
                "kelime_arap": kel_arap,
                "rasm_iskelet": iskelet,
                "anlam": anlam,
                "kaynak": kaynak,
                "eslesme_tipi": tip,
                "kategori": kategori,
                "ek_bilgisi": ek,
            })

    # 1. Latin harfli jokerli arama
    is_arabic = bool(re.search(r"[\u0600-\u06FF]", query))
    if search_latin or not is_arabic:
        norm_q = normalize_tr(query)
        sql_like = norm_q.replace("*", "%").replace("?", "_")
        if "%" not in sql_like and "_" not in sql_like:
            sql_like = f"{sql_like}%"
        rows = c.execute(
            "SELECT kelime, osmanlica_yazilis, anlam, kaynak FROM sozluk WHERE norm_kelime LIKE ? LIMIT ?",
            (sql_like, fetch_cap),
        ).fetchall()
        for r in rows:
            _add_hit(
                r["kelime"],
                r["osmanlica_yazilis"],
                to_rasm(r["osmanlica_yazilis"]),
                r["anlam"],
                r["kaynak"],
                "Latin Jokerli Eşleşme",
                "Tam / Jokerli Eşleşme",
            )
        from rasm_scoring_v252 import resolve_fon_prior
        eff_century = century if century else resolve_fon_prior(fon_kodu).get("inferred_century")
        ranked = _score_candidates(
            conn,
            results,
            prev_word=prev_word,
            prev2_word=prev2_word,
            next_word=next_word,
            next2_word=next2_word,
            query_word=query,
            prev_latin=prev_latin,
            prev2_latin=prev2_latin,
            next_latin=next_latin,
            next2_latin=next2_latin,
            script_type=script_type,
            century=eff_century,
            belge_turu=belge_turu,
            fon_kodu=fon_kodu,
        )[:limit]
        conn.close()
        return {
            "sorgu": query,
            "sorgu_iskeleti": sql_like,
            "paleo_iskeleti": sql_like,
            "hat_turu": script_type,
            "yuzyil": eff_century,
            "belge_turu": belge_turu,
            "fon_kodu": fon_kodu,
            "puanlayici_surumu": "v2.5.2",
            "gorsel_dogrulama_gerekli": True,
            "kalibre_olasilik_degil": True,
            "metinsel_aday_durumu": ranked[0]["metinsel_aday_durumu"] if ranked else "Okunamadı",
            "toplam": len(ranked),
            "sonuclar": ranked,
        }

    has_brackets = ("[" in query and "]" in query)
    variants = strip_ottoman_suffixes(query) if strip_suffix else [(query, None)]
    if strip_suffix and not has_brackets and is_arabic:
        seen_v = {v[0] for v in variants}
        for c_stem, c_desc in strip_ottoman_suffixes_chained(query, max_layers=3)[:10]:
            if c_stem not in seen_v:
                seen_v.add(c_stem)
                variants.append((c_stem, c_desc))

    # 2. AŞAMA A: Standart Rasm veya Köşeli Parantez ([درو]) Araması
    for kok_adayi, ek_bilgisi in variants:
        if has_brackets:
            glob_q = build_bracket_rasm_glob(kok_adayi)
            if not glob_q:
                continue
            if search_places:
                rows = c.execute(
                    "SELECT transkripsiyon AS kelime, osmanlica_yazilis, ust_birim, idari_birim, kaynak, rasm_iskelet "
                    "FROM yer_adlari WHERE rasm_iskelet GLOB ? LIMIT ?",
                    (glob_q, fetch_cap),
                ).fetchall()
                for r in rows:
                    _add_hit(
                        r["kelime"], r["osmanlica_yazilis"], r["rasm_iskelet"],
                        f"İdari Birim: {r['idari_birim'] or '-'} | Üst Birim: {r['ust_birim'] or '-'}",
                        r["kaynak"],
                        f"Harf Grubu Jokeri ({glob_q})",
                        "Özel Harf Grubu Eşleşmesi",
                        ek_bilgisi,
                    )
            else:
                rows = c.execute(
                    "SELECT kelime, osmanlica_yazilis, anlam, kaynak, rasm_iskelet "
                    "FROM sozluk WHERE rasm_iskelet GLOB ? LIMIT ?",
                    (glob_q, fetch_cap),
                ).fetchall()
                for r in rows:
                    _add_hit(
                        r["kelime"], r["osmanlica_yazilis"], r["rasm_iskelet"],
                        r["anlam"], r["kaynak"],
                        f"Harf Grubu Jokeri ({glob_q})" if not ek_bilgisi else f"Harf Grubu + Ek ({ek_bilgisi})",
                        "Özel Harf Grubu Eşleşmesi",
                        ek_bilgisi,
                        kok_adayi=kok_adayi,
                    )
            continue

        rasm_q = to_rasm(kok_adayi)
        if not rasm_q:
            continue
        sql_like = rasm_q.replace("*", "%").replace("?", "_")
        is_wildcard = ("%" in sql_like or "_" in sql_like)
        op = "LIKE" if is_wildcard else "="

        if search_places:
            rows = c.execute(
                f"SELECT transkripsiyon AS kelime, osmanlica_yazilis, ust_birim, idari_birim, kaynak, rasm_iskelet "
                f"FROM yer_adlari WHERE rasm_iskelet {op} ? LIMIT ?",
                (sql_like, fetch_cap),
            ).fetchall()
            for r in rows:
                _add_hit(
                    r["kelime"], r["osmanlica_yazilis"], r["rasm_iskelet"] or rasm_q,
                    f"İdari Birim: {r['idari_birim'] or '-'} | Üst Birim/Modern: {r['ust_birim'] or '-'}",
                    r["kaynak"],
                    "Yer Adı İskelet Eşleşmesi" if not ek_bilgisi else f"Yer Adı Kökü ({ek_bilgisi})",
                    "Tam İskelet (Rasm)" if not ek_bilgisi else "Kök + Türkçe Ek",
                    ek_bilgisi,
                )
        elif has_rasm_col:
            rows = c.execute(
                f"SELECT kelime, osmanlica_yazilis, anlam, kaynak, rasm_iskelet "
                f"FROM sozluk WHERE rasm_iskelet {op} ? LIMIT ?",
                (sql_like, fetch_cap),
            ).fetchall()
            for r in rows:
                _add_hit(
                    r["kelime"], r["osmanlica_yazilis"], r["rasm_iskelet"],
                    r["anlam"], r["kaynak"],
                    "Tam İskelet (Rasm) Eşleşmesi" if not ek_bilgisi else f"Kök + Ek Çözümlemesi ({ek_bilgisi})",
                    "Tam İskelet (Rasm)" if not ek_bilgisi else "Kök + Türkçe Ek",
                    ek_bilgisi,
                    kok_adayi=kok_adayi,
                )

    # 3. AŞAMA B: Diş (Dendâne) & Paleografik İkiz Çözücü
    if (paleo_flexible or len(results) == 0) and len(results) < fetch_cap and not has_brackets:
        for kok_adayi, ek_bilgisi in variants:
            rasm_q = to_rasm(kok_adayi)
            for dend_rasm, dend_aciklama in expand_dendane_rasm_variants(rasm_q):
                d_like = dend_rasm.replace("*", "%").replace("?", "_")
                d_op = "LIKE" if ("%" in d_like or "_" in d_like) else "="
                if not search_places and has_rasm_col:
                    rows = c.execute(
                        f"SELECT kelime, osmanlica_yazilis, anlam, kaynak, rasm_iskelet "
                        f"FROM sozluk WHERE rasm_iskelet {d_op} ? LIMIT ?",
                        (d_like, fetch_cap - len(results)),
                    ).fetchall()
                    for r in rows:
                        _add_hit(
                            r["kelime"], r["osmanlica_yazilis"], r["rasm_iskelet"],
                            r["anlam"], r["kaynak"],
                            dend_aciklama if not ek_bilgisi else f"{dend_aciklama} + Ek ({ek_bilgisi})",
                            "Diş (Dendâne) & Paleografik İkiz",
                            ek_bilgisi,
                            kok_adayi=kok_adayi,
                        )

            paleo_q = to_paleo_twin(kok_adayi)
            if not paleo_q or len(results) >= fetch_cap:
                continue
            p_like = paleo_q.replace("*", "%").replace("?", "_")
            p_op = "LIKE" if ("%" in p_like or "_" in p_like) else "="

            if search_places:
                p_cols = [r[1] for r in c.execute("PRAGMA table_info(yer_adlari)").fetchall()]
                if "paleo_iskelet" in p_cols:
                    rows = c.execute(
                        f"SELECT transkripsiyon AS kelime, osmanlica_yazilis, ust_birim, idari_birim, kaynak, rasm_iskelet "
                        f"FROM yer_adlari WHERE paleo_iskelet {p_op} ? LIMIT ?",
                        (p_like, fetch_cap - len(results)),
                    ).fetchall()
                    for r in rows:
                        _add_hit(
                            r["kelime"], r["osmanlica_yazilis"], r["rasm_iskelet"],
                            f"İdari Birim: {r['idari_birim'] or '-'} | Üst Birim/Modern: {r['ust_birim'] or '-'}",
                            r["kaynak"],
                            f"Paleografik İkiz Yer Eşleşmesi (İkiz Kod: {paleo_q})",
                            "Diş (Dendâne) & Paleografik İkiz",
                            ek_bilgisi,
                        )
            elif has_paleo_col:
                rows = c.execute(
                    f"SELECT kelime, osmanlica_yazilis, anlam, kaynak, rasm_iskelet "
                    f"FROM sozluk WHERE paleo_iskelet {p_op} ? LIMIT ?",
                    (p_like, fetch_cap - len(results)),
                ).fetchall()
                for r in rows:
                    _add_hit(
                        r["kelime"], r["osmanlica_yazilis"], r["rasm_iskelet"],
                        r["anlam"], r["kaynak"],
                        f"Paleografik İkiz / Diş Eşleşmesi (د/ر/و, ا/ل/ك, س/3-diş -> {paleo_q})",
                        "Diş (Dendâne) & Paleografik İkiz",
                        ek_bilgisi,
                        kok_adayi=kok_adayi,
                    )

    # 4. AŞAMA C: Terkip ve İbareler Tablosunda (osmanlica_ibareler) İndeksli Eşleşme (LIKE '%...%' YOK!)
    if not search_places and len(results) < fetch_cap:
        try:
            rasm_full = to_rasm(query)
            if rasm_full and len(rasm_full) >= 3 and "*" not in rasm_full and "?" not in rasm_full:
                ib_rows = c.execute(
                    "SELECT transkripsiyon, osmanlica_ibare, anlam_aciklama, kaynak, rasm_iskelet "
                    "FROM osmanlica_ibareler WHERE rasm_iskelet = ? LIMIT 8",
                    (rasm_full,),
                ).fetchall()
                for r in ib_rows:
                    _add_hit(
                        r["transkripsiyon"], r["osmanlica_ibare"], r["rasm_iskelet"],
                        r["anlam_aciklama"], r["kaynak"],
                        "Terkip / Bürokratik İbare Eşleşmesi",
                        "Terkip & Kalıp İbare",
                    )
        except Exception:
            pass

    # 4b. AŞAMA D (v2.5.2.1): Eksik harf / dendâne yutulması için ağırlıklı paleografik bulanık geri kazanım
    if not search_places and is_arabic and (len(results) < 5 or paleo_flexible):
        try:
            fuzzy_rows = fuzzy_rasm_recall(conn, query, script_type=script_type, max_cands=min(30, fetch_cap - len(results)))
            for r in fuzzy_rows:
                _add_hit(
                    r["kelime"], r["osmanlica_yazilis"], r["rasm_iskelet"],
                    r["anlam"], r["kaynak"],
                    "Bulanık Paleografik Geri Kazanım (Eksik Harf/Dendâne)",
                    "Diş (Dendâne) & Paleografik İkiz",
                )
        except Exception:
            pass

    from rasm_scoring_v252 import resolve_fon_prior
    eff_century = century if century else resolve_fon_prior(fon_kodu).get("inferred_century")
    ranked = _score_candidates(
        conn,
        results,
        prev_word=prev_word,
        prev2_word=prev2_word,
        next_word=next_word,
        next2_word=next2_word,
        query_word=query,
        prev_latin=prev_latin,
        prev2_latin=prev2_latin,
        next_latin=next_latin,
        next2_latin=next2_latin,
        script_type=script_type,
        century=eff_century,
        belge_turu=belge_turu,
        fon_kodu=fon_kodu,
        belge_varliklari=belge_varliklari,
    )[:limit]
    conn.close()
    return {
        "sorgu": query,
        "sorgu_iskeleti": to_rasm(query),
        "paleo_iskeleti": to_paleo_twin(query),
        "paleo_esnek_aktif": paleo_flexible,
        "hat_turu": script_type,
        "yuzyil": eff_century,
        "belge_turu": belge_turu,
        "fon_kodu": fon_kodu,
        "puanlayici_surumu": "v2.5.2",
        "gorsel_dogrulama_gerekli": True,
        "kalibre_olasilik_degil": True,
        "metinsel_aday_durumu": ranked[0]["metinsel_aday_durumu"] if ranked else "Okunamadı",
        "onceki_kelime": prev_word,
        "sonraki_kelime": next_word,
        "toplam": len(ranked),
        "sonuclar": ranked,
    }


def solve_line_rasm(
    satir_arapca,
    hat_turu: str = "genel",
    belge_turu: str = None,
    fon_kodu: str = None,
    yuzyil: int = None,
    beam_width: int = 12,
    per_token_k: int = 15,
    low_conf_margin: float = 2.0,
    belge_varliklari=None,
):
    """Satır-boyu Beam-Search / Viterbi Rasm Çözücü (tam-eşleşme öncelikli + bigram/trigram)."""
    tokens = [str(t).strip() for t in (satir_arapca if isinstance(satir_arapca, (list, tuple)) else str(satir_arapca or "").split()) if str(t).strip()]
    if not tokens:
        return {"en_iyi_satir": "", "kelimeler": [], "top_yollar": [], "token_sayisi": 0, "hat_turu": hat_turu}

    db_path = find_db()
    if not os.path.exists(db_path):
        return {"error": f"Veritabanı bulunamadı: {db_path}", "en_iyi_satir": "", "kelimeler": [], "top_yollar": []}

    conn = _public_open_kb_readonly(db_path)
    cur = conn.cursor()
    tables = {r[0] for r in cur.execute("SELECT name FROM sqlite_master WHERE type='table'").fetchall()}
    has_lbi, has_ltri = "latin_bigram" in tables, "latin_trigram" in tables

    def _bi_bonus(w1: str, w2: str) -> float:
        if not has_lbi or not w1 or not w2:
            return 0.0
        row = cur.execute("SELECT frekans FROM latin_bigram WHERE onceki=? AND sonraki=? LIMIT 1", (normalize_tr(w1), normalize_tr(w2))).fetchone()
        return min(10.0, 2.6 * math.log1p(float(row[0]))) if (row and row[0]) else 0.0

    def _tri_bonus(w1: str, w2: str, w3: str) -> float:
        if not has_ltri or not w1 or not w2 or not w3:
            return 0.0
        row = cur.execute("SELECT frekans FROM latin_trigram WHERE w1=? AND w2=? AND w3=? LIMIT 1", (normalize_tr(w1), normalize_tr(w2), normalize_tr(w3))).fetchone()
        return min(12.0, 3.2 * math.log1p(float(row[0]))) if (row and row[0]) else 0.0

    token_cands = []
    for idx, tok in enumerate(tokens):
        p_ar = tokens[idx - 1] if idx > 0 else None
        p2_ar = tokens[idx - 2] if idx > 1 else None
        n_ar = tokens[idx + 1] if idx + 1 < len(tokens) else None
        n2_ar = tokens[idx + 2] if idx + 2 < len(tokens) else None
        tok_norm_ar, tok_rasm = _norm_arap_token(tok), to_rasm(tok)
        fetch_k = max(per_token_k * 4, 48)
        res = search_rasm(tok, strip_suffix=True, paleo_flexible=False, limit=fetch_k, prev_word=p_ar, prev2_word=p2_ar, next_word=n_ar, next2_word=n2_ar, script_type=hat_turu, century=yuzyil, belge_turu=belge_turu, fon_kodu=fon_kodu, belge_varliklari=belge_varliklari)
        cands = list(res.get("sonuclar") or [])
        has_exact_ar = any(_norm_arap_token(c.get("kelime_arap", "")) == tok_norm_ar for c in cands if tok_norm_ar)
        if len(cands) < 3 or not has_exact_ar:
            res_flex = search_rasm(tok, strip_suffix=True, paleo_flexible=True, limit=fetch_k, prev_word=p_ar, prev2_word=p2_ar, next_word=n_ar, next2_word=n2_ar, script_type=hat_turu, century=yuzyil, belge_turu=belge_turu, fon_kodu=fon_kodu, belge_varliklari=belge_varliklari)
            seen_pairs = {(c.get("kelime_latin", ""), c.get("kelime_arap", "")) for c in cands}
            for fc in res_flex.get("sonuclar") or []:
                pk = (fc.get("kelime_latin", ""), fc.get("kelime_arap", ""))
                if pk not in seen_pairs:
                    seen_pairs.add(pk)
                    cands.append(fc)
        if not cands:
            cands = [{"kelime_latin": tok, "kelime_arap": tok, "skor": -10.0, "baglam_puani": -10.0, "anlam": "", "eslesme_tipi": "Aday Bulunamadı"}]
        dedup = {}
        for item in cands:
            kl, ka = (item.get("kelime_latin") or "").strip(), item.get("kelime_arap") or ""
            kn = normalize_tr(kl)
            sc = float(
                item.get("skor")
                if item.get("skor") is not None
                else (item.get("baglam_puani") or item.get("puan") or 0.0)
            )
            if tok_norm_ar and _norm_arap_token(ka) == tok_norm_ar:
                sc += 15.0
            elif tok_rasm and to_rasm(ka) == tok_rasm:
                sc += 6.0
            is_lower_pref = 0 if (kl.isupper() and len(kl) >= 3) else 1
            if kn and (kn not in dedup or (sc, is_lower_pref) > (dedup[kn]["_em"], dedup[kn]["_lp"])):
                d = dict(item)
                d["_em"] = sc
                d["_lp"] = is_lower_pref
                dedup[kn] = d
        token_cands.append(sorted(dedup.values(), key=lambda x: (x["_em"], x["_lp"]), reverse=True)[:per_token_k])

    beams = [(0.0, [])]
    for cands in token_cands:
        next_beams = []
        for score, path in beams:
            w_prev = normalize_tr(path[-1]["kelime_latin"]) if path else ""
            w_prev2 = normalize_tr(path[-2]["kelime_latin"]) if len(path) >= 2 else ""
            for cand in cands:
                w_cur = normalize_tr(cand["kelime_latin"])
                em = float(cand["_em"])
                tr = _bi_bonus(w_prev, w_cur) + _tri_bonus(w_prev2, w_prev, w_cur)
                next_beams.append((
                    score + em + tr,
                    path + [{
                        "kelime_latin": cand["kelime_latin"],
                        "kelime_arap": cand.get("kelime_arap", ""),
                        "em_skor": round(em, 2),
                        "gecis_skor": round(tr, 2),
                        "ek_bilgisi": cand.get("ek_bilgisi"),
                        "eslesme_tipi": cand.get("eslesme_tipi"),
                        "metinsel_aday_durumu": cand.get("metinsel_aday_durumu"),
                        "rasm_katmani": cand.get("rasm_katmani"),
                        "paleografik_mesafe": cand.get("paleografik_mesafe"),
                    }],
                ))
        next_beams.sort(key=lambda x: x[0], reverse=True)
        beams = next_beams[: max(1, int(beam_width))]

    conn.close()
    best_score, best_path = beams[0]
    def _fmt_display(item_p):
        kl_base = item_p["kelime_latin"]
        ek = item_p.get("ek_bilgisi")
        if ek and " ->" in str(ek):
            ek_suf = str(ek).split(" ->", 1)[0].strip()
            if ek_suf:
                return f"{kl_base}[+{ek_suf}]"
        return kl_base

    kelimeler = []
    for i, tok in enumerate(tokens):
        chosen, cands = best_path[i], token_cands[i]
        chosen_norm = normalize_tr(chosen["kelime_latin"])
        alts = [c for c in cands if normalize_tr(c["kelime_latin"]) != chosen_norm][:3]
        second_em = float(alts[0]["_em"]) if alts else (chosen["em_skor"] - 10.0)
        margin = round(chosen["em_skor"] + chosen["gecis_skor"] - second_em, 2)
        aday_durumu = chosen.get("metinsel_aday_durumu") or ""
        tier = chosen.get("rasm_katmani")
        weak_tier = (tier is not None and int(tier) <= 2) or (aday_durumu in ("Zayıf aday", "Görsel doğrulama gerekli", "Okunamadı"))
        is_low_conf = bool(margin < low_conf_margin or chosen["em_skor"] < 0 or weak_tier)
        disp_lat = _fmt_display(chosen)
        kelimeler.append({
            "sira": i + 1, "girdi_arap": tok, "secilen_latin": disp_lat, "kok_latin": chosen["kelime_latin"],
            "secilen_arap": chosen["kelime_arap"], "ek_bilgisi": chosen.get("ek_bilgisi"),
            "metinsel_aday_durumu": aday_durumu or None, "rasm_katmani": tier,
            "skor": round(chosen["em_skor"] + chosen["gecis_skor"], 2), "emisyon_skoru": chosen["em_skor"], "gecis_skoru": chosen["gecis_skor"],
            "marj": margin, "dusuk_guven": is_low_conf,
            "alternatifler": [a["kelime_latin"] for a in alts],
        })
    return {
        "en_iyi_satir": " ".join(k["secilen_latin"] for k in kelimeler), "toplam_skor": round(best_score, 2),
        "token_sayisi": len(tokens), "hat_turu": hat_turu, "belge_turu": belge_turu, "fon_kodu": fon_kodu,
        "kelimeler": kelimeler,
        "top_yollar": [{"satir": " ".join(_fmt_display(p) for p in path), "toplam_skor": round(sc, 2)} for sc, path in beams[:3]],
        "dusuk_guven_sayisi": sum(1 for k in kelimeler if k["dusuk_guven"]),
    }


def print_report(data):
    print("=" * 76)
    print("🔎  PALEOGRAFİK RASM (NOKTASIZ İSKELET) & BAĞLAMSAL ÇÖZÜCÜ (v3)")
    print(f"Aranan İbare    : {data.get('sorgu')}")
    print(f"Gövde İskeleti  : {data.get('sorgu_iskeleti')}  (B=ب/پ/ت/ث/ن/ی, H=ج/چ/ح/خ, D=د/ذ, R=ر/ز/ژ, S=س/ش, F=ف/ق)")
    print(f"Paleografik İkiz: {data.get('paleo_iskeleti')}  (R=د/ذ/ر/ز/و, L=ا/ل/ك, F=ع/غ/ف/ق, S=س/ش/3-diş)")
    if data.get("onceki_kelime") or data.get("sonraki_kelime"):
        print(f"Bağlam Penceresi: Önceki='{data.get('onceki_kelime') or '-'}' | Sonraki='{data.get('sonraki_kelime') or '-'}'")
    print(f"Bulunan Aday    : {data.get('toplam')} kayıt")
    print("=" * 76)

    sonuclar = data.get("sonuclar", [])
    if not sonuclar:
        print("  Bu harf iskeletine uyan kayıt bulunamadı.")
        print("  İpucu: '--paleografik-esnek' bayrağını, '?' jokerini veya '[درو]' harf grubunu deneyin.")
        return

    for idx, r in enumerate(sonuclar, start=1):
        ek_not = f"  [Ek: {r['ek_bilgisi']}]" if r.get("ek_bilgisi") else ""
        kat_not = f" [{r.get('kategori', '')}]" if r.get('kategori') else ""
        skor_not = f" (Skor: {r.get('skor')})" if r.get("skor") is not None else ""
        print(f"\n[{idx}] {r['kelime_latin']}  |  {r['kelime_arap']}  (İskelet: {r['rasm_iskelet']}){kat_not}{ek_not}{skor_not}")
        print(f"    Anlam   : {(r['anlam'] or '-')[:180]}")
        print(f"    Kaynak  : {r['kaynak']} ({r['eslesme_tipi']})")
    print("\n" + "=" * 76)


def main():
    parser = argparse.ArgumentParser(description="Osmanlıca Paleografik Rasm, Diş/İkiz Harf ve Bağlamsal Bigram Çözücü (v3)")
    parser.add_argument("sorgu", help="Aranacak Osmanlıca kelime (noktasız, '?' jokerli veya '[درو]' harf gruplu olabilir)")
    parser.add_argument("--yer", "-y", action="store_true", help="Tarihî yer adları (28.679+ kayıt) içinde iskelet ara")
    parser.add_argument("--latin", "-L", action="store_true", help="Latin harfli jokerli arama yap (örn: 'mü?aşeret')")
    parser.add_argument("--ek-coz", "-e", action="store_true", default=True, help="Türkçe ekleri (-de, -den, -lar, -le, -وب) soyarak kök ara")
    parser.add_argument("--paleografik-esnek", "-p", action="store_true", help="Rik'a/Divânî ikiz harfleri (د/ر/و, ا/ل/ك, ع/ف/ق) ve diş kaynaşmasını (س <-> 3 diş) çöz")
    parser.add_argument("--onceki", help="Bağlamsal Bigram sıralaması için önceki Osmanlıca kelime")
    parser.add_argument("--onceki2", default=None, help="Bağlamsal Trigram sıralaması için iki önceki Osmanlıca kelime")
    parser.add_argument("--sonraki", help="Bağlamsal Bigram sıralaması için sonraki Osmanlıca kelime")
    parser.add_argument("--sonraki2", default=None, help="Bağlamsal Trigram sıralaması için iki sonraki Osmanlıca kelime")
    parser.add_argument("--hat", default="genel", choices=["genel", "rika", "divani", "talik", "nesih", "siyakat", "matbu"], help="Hat türüne duyarlı paleografik karışıklık matrisi")
    parser.add_argument("--yuzyil", type=int, default=None, help="Dönemsel frekans desteği için yüzyıl (ör. 16, 18, 19)")
    parser.add_argument("--belge-turu", default=None, help="Diplomatik belge türü önseli (ör. arzuhal, ferman, berat, huccet, defter)")
    parser.add_argument("--fon", default=None, help="BOA fon kodu önseli (ör. DH.MKT, BEO, ŞD)")
    parser.add_argument("--limit", "-l", type=int, default=15, help="Maksimum sonuç sayısı")
    parser.add_argument("--json", action="store_true", help="JSON formatında çıktı ver")

    args = parser.parse_args()
    res = search_rasm(
        args.sorgu,
        search_places=args.yer,
        search_latin=args.latin,
        strip_suffix=args.ek_coz,
        paleo_flexible=args.paleografik_esnek,
        limit=args.limit,
        prev_word=args.onceki,
        prev2_word=args.onceki2,
        next_word=args.sonraki,
        next2_word=args.sonraki2,
        script_type=args.hat,
        century=args.yuzyil,
        belge_turu=args.belge_turu,
        fon_kodu=args.fon,
    )

    if args.json:
        print(json.dumps(res, ensure_ascii=False, indent=2))
        if isinstance(res, dict) and res.get("error"):
            sys.exit(1)
    else:
        if isinstance(res, dict) and res.get("error"):
            print(f"HATA: {res['error']}", file=sys.stderr)
            sys.exit(1)
        print_report(res)


if __name__ == "__main__":
    main()
