#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Osmanlıca Terkip, İzâfet, Kalıp İbare ve Cümle Bağlamı (Collocation) Tamamlama Aracı (ibare_ara.py)
Belgede bir kelimesi okunup yanındaki kelimesi okunamayan Farsça/Arapça izâfet terkiplerini
(örn: 'دار السعادة ...', '... -i şerîf', 'موجبنجه ... اولنه', 'hazîne-i ...')
22.454 terkip/ibare, 125 diplomatik kalıp, Doğrulanmış Arşiv Hafızası ve 4.130 kitap sayfasından bulur.

Kullanım:
  python3 ibare_ara.py "موجبنجه ... اولنه"
  python3 ibare_ara.py "دار السعادة"
  python3 ibare_ara.py "hazîne-i ..."
  python3 ibare_ara.py "emr ü fermân"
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

from rasm_ara import find_db, normalize_tr, to_rasm


def search_ibare(query: str, kategori: str = "", limit: int = 20):
    db_path = find_db()
    if not os.path.exists(db_path):
        return {"error": f"Veritabanı bulunamadı: {db_path}", "sonuclar": []}

    q = (query or "").strip()
    if not q:
        return {"sorgu": query, "toplam": 0, "sonuclar": []}

    conn = _public_open_kb_readonly(db_path)
    conn.row_factory = sqlite3.Row
    c = conn.cursor()

    results = []
    seen = set()

    def _add(kat, osm, tr, anlam, kaynak, eslesme):
        key = ((osm or "").strip(), (tr or "").strip().lower())
        if key not in seen and len(results) < limit:
            seen.add(key)
            results.append({
                "kategori": kat or "İbare",
                "osmanlica_ibare": osm or "",
                "transkripsiyon": tr or "",
                "anlam_aciklama": anlam or "",
                "kaynak": kaynak or "",
                "eslesme_tipi": eslesme,
            })

    # Boşluk / '...' / '*' jokerlerini LIKE kalıbına çevir
    like_pattern = re.sub(r"(\.\.\.+|\*+|\?+)", "%", q).strip()
    if "%" not in like_pattern:
        like_pattern = f"%{like_pattern}%"

    # 1. Öğrenen Arşiv Hafızası (dogrulanmis_okumalar) içinde ara
    try:
        mem_rows = c.execute(
            """SELECT baslik, belge_turu, osmanlica_metin, transkripsiyon, gunumuz_turkcesi
               FROM dogrulanmis_okumalar
               WHERE osmanlica_metin LIKE ? OR transkripsiyon LIKE ? OR gunumuz_turkcesi LIKE ?
               LIMIT 5""",
            (like_pattern, like_pattern, like_pattern),
        ).fetchall()
        for r in mem_rows:
            _add(
                f"Doğrulanmış Hafıza ({r['belge_turu']})",
                r["osmanlica_metin"],
                r["transkripsiyon"],
                f"[{r['baslik']}] {r['gunumuz_turkcesi']}",
                "Öğrenen Arşiv Hafızası",
                "Doğrulanmış Belge Hafızası",
            )
    except Exception:
        pass

    # 2. osmanlica_ibareler tablosunda doğrudan veya jokerli LIKE araması
    kat_filter = "AND kategori LIKE ?" if kategori else ""
    params_like = [like_pattern, like_pattern] + ([f"%{kategori}%"] if kategori else []) + [limit]
    try:
        rows = c.execute(
            f"""SELECT kategori, osmanlica_ibare, transkripsiyon, anlam_aciklama, kaynak
                FROM osmanlica_ibareler
                WHERE (osmanlica_ibare LIKE ? OR transkripsiyon LIKE ?) {kat_filter}
                LIMIT ?""",
            params_like,
        ).fetchall()
        for r in rows:
            _add(
                r["kategori"],
                r["osmanlica_ibare"],
                r["transkripsiyon"],
                r["anlam_aciklama"],
                r["kaynak"],
                "Terkip / Kalıp İbare Eşleşmesi",
            )
    except Exception:
        pass

    # 3. Arap harfli girdi ise Rasm (Noktasız İskelet) ile ibare tamamlama
    is_arabic = bool(re.search(r"[\u0600-\u06FF]", q))
    if is_arabic and len(results) < limit:
        # '...' veya '*' kısımlarını '%' olarak koruyarak rasm iskeleti üret
        parts = re.split(r"(\.\.\.+|\*+|\?+)", q)
        rasm_parts = []
        for p in parts:
            if re.match(r"^(\.\.\.+|\*+)$", p):
                rasm_parts.append("%")
            elif re.match(r"^\?+$", p):
                rasm_parts.append("_" * len(p))
            else:
                rp = to_rasm(p)
                if rp:
                    rasm_parts.append(rp)
        rasm_like = "%".join(rasm_parts).replace("%%", "%")
        if rasm_like and rasm_like != "%":
            if not rasm_like.startswith("%"):
                rasm_like = f"%{rasm_like}%"
            try:
                r_rows = c.execute(
                    f"""SELECT kategori, osmanlica_ibare, transkripsiyon, anlam_aciklama, kaynak
                        FROM osmanlica_ibareler
                        WHERE rasm_iskelet LIKE ? {kat_filter}
                        LIMIT ?""",
                    [rasm_like] + ([f"%{kategori}%"] if kategori else []) + [limit - len(results)],
                ).fetchall()
                for r in r_rows:
                    _add(
                        r["kategori"],
                        r["osmanlica_ibare"],
                        r["transkripsiyon"],
                        r["anlam_aciklama"],
                        r["kaynak"],
                        f"Noktasız İbare İskeleti ({rasm_like})",
                    )
            except Exception:
                pass

    # 4. FTS5 ile osmanlica_ibareler_fts araması
    clean_words = [w for w in re.sub(r'["\'\*\?\.\(\)\-\:]', " ", q).split() if len(w) >= 2]
    if clean_words and len(results) < limit:
        fts_q = " AND ".join(f'"{w}"*' for w in clean_words[:5])
        try:
            f_rows = c.execute(
                """SELECT i.kategori, i.osmanlica_ibare, i.transkripsiyon, i.anlam_aciklama, i.kaynak
                   FROM osmanlica_ibareler_fts f
                   JOIN osmanlica_ibareler i ON i.id = f.rowid
                   WHERE osmanlica_ibareler_fts MATCH ?
                   ORDER BY bm25(osmanlica_ibareler_fts)
                   LIMIT ?""",
                (fts_q, limit - len(results)),
            ).fetchall()
            for r in f_rows:
                _add(
                    r["kategori"],
                    r["osmanlica_ibare"],
                    r["transkripsiyon"],
                    r["anlam_aciklama"],
                    r["kaynak"],
                    "FTS5 Terkip & İbare Eşleşmesi",
                )
        except Exception:
            pass

    # 4b. İzole İstatistiksel Arşiv İbareleri (latin_ibare_frekans) fallback
    if len(results) < limit:
        norm_like = re.sub(r"(\.\.\.+|\*+|\?+)", "%", normalize_tr(q)).strip()
        if norm_like and "%" not in norm_like:
            norm_like = f"%{norm_like}%"
        try:
            li_kat = "AND kategori LIKE ?" if kategori else ""
            li_params = [norm_like or like_pattern, like_pattern] + ([f"%{kategori}%"] if kategori else []) + [limit - len(results)]
            li_rows = c.execute(
                f"""SELECT kategori, transkripsiyon, frekans, doc_freq, kaynak
                    FROM latin_ibare_frekans
                    WHERE (norm_ibare LIKE ? OR transkripsiyon LIKE ?) {li_kat}
                    ORDER BY frekans DESC
                    LIMIT ?""",
                li_params,
            ).fetchall()
            for r in li_rows:
                _add(
                    r["kategori"] or "İstatistiksel Arşiv İbaresi",
                    "",
                    r["transkripsiyon"],
                    f"Derlem frekansı: {r['frekans']} (belge: {r['doc_freq']})",
                    r["kaynak"] or "latin_ibare_frekans",
                    "İstatistiksel Arşiv İbaresi (İzole)",
                )
        except Exception:
            pass

    # 5. Kitap ve Akademik Külliyat (4.130 Sayfa) içinde gerçek cümle bağlamı
    if clean_words and len(results) < limit:
        fts_q = " AND ".join(f'"{w}"*' for w in clean_words[:4])
        try:
            b_rows = c.execute(
                """SELECT k.kitap_adi, k.sayfa_no,
                          snippet(kitap_sayfalari_fts, 1, '[', ']', ' ... ', 32) AS kesit
                   FROM kitap_sayfalari_fts f
                   JOIN kitap_sayfalari k ON k.id = f.rowid
                   WHERE kitap_sayfalari_fts MATCH ?
                   ORDER BY bm25(kitap_sayfalari_fts)
                   LIMIT ?""",
                (fts_q, min(5, limit - len(results))),
            ).fetchall()
            for r in b_rows:
                snip = " ".join((r["kesit"] or "").split())
                _add(
                    "Kitap & Külliyat Bağlamı",
                    "",
                    snip,
                    f"Kaynak Eser: {r['kitap_adi']} (Sayfa {r['sayfa_no']})",
                    f"{r['kitap_adi']} s.{r['sayfa_no']}",
                    "Külliyat Cümle Bağlamı",
                )
        except Exception:
            pass

    conn.close()
    return {
        "sorgu": query,
        "toplam": len(results),
        "sonuclar": results,
    }


def print_report(data):
    print("=" * 76)
    print("🧩  OSMANLICA TERKİP, İZÂFET VE İBARE TAMAMLAMA SONUÇLARI")
    print(f"Aranan İbare / Kalıp : {data.get('sorgu')}")
    print(f"Bulunan Eşleşme      : {data.get('toplam')} kayıt")
    print("=" * 76)
    sonuclar = data.get("sonuclar", [])
    if not sonuclar:
        print("  Eşleşen terkip veya ibare bulunamadı.")
        return
    for idx, r in enumerate(sonuclar, 1):
        osm_part = f"  |  {r['osmanlica_ibare']}" if r.get("osmanlica_ibare") else ""
        print(f"\n[{idx}] {r['transkripsiyon']}{osm_part}  [{r['kategori']}]")
        print(f"    Açıklama : {(r['anlam_aciklama'] or '-')[:200]}")
        print(f"    Kaynak   : {r['kaynak']} ({r['eslesme_tipi']})")
    print("\n" + "=" * 76)


def main():
    parser = argparse.ArgumentParser(description="Osmanlıca Terkip, İzâfet ve Boşluklu İbare Tamamlama Aracı")
    parser.add_argument("sorgu", help="Aranacak terkip veya boşluklu ibare (örn: 'موجبنجه ... اولنه', 'دار السعادة', 'hazîne-i ...')")
    parser.add_argument("--kategori", "-k", default="", help="Kategori filtresi (İzâfet Terkibi, Bürokratik Kalıp vb.)")
    parser.add_argument("--limit", "-l", type=int, default=15, help="Maksimum sonuç sayısı")
    parser.add_argument("--json", action="store_true", help="JSON çıktısı üret")
    args = parser.parse_args()

    res = search_ibare(args.sorgu, kategori=args.kategori, limit=args.limit)
    if args.json:
        print(json.dumps(res, ensure_ascii=False, indent=2))
    else:
        print_report(res)


if __name__ == "__main__":
    main()
