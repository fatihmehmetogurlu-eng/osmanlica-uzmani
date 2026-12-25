#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Osmanlı Coğrafyası Yer Adları Arama Aracı (yer_adi_ara.py v3)
Cumhurbaşkanlığı Devlet Arşivleri ve Açık Yer Adları Dizini veritabanında (28.679+ kayıt)
Osmanlıca veya Latin harfli yer, kaza, sancak, vilayet, nahiye ve karye arar.
Klasik Osmanlıca ses uyumu/ünsüz yumuşaması (-lu/-lü <-> -lı/-li, d<->t, b<->p) desteklidir.

Kullanım:
  python3 yer_adi_ara.py "Elmalu"
  python3 yer_adi_ara.py "Turgudlu"
  python3 yer_adi_ara.py "طورغودلى"
  python3 yer_adi_ara.py "Selanik" --birim "vilayet"
  python3 yer_adi_ara.py "Trablus" --json
"""

import argparse
import json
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
    _core = _load_osmanlica_core()
    return str(_core.resolve_kb_path(profile="public_local", base_dir=_Path(__file__).resolve().parent))


def _public_open_kb_readonly(db_path: str = None):
    from pathlib import Path as _Path
    _core = _load_osmanlica_core()
    return _core.open_kb_readonly(
        profile="public_local",
        base_dir=_Path(__file__).resolve().parent,
        env_db_path=db_path or None,
    )

import sys

DEFAULT_DB_PATH = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "..", "data", "osmanlica_public_kb.db")


def normalize_tr(text: str) -> str:
    if not text:
        return ""
    text = text.strip().lower()
    tr_map = str.maketrans({
        "â": "a", "î": "i", "û": "u", "ê": "e", "ô": "o",
        "Â": "a", "Î": "i", "Û": "u", "İ": "i", "I": "ı",
        "‘": "", "’": "", "'": "", "ʻ": "", "ʼ": "", "`": "",
        "-": " ", "_": " ",
        "ḥ": "h", "ḫ": "h", "ġ": "g", "ḳ": "k", "ṣ": "s",
        "ḍ": "d", "ż": "z", "ṭ": "t", "ẓ": "z", "ẕ": "z", "ñ": "n",
    })
    text = text.translate(tr_map)
    return re.sub(r"\s+", " ", text).strip()


def expand_ottoman_phonetic_variants(norm: str) -> list:
    """
    Klasik Osmanlıca transkripsiyon biçimleri ile Modern Türkçe imlâ arasındaki
    ses uyumu ve ünsüz nöbetleşmesi varyantlarını üretir.
    Örn: 'elmalu' -> ['elmalu', 'elmalı'], 'turgudlu' -> ['turgudlu', 'turgutlu'], 'sinob' -> ['sinob', 'sinop']
    """
    if not norm:
        return []
    variants = []
    seen = set()

    def _add(v):
        v = re.sub(r"\s+", " ", v).strip()
        if v and v not in seen:
            seen.add(v)
            variants.append(v)

    _add(norm)

    # İzâfet ve bağlaç temizliği
    cleaned = re.sub(r"\b(i|ı|ul|ül)\b", " ", norm)
    _add(cleaned)

    seed = list(variants)
    for w in seed:
        # 1. Yuvarlak-düz ünlü uyumu (-lu/-lü <-> -lı/-li, -u/-ü <-> -ı/-i)
        if w.endswith("lu"):
            _add(w[:-2] + "lı")
        elif w.endswith("lü"):
            _add(w[:-2] + "li")
        elif w.endswith("lı"):
            _add(w[:-2] + "lu")
        elif w.endswith("li"):
            _add(w[:-2] + "lü")
        elif w.endswith("u") and len(w) > 3:
            _add(w[:-1] + "ı")
        elif w.endswith("ü") and len(w) > 3:
            _add(w[:-1] + "i")

        # -up/-üp <-> -ıp/-ip
        _add(re.sub(r"up\b", "ıp", w))
        _add(re.sub(r"üp\b", "ip", w))

        # 2. Ünsüz yumuşaması/sertleşmesi (d <-> t, b <-> p, c <-> ç, g <-> k)
        current = list(variants)
        for v in current:
            if "dlu" in v:
                _add(v.replace("dlu", "tlu"))
                _add(v.replace("dlu", "tlı"))
                _add(v.replace("dlu", "tlu"))
            if "dlü" in v:
                _add(v.replace("dlü", "tlü"))
                _add(v.replace("dlü", "tli"))
            if "dl" in v:
                _add(v.replace("dl", "tl"))
            if v.endswith("d") and len(v) > 2:
                _add(v[:-1] + "t")
            elif v.endswith("t") and len(v) > 2:
                _add(v[:-1] + "d")
            if v.endswith("b") and len(v) > 2:
                _add(v[:-1] + "p")
            elif v.endswith("p") and len(v) > 2:
                _add(v[:-1] + "b")
            if v.endswith("c") and len(v) > 2:
                _add(v[:-1] + "ç")
            elif v.endswith("ç") and len(v) > 2:
                _add(v[:-1] + "c")
            if v.endswith("g") and len(v) > 2:
                _add(v[:-1] + "k")
                _add(v[:-1] + "ğ")

    return variants


def latin_to_approx_rasm(norm: str) -> str:
    """Latin harfli bir yer adından yaklaşık rasm iskeleti üretir (yedek arama için)."""
    if not norm:
        return ""
    # Yalnızca ünsüz + uzun/baş ünlü iskeleti
    m = {
        "b": "B", "p": "B", "t": "B", "n": "B", "y": "B",
        "c": "H", "ç": "H", "h": "H",
        "d": "D", "r": "R", "z": "R", "j": "R",
        "s": "S", "ş": "S", "f": "F", "k": "K", "g": "K", "ğ": "G",
        "l": "L", "m": "M", "v": "V", "u": "V", "ü": "V", "o": "V", "ö": "V",
        "a": "A",
    }
    out = []
    for i, ch in enumerate(norm):
        if i == 0 and ch in "eıi":
            out.append("A")
        elif ch in m:
            out.append(m[ch])
    return "".join(out)


def find_db() -> str:
    return _public_resolve_db_path()


def search_place_names(term: str, birim_filter: str = None, limit: int = 15):
    db_path = find_db()
    if not os.path.exists(db_path):
        print(f"Hata: Veritabanı bulunamadı: {db_path}", file=sys.stderr)
        return []

    conn = _public_open_kb_readonly(db_path)
    conn.row_factory = sqlite3.Row
    c = conn.cursor()

    term = term.strip()
    norm = normalize_tr(term)
    is_arabic = bool(re.search(r"[\u0600-\u06FF]", term))
    variants = [norm] if is_arabic else expand_ottoman_phonetic_variants(norm)

    results = []
    seen = set()

    def _collect(rows):
        for r in rows:
            key = (r["osmanlica_yazilis"], r["osmanlica_okunus"], r["modern_adi"], r["idari_birim"])
            if key not in seen:
                seen.add(key)
                results.append(dict(r))
                if len(results) >= limit:
                    return True
        return False

    # 1. Tam ve fonetik varyant eşleşmesi (Osmanlıca yazılışı ve idari birimi dolu olanlar öncelikli)
    placeholders = ",".join(["?"] * len(variants))
    sql = (
        "SELECT id, osmanlica_yazilis, transkripsiyon AS osmanlica_okunus, ust_birim AS modern_adi, "
        "idari_birim, kaynak, donem_notlar AS aciklama "
        f"FROM yer_adlari WHERE (osmanlica_yazilis = ? OR norm_isim IN ({placeholders}) OR transkripsiyon LIKE ?) "
    )
    params = [term] + variants + [f"{term}%"]
    if birim_filter:
        sql += " AND idari_birim LIKE ?"
        params.append(f"%{birim_filter}%")
    sql += (
        f" ORDER BY "
        f"CASE WHEN norm_isim IN ({placeholders}) THEN 0 ELSE 1 END, "
        "CASE WHEN osmanlica_yazilis IS NOT NULL AND osmanlica_yazilis != '' THEN 0 ELSE 1 END, "
        "CASE WHEN idari_birim IS NOT NULL AND idari_birim != '' AND idari_birim != '-' THEN 0 ELSE 1 END, "
        "LENGTH(transkripsiyon) ASC LIMIT ?"
    )
    params.extend(variants + [max(limit * 2, 25)])

    c.execute(sql, params)
    _collect(c.fetchall())

    # 2. FTS Arama (varyantlar dahil)
    if len(results) < limit:
        fts_clauses = []
        for v in variants[:6]:
            safe_q = re.sub(r'["\'\*\(\)\-\:]', " ", v).strip()
            if safe_q:
                parts = [f'"{w}"*' for w in safe_q.split() if w]
                if parts:
                    fts_clauses.append("(" + " AND ".join(parts) + ")")
        if fts_clauses:
            fts_q = " OR ".join(fts_clauses)
            try:
                fts_sql = (
                    "SELECT y.id, y.osmanlica_yazilis, y.transkripsiyon AS osmanlica_okunus, y.ust_birim AS modern_adi, "
                    "y.idari_birim, y.kaynak, y.donem_notlar AS aciklama "
                    "FROM yer_adlari_fts f JOIN yer_adlari y ON y.id = f.rowid "
                    "WHERE yer_adlari_fts MATCH ?"
                )
                fts_params = [fts_q]
                if birim_filter:
                    fts_sql += " AND y.idari_birim LIKE ?"
                    fts_params.append(f"%{birim_filter}%")
                fts_sql += " LIMIT ?"
                fts_params.append(limit)

                c.execute(fts_sql, fts_params)
                _collect(c.fetchall())
            except Exception:
                pass

    # 3. Yaklaşık Rasm yedeği (hiç sonuç yoksa)
    if len(results) == 0 and not is_arabic and len(norm) >= 4:
        approx_r = latin_to_approx_rasm(norm)
        if len(approx_r) >= 3:
            r_sql = (
                "SELECT id, osmanlica_yazilis, transkripsiyon AS osmanlica_okunus, ust_birim AS modern_adi, "
                "idari_birim, kaynak, donem_notlar AS aciklama "
                "FROM yer_adlari WHERE rasm_iskelet = ?"
            )
            r_params = [approx_r]
            if birim_filter:
                r_sql += " AND idari_birim LIKE ?"
                r_params.append(f"%{birim_filter}%")
            r_sql += " LIMIT ?"
            r_params.append(limit)
            c.execute(r_sql, r_params)
            _collect(c.fetchall())

    conn.close()
    return results


def print_results(results, term):
    print("=" * 70)
    print(f"🗺️  OSMANLI COĞRAFYASI YER ADLARI ARAMA SONUÇLARI: '{term}'")
    print(f"Toplam {len(results)} kayıt bulundu.")
    print("=" * 70)
    if not results:
        print("  Belirtilen kriterlere uygun yer adı bulunamadı.")
        return

    for idx, r in enumerate(results, start=1):
        print(f"\n[{idx}] {r['osmanlica_okunus']}  |  {r['osmanlica_yazilis']}")
        print(f"    İdari Birim  : {r['idari_birim'] or '-'}")
        print(f"    Bağlı / Modern: {r['modern_adi'] or '-'}")
        if r['aciklama']:
            print(f"    Dönem Notları: {r['aciklama']}")
        if r['kaynak']:
            print(f"    Kaynak       : {r['kaynak']}")
    print("\n" + "=" * 70)


def main():
    parser = argparse.ArgumentParser(description="Osmanlı Yer Adları Sözlüğü Arama Aracı (Devlet Arşivleri)")
    parser.add_argument("yer_adi", help="Aranacak yer adı (Latin veya Arap harfleriyle)")
    parser.add_argument("--birim", "-b", help="İdari birim filtresi (kaza, sancak, vilayet, nahiye, karye)")
    parser.add_argument("--limit", "-l", type=int, default=12, help="Gösterilecek maksimum kayıt sayısı (varsayılan: 12)")
    parser.add_argument("--json", action="store_true", help="JSON formatında çıktı ver")

    args = parser.parse_args()

    results = search_place_names(args.yer_adi, birim_filter=args.birim, limit=args.limit)

    if args.json:
        print(json.dumps(results, ensure_ascii=False, indent=2))
    else:
        print_results(results, args.yer_adi)


if __name__ == "__main__":
    main()
