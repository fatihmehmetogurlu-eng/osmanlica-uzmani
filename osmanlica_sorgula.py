#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Osmanlı Türkçesi Bilgi Bankası Sorgulama Aracı (osmanlica_sorgula.py)
Kullanım:
  python3 osmanlica_sorgula.py -k "mübâşeret"     # Sözlük ve Osmanlıca imlâ sorgusu (Latin veya Osmanlıca harflerle)
  python3 osmanlica_sorgula.py -y "Turgutlu"      # Osmanlı yer adları sorgusu (Latin veya Osmanlıca harflerle)
  python3 osmanlica_sorgula.py -b "buyruldu"      # Kitaplarda (Osmanlı Diplomatika Kılavuzu Diplomatik, Siyâkat Rehberi, Osmanlıca Okuma Rehberi, Püsküllüoğlu) arama
  python3 osmanlica_sorgula.py -v "siyakat"       # Siyâkat Rehberi YouTube ders transkriptlerinde arama
  python3 osmanlica_sorgula.py --kamus-harf "ک"   # Kâmûs-ı Türkî'de harf babı sayfa aralığını bulma
"""

import argparse
import os
import re
import sqlite3
import sys
from pathlib import Path
from urllib.parse import quote

from osmanlica_core import open_kb_readonly as _open_kb_readonly, resolve_kb_path as _resolve_kb_path
DB_PATH = str(_resolve_kb_path(profile=None, base_dir=Path(__file__).resolve().parent))


def normalize_tr(text: str) -> str:
    if not text:
        return ""
    text = text.strip().replace("\u0307", "")
    tr_map = str.maketrans({
        "â": "a", "î": "i", "û": "u", "ê": "e", "ô": "o",
        "Â": "a", "Î": "i", "Û": "u", "İ": "i", "I": "ı",
        "‘": "", "’": "", "'": "", "ʻ": "", "ʼ": "", "`": "",
        "-": " ", "_": " "
    })
    text = text.translate(tr_map).lower().replace("\u0307", "")
    return re.sub(r"\s+", " ", text).strip()


def _fts_query(text: str) -> str:
    # FTS5 string literals escape embedded double quotes by doubling them.
    return " AND ".join('"' + word.replace('"', '""') + '"' + ('*' if len(word) >= 2 else '') for word in text.split())


def query_dictionary(conn: sqlite3.Connection, q: str, limit: int = 15):
    cur = conn.cursor()
    nq = normalize_tr(q)
    print(f"=== SÖZLÜK VE İMLÂ SONUÇLARI: '{q}' ===")

    # 1. Exact match on norm_kelime or osmanlica_yazilis
    rows = cur.execute(
        """SELECT kelime, osmanlica_yazilis, anlam, kaynak
           FROM sozluk
           WHERE norm_kelime = ? OR osmanlica_yazilis = ? OR osmanlica_yazilis LIKE ?
           LIMIT ?""",
        (nq, q.strip(), f"%{q.strip()}%", limit)
    ).fetchall()

    # 2. If few results, FTS search
    if len(rows) < 5:
        fts_q = f'"{nq}"*' if len(nq) >= 2 else f'"{nq}"'
        try:
            more = cur.execute(
                """SELECT kelime, osmanlica_yazilis, anlam, kaynak
                   FROM sozluk_fts
                   WHERE sozluk_fts MATCH ?
                   LIMIT ?""",
                (fts_q, limit)
            ).fetchall()
            for r in more:
                if r not in rows:
                    rows.append(r)
        except Exception:
            pass

    if not rows:
        print("  Sonuç bulunamadı.")
        print(f"  Çevrimiçi sözlük (Kubbealtı Lugatı): https://lugatim.com/s/{quote(q.strip())}")
        return

    for idx, (kelime, osm, anlam, kaynak) in enumerate(rows[:limit], 1):
        osm_str = f" [{osm}]" if osm else ""
        print(f"{idx}. {kelime}{osm_str} ({kaynak})")
        print(f"   {anlam}\n")
    print(f"Çevrimiçi geniş sözlük (Kubbealtı Lugatı): https://lugatim.com/s/{quote(q.strip())}")


def query_places(conn: sqlite3.Connection, q: str, limit: int = 15):
    cur = conn.cursor()
    nq = normalize_tr(q)
    print(f"=== OSMANLI YER ADLARI SONUÇLARI: '{q}' ===")
    variants = [nq]
    if nq.endswith("lu"):
        variants.append(nq[:-2] + "lı")
    elif nq.endswith("lü"):
        variants.append(nq[:-2] + "li")
    if "dlu" in nq:
        variants.extend([nq.replace("dlu", "tlu"), nq.replace("dlu", "tlı")])
    if nq.endswith("b") and len(nq) > 2:
        variants.append(nq[:-1] + "p")
    if nq.endswith("d") and len(nq) > 2:
        variants.append(nq[:-1] + "t")
    variants = list(dict.fromkeys(variants))
    ph = ",".join(["?"] * len(variants))
    rows = cur.execute(
        f"""SELECT transkripsiyon, osmanlica_yazilis, idari_birim, ust_birim, donem_notlar, kaynak
           FROM yer_adlari
           WHERE norm_isim IN ({ph}) OR norm_isim LIKE ? OR osmanlica_yazilis = ? OR osmanlica_yazilis LIKE ?
           ORDER BY
             CASE WHEN norm_isim IN ({ph}) THEN 0 ELSE 1 END,
             CASE WHEN osmanlica_yazilis IS NOT NULL AND osmanlica_yazilis != '' THEN 0 ELSE 1 END,
             CASE WHEN idari_birim IS NOT NULL AND idari_birim != '' AND idari_birim != '-' THEN 0 ELSE 1 END,
             LENGTH(transkripsiyon) ASC
           LIMIT ?""",
        variants + [f"{nq}%", q.strip(), f"%{q.strip()}%"] + variants + [limit]
    ).fetchall()

    if not rows:
        print("  Sonuç bulunamadı.")
        print(f"  Çevrimiçi sözlük (Kubbealtı Lugatı): https://lugatim.com/s/{quote(q.strip())}")
        return

    for idx, (tr, osm, birim, ust, notlar, kaynak) in enumerate(rows[:limit], 1):
        meta = " | ".join(x for x in [birim, ust, notlar] if x)
        meta_str = f" — {meta}" if meta else ""
        print(f"{idx}. {tr} [{osm}]{meta_str} ({kaynak})")
    print()


def query_books(conn: sqlite3.Connection, q: str, limit: int = 10):
    cur = conn.cursor()
    print(f"=== KİTAP VE DİPLOMATİK ARAMA SONUÇLARI: '{q}' ===")
    fts_q = _fts_query(q)
    if not fts_q:
        print("  Sonuç bulunamadı.")
        return
    rows = cur.execute(
        """SELECT s.kitap_adi, s.dosya_adi, s.sayfa_no,
                  snippet(kitap_sayfalari_fts, 1, '>>', '<<', ' ... ', 40)
           FROM kitap_sayfalari_fts
           JOIN kitap_sayfalari s ON s.id = kitap_sayfalari_fts.rowid
           WHERE kitap_sayfalari_fts MATCH ?
           ORDER BY bm25(kitap_sayfalari_fts)
           LIMIT ?""",
        (fts_q, limit)
    ).fetchall()

    if not rows:
        print("  Sonuç bulunamadı.")
        print(f"  Çevrimiçi sözlük (Kubbealtı Lugatı): https://lugatim.com/s/{quote(q.strip())}")
        return

    for idx, (kitap, dosya, sayfa, snip) in enumerate(rows, 1):
        clean_snip = " ".join(snip.split())
        print(f"{idx}. [{kitap} — Sayfa {sayfa}] ({dosya})")
        print(f"   {clean_snip}\n")


def query_videos(conn: sqlite3.Connection, q: str, limit: int = 10):
    cur = conn.cursor()
    print(f"=== YOUTUBE DERS TRANSKRİPTLERİ SONUÇLARI: '{q}' ===")
    fts_q = _fts_query(q)
    if not fts_q:
        print("  Sonuç bulunamadı.")
        return
    rows = cur.execute(
        """SELECT y.video_id, y.kanal, y.oynatma_listesi, y.baslik,
                  snippet(youtube_dersleri_fts, 4, '>>', '<<', ' ... ', 40)
           FROM youtube_dersleri_fts
           JOIN youtube_dersleri y ON y.id = youtube_dersleri_fts.rowid
           WHERE youtube_dersleri_fts MATCH ?
           ORDER BY bm25(youtube_dersleri_fts)
           LIMIT ?""",
        (fts_q, limit)
    ).fetchall()

    if not rows:
        print("  Sonuç bulunamadı.")
        print(f"  Çevrimiçi sözlük (Kubbealtı Lugatı): https://lugatim.com/s/{quote(q.strip())}")
        return

    for idx, (vid, kanal, pl, baslik, snip) in enumerate(rows, 1):
        clean_snip = " ".join(snip.split())
        print(f"{idx}. {baslik} [{pl}] — https://www.youtube.com/watch?v={vid}")
        print(f"   {clean_snip}\n")


def query_kamus_letter(conn: sqlite3.Connection, q: str):
    cur = conn.cursor()
    rows = cur.execute(
        """SELECT sozluk_adi, dosya_adi, harf_osmanlica, harf_latin, baslangic_sayfa, bitis_sayfa
           FROM kamus_harf_indeksi
           WHERE harf_osmanlica LIKE ? OR harf_latin LIKE ?""",
        (f"%{q}%", f"%{q}%")
    ).fetchall()
    for sozluk, dosya, h_osm, h_lat, sp, ep in rows:
        print(f"  {sozluk} ({dosya}): Harf '{h_osm}' [{h_lat}] -> Sayfa {sp} - {ep}")


def query_ibareler(conn: sqlite3.Connection, q: str, limit: int = 12):
    cur = conn.cursor()
    print(f"=== TERKİP, İZÂFET VE KALIP İBARE SONUÇLARI: '{q}' ===")
    like_q = "%" + "%".join(w for w in q.replace("...", " ").replace("*", " ").split() if w) + "%"
    rows = cur.execute(
        """SELECT kategori, osmanlica_ibare, transkripsiyon, anlam_aciklama, kaynak
           FROM osmanlica_ibareler
           WHERE osmanlica_ibare LIKE ? OR transkripsiyon LIKE ?
           LIMIT ?""",
        (like_q, like_q, limit),
    ).fetchall()
    if not rows:
        print("  Sonuç bulunamadı.")
        print(f"  Çevrimiçi sözlük (Kubbealtı Lugatı): https://lugatim.com/s/{quote(q.strip())}")
        return
    for idx, (kat, osm, tr, anlam, kaynak) in enumerate(rows, 1):
        osm_str = f" [{osm}]" if osm else ""
        print(f"{idx}. {tr}{osm_str} — {kat} ({kaynak})")
        print(f"   {anlam}\n")


def query_siyakat(conn: sqlite3.Connection, q: str, limit: int = 20):
    cur = conn.cursor()
    print(f"=== SİYÂKAT, DİVÂN RAKAMLARI VE RUMÛZÂT SONUÇLARI: '{q}' ===")
    rows = cur.execute(
        """SELECT kategori, osmanlica_rumuz, okunus_ve_anlam, aciklama
           FROM siyakat_ve_rumuzat
           WHERE osmanlica_rumuz LIKE ? OR okunus_ve_anlam LIKE ? OR aciklama LIKE ? OR kategori LIKE ?
           LIMIT ?""",
        (f"%{q}%", f"%{q}%", f"%{q}%", f"%{q}%", limit),
    ).fetchall()
    if not rows:
        print("  Sonuç bulunamadı.")
        print(f"  Çevrimiçi sözlük (Kubbealtı Lugatı): https://lugatim.com/s/{quote(q.strip())}")
        return
    for idx, (kat, rumuz, okunus, aciklama) in enumerate(rows, 1):
        print(f"{idx}. {rumuz}  |  {okunus}  [{kat}]")
        print(f"   {aciklama}\n")


def query_diplomatik(conn: sqlite3.Connection, q: str, limit: int = 15):
    cur = conn.cursor()
    print(f"=== DİPLOMATİK KALIPLAR VE FORMÜLLER: '{q}' ===")
    rows = cur.execute(
        """SELECT kategori, belge_turu, osmanlica_yazilis, transkripsiyon, aciklama
           FROM diplomatik_kaliplar
           WHERE osmanlica_yazilis LIKE ? OR transkripsiyon LIKE ? OR aciklama LIKE ? OR belge_turu LIKE ? OR kategori LIKE ?
           LIMIT ?""",
        (f"%{q}%", f"%{q}%", f"%{q}%", f"%{q}%", f"%{q}%", limit),
    ).fetchall()
    if not rows:
        print("  Sonuç bulunamadı.")
        print(f"  Çevrimiçi sözlük (Kubbealtı Lugatı): https://lugatim.com/s/{quote(q.strip())}")
        return
    for idx, (kat, tur, osm, tr, aciklama) in enumerate(rows, 1):
        print(f"{idx}. {tr} [{osm}] — {tur} ({kat})")
        print(f"   {aciklama}\n")


def query_okumalar(conn: sqlite3.Connection, q: str = "", limit: int = 10):
    cur = conn.cursor()
    print(f"=== DOĞRULANMIŞ ARŞİV OKUMALARI (HAFIZA): '{q or 'TÜMÜ'}' ===")
    if q and q != "*":
        rows = cur.execute(
            """SELECT id, baslik, belge_turu, hat_turu, tarih_hicri_rumi, transkripsiyon, gunumuz_turkcesi
               FROM dogrulanmis_okumalar
               WHERE baslik LIKE ? OR transkripsiyon LIKE ? OR osmanlica_metin LIKE ? OR gunumuz_turkcesi LIKE ?
               ORDER BY id DESC LIMIT ?""",
            (f"%{q}%", f"%{q}%", f"%{q}%", f"%{q}%", limit),
        ).fetchall()
    else:
        rows = cur.execute(
            """SELECT id, baslik, belge_turu, hat_turu, tarih_hicri_rumi, transkripsiyon, gunumuz_turkcesi
               FROM dogrulanmis_okumalar ORDER BY id DESC LIMIT ?""",
            (limit,),
        ).fetchall()
    if not rows:
        print("  Kayıt bulunamadı.")
        return
    for rid, baslik, tur, hat, tarih, tr, sad in rows:
        print(f"[{rid}] {baslik} ({tur} / {hat}) — {tarih}")
        print(f"   Transkripsiyon: {(tr or '')[:220]}...")
        print(f"   Özet: {(sad or '')[:180]}...\n")


def add_okuma_from_json(conn: sqlite3.Connection, json_path: str):
    import json
    with open(json_path, "r", encoding="utf-8") as f:
        d = json.load(f)
    cur = conn.cursor()
    cur.execute(
        """INSERT INTO dogrulanmis_okumalar
           (baslik, belge_turu, hat_turu, tarih_hicri_rumi, osmanlica_metin, transkripsiyon, gunumuz_turkcesi, notlar, rasm_iskelet)
           VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)""",
        (
            d.get("baslik", ""), d.get("belge_turu", ""), d.get("hat_turu", ""),
            d.get("tarih_hicri_rumi", ""), d.get("osmanlica_metin", ""),
            d.get("transkripsiyon", ""), d.get("gunumuz_turkcesi", ""),
            d.get("notlar", ""), d.get("rasm_iskelet", ""),
        ),
    )
    conn.commit()
    print(f"✅ Yeni doğrulanmış okuma eklendi: {d.get('baslik')}")


def query_fon_elkab(conn: sqlite3.Connection, q: str, limit: int = 15):
    cur = conn.cursor()
    print(f"=== BOA FON KODLARI & ELKÂB-I RESMİYYE: '{q}' ===")
    f_rows = cur.execute(
        """SELECT fon_kodu, ad, kurum, donem, hat_turu, aciklama
           FROM boa_fon_kodlari
           WHERE fon_kodu LIKE ? OR ad LIKE ? OR kurum LIKE ? OR aciklama LIKE ?
           LIMIT ?""",
        (f"%{q}%", f"%{q}%", f"%{q}%", f"%{q}%", limit),
    ).fetchall()
    for fk, ad, kurum, donem, hat, aciklama in f_rows:
        print(f"• FON [{fk}] {ad} — {kurum} ({donem} | {hat})")
        print(f"   {aciklama}")

    e_rows = cur.execute(
        """SELECT anahtar, sinif, unvan, osmanlica_yazilis, aciklama
           FROM elkab_resmiyye
           WHERE anahtar LIKE ? OR sinif LIKE ? OR unvan LIKE ? OR aciklama LIKE ?
           LIMIT ?""",
        (f"%{q}%", f"%{q}%", f"%{q}%", f"%{q}%", limit),
    ).fetchall()
    for anahtar, sinif, unvan, osm, aciklama in e_rows:
        print(f"• ELKÂB [{sinif}] {unvan} [{osm}]")
        print(f"   {aciklama}")
    if not f_rows and not e_rows:
        print("  Sonuç bulunamadı.")
    print()


def query_rical(conn: sqlite3.Connection, q: str, devlet: str = "", limit: int = 20):
    cur = conn.cursor()
    cols = {r[1] for r in cur.execute("PRAGMA table_info(rical_kronoloji)").fetchall()}
    has_ext = {"devlet_bolge", "kategori", "osmanlica_ad", "alternatif_adlar"}.issubset(cols)
    sel = (
        "ad_unvan, imza_kisa, makam, hicri_bas, hicri_bit, miladi_aralik, notlar, "
        "devlet_bolge, kategori, osmanlica_ad, alternatif_adlar"
        if has_ext
        else "ad_unvan, imza_kisa, makam, hicri_bas, hicri_bit, miladi_aralik, notlar, '' AS devlet_bolge, 'osmanli' AS kategori, '' AS osmanlica_ad, '' AS alternatif_adlar"
    )

    q_clean = (q or "").strip()
    dev_clean = (devlet or "").strip()
    if q_clean.isdigit() and 3 <= len(q_clean) <= 4:
        yr = int(q_clean)
        if 1350 <= yr <= 1925:
            h_yr = int(round((yr - 622) * 33.0 / 32.0))
            yr_label = f"Milâdî {yr} (~Hicrî {h_yr})"
        else:
            h_yr = yr
            yr_label = f"Hicrî {h_yr}"
        print(f"=== RİCÂL & YABANCI ŞAHSİYETLER ({yr_label}) ===")
        sql = f"SELECT {sel} FROM rical_kronoloji WHERE hicri_bas <= ? AND hicri_bit >= ?"
        params = [h_yr, h_yr]
        if dev_clean and has_ext:
            sql += " AND devlet_bolge LIKE ?"
            params.append(f"%{dev_clean}%")
        sql += " ORDER BY CASE kategori WHEN 'osmanli' THEN 0 WHEN 'osmanli_eyalet_tabi' THEN 1 WHEN 'yabanci_hukumdar' THEN 2 ELSE 3 END, ad_unvan ASC LIMIT ?"
        params.append(limit)
        rows = cur.execute(sql, params).fetchall()
    else:
        tr_fold = str.maketrans("âîûêôçğışöüÂÎÛÊÔÇĞIŞÖÜ", "aiueocgisouaiueocgisou")
        nq = q_clean.replace("İ", "i").replace("I", "i").lower().translate(tr_fold)
        like_raw = f"%{q_clean}%"
        like_n = f"%{nq}%"
        print(f"=== RİCÂL & YABANCI ŞAHSİYETLER: '{q_clean}' ===")
        if has_ext:
            sql = (
                f"SELECT {sel} FROM rical_kronoloji WHERE ("
                "ad_unvan LIKE ? OR imza_kisa LIKE ? OR imza_norm LIKE ? OR makam LIKE ? "
                "OR devlet_bolge LIKE ? OR osmanlica_ad LIKE ? OR alternatif_adlar LIKE ? OR notlar LIKE ?)"
            )
            params = [like_raw, like_raw, like_n, like_raw, like_raw, like_raw, like_raw, like_raw]
            if dev_clean:
                sql += " AND devlet_bolge LIKE ?"
                params.append(f"%{dev_clean}%")
        else:
            sql = (
                f"SELECT {sel} FROM rical_kronoloji WHERE ("
                "ad_unvan LIKE ? OR imza_kisa LIKE ? OR imza_norm LIKE ? OR makam LIKE ? OR notlar LIKE ?)"
            )
            params = [like_raw, like_raw, like_n, like_raw, like_raw]
        sql += " ORDER BY LENGTH(ad_unvan) ASC LIMIT ?"
        params.append(limit)
        rows = cur.execute(sql, params).fetchall()

    if not rows:
        print("  Sonuç bulunamadı.\n")
        return
    for ad, imza, makam, hb, hbit, miladi, notlar, dev, kat, osm, alt in rows:
        osm_s = f" [{osm}]" if osm else ""
        dev_s = f" | {dev}" if dev else ""
        print(f"• {ad}{osm_s} — {makam}{dev_s} ({hb}-{hbit} H / {miladi})")
        if alt:
            print(f"   Diğer adlar: {alt}")
        if notlar:
            print(f"   {notlar}")
    print()


def query_olcu_sikke(conn: sqlite3.Connection, q: str, limit: int = 20):
    cur = conn.cursor()
    print(f"=== OSMANLI ÖLÇÜ, TARTI VE SİKKE BİRİMLERİ: '{q}' ===")
    rows = cur.execute(
        """SELECT birim, kategori, osmanlica_yazilis, metrik_deger, hedef_birim, aciklama
           FROM olcu_sikke_birimleri
           WHERE birim LIKE ? OR kategori LIKE ? OR aciklama LIKE ?
           LIMIT ?""",
        (f"%{q}%", f"%{q}%", f"%{q}%", limit),
    ).fetchall()
    for birim, kat, osm, deger, hbirim, aciklama in rows:
        print(f"• {birim} [{osm}] ({kat}) = {deger:g} {hbirim}")
        print(f"   {aciklama}")
    if not rows:
        print("  Sonuç bulunamadı.")
    print()


def main():
    parser = argparse.ArgumentParser(description="Osmanlı Türkçesi Bilgi Bankası Sorgulama Aracı")
    parser.add_argument("-k", "--kelime", help="Sözlük ve Osmanlıca imlâ sorgusu")
    parser.add_argument("-y", "--yer", help="Osmanlı yer adları sorgusu")
    parser.add_argument("-b", "--kitap", help="Yüklenen kitaplarda (Diplomatik, Arşiv, Giriş, Sözlük) tam metin arama")
    parser.add_argument("-v", "--video", help="Siyâkat Rehberi YouTube ders transkriptlerinde arama")
    parser.add_argument("-i", "--ibare", help="Terkip, izâfet ve bürokratik kalıp ibare tamamlama")
    parser.add_argument("-s", "--siyakat", help="Siyâkat, Divân rakamları ve takvim/bürokrasi rumuzları sorgusu")
    parser.add_argument("-d", "--diplomatik", help="Diplomatik kalıplar ve formüller sorgusu")
    parser.add_argument("--fon", help="BOA fon kodları ve Elkâb-ı Resmiyye sorgusu")
    parser.add_argument("--olcu", help="Osmanlı ölçü, tartı ve sikke birimleri (26 kayıt) sorgusu")
    parser.add_argument("-r", "--rical", help="Osmanlı ricâli ve yabancı şahsiyetler kronolojisi (isim, alias veya yıl)")
    parser.add_argument("--devlet", default="", help="--rical sorgusunda devlet/bölge filtresi")
    parser.add_argument("--okumalar", nargs="?", const="*", help="Doğrulanmış arşiv okumalarını ara veya listele")
    parser.add_argument("--okuma-ekle", help="JSON dosyasından mevcut özel arşiv veritabanına okuma kaydet (--arsiv-db gerektirir)")
    parser.add_argument("--arsiv-db", type=Path, help="Mevcut özel arşiv SQLite dosyası; --okumalar ve --okuma-ekle için")
    parser.add_argument("--kamus-harf", help="Kâmûs-ı Türkî ve Redhouse harf babı sayfa indeksi")
    parser.add_argument("-n", "--limit", type=int, default=10, help="Sonuç sayısı sınırı")
    args = parser.parse_args()

    if args.okuma_ekle and not args.arsiv_db:
        parser.error("--okuma-ekle için mevcut özel arşiv dosyasını --arsiv-db ile belirtin.")
    if args.arsiv_db and not args.arsiv_db.is_file():
        parser.error("Arşiv veritabanı bulunamadı; mevcut bir dosya belirtin.")
    if args.okuma_ekle and os.path.exists(DB_PATH) and os.path.samefile(args.arsiv_db, DB_PATH):
        parser.error("Açık bilgi bankasına yazılamaz; ayrı bir özel arşiv veritabanı kullanın.")
    needs_main_db = any([
        args.kelime, args.yer, args.kitap, args.video, args.ibare,
        args.siyakat, args.diplomatik, args.fon, args.olcu, args.rical,
        args.kamus_harf,
        (args.okumalar is not None and not args.arsiv_db),
    ])
    if needs_main_db and not os.path.exists(DB_PATH):
        print(f"Hata: Veritabanı bulunamadı ({DB_PATH}). Önce kurulum.py çalıştırın.")
        sys.exit(1)

    conn = _open_kb_readonly(profile=None, base_dir=Path(__file__).resolve().parent) if needs_main_db else None
    try:
        if args.kelime:
            query_dictionary(conn, args.kelime, args.limit)
        if args.yer:
            query_places(conn, args.yer, args.limit)
        if args.kitap:
            query_books(conn, args.kitap, args.limit)
        if args.video:
            query_videos(conn, args.video, args.limit)
        if args.ibare:
            query_ibareler(conn, args.ibare, args.limit)
        if args.siyakat:
            query_siyakat(conn, args.siyakat, args.limit)
        if args.diplomatik:
            query_diplomatik(conn, args.diplomatik, args.limit)
        if args.fon:
            query_fon_elkab(conn, args.fon, args.limit)
        if args.olcu:
            query_olcu_sikke(conn, args.olcu, args.limit)
        if args.rical:
            query_rical(conn, args.rical, devlet=args.devlet, limit=args.limit)
        if args.okuma_ekle:
            with sqlite3.connect(f"{args.arsiv_db.resolve().as_uri()}?mode=rw", uri=True) as archive:
                add_okuma_from_json(archive, args.okuma_ekle)
        if args.okumalar is not None:
            if args.arsiv_db:
                with sqlite3.connect(f"{args.arsiv_db.resolve().as_uri()}?mode=ro", uri=True) as archive:
                    query_okumalar(archive, args.okumalar, args.limit)
            else:
                query_okumalar(conn, args.okumalar, args.limit)
        if args.kamus_harf:
            query_kamus_letter(conn, args.kamus_harf)
    finally:
        if conn is not None:
            conn.close()


if __name__ == "__main__":
    main()
